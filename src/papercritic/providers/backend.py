import hashlib
import json
import logging
import os
from pathlib import Path
import subprocess
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from ..resources import read_resource
from ..storage.json_store import write_json

RULES = read_resource("prompts", "review.txt")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Backend:
    def __init__(self, config, cache, allow_external):
        self.config, self.cache = config, cache
        self.kind = config.get("type", "offline")
        self.calls = self.hits = 0
        self.max_calls = int(config.get("max_calls", 30))
        if self.kind not in {"offline", "command", "openai-compatible", "openai-responses"}:
            raise ValueError(f"Unknown backend: {self.kind}")
        self.loopback = False
        if self.kind == "openai-compatible":
            endpoint = urlsplit(config["url"])
            self.loopback = endpoint.hostname in {"127.0.0.1", "::1"}
            if endpoint.username or endpoint.password or endpoint.scheme not in (
                {"http", "https"} if self.loopback else {"https"}
            ):
                raise ValueError("Use an HTTPS endpoint or an HTTP endpoint on a literal loopback address.")
            if not self.loopback and not allow_external:
                raise ValueError("Remote model requires --allow-external to transmit the review context.")
        if self.kind == "openai-responses":
            if not allow_external:
                raise ValueError("OpenAI review requires --allow-external to send manuscript text.")
            if not os.environ.get("OPENAI_API_KEY", "").strip():
                raise ValueError("Enter an OpenAI API key to review this manuscript.")
        cache.mkdir(parents=True, exist_ok=True)

    def ask(self, stage, instruction, data, validator):
        system = RULES + "\n" + self.config.get("prompts", {}).get(stage, "") + "\n" + instruction
        payload = {"system": system, "data": data}
        identity = {k: v for k, v in self.config.items() if k not in {"max_calls", "timeout", "max_input_chars"}}
        if self.kind == "command":
            identity["command_files"] = {
                argument: hashlib.sha256(Path(argument).read_bytes()).hexdigest()
                for argument in self.config["command"] if Path(argument).is_file()
            }
        key = hashlib.sha256(json.dumps([identity, stage, payload], sort_keys=True).encode()).hexdigest()
        path = self.cache / f"{key}.json"
        if path.exists():
            result = validator(json.loads(path.read_text(encoding="utf-8")))
            self.hits += 1
            return result
        if self.calls >= self.max_calls:
            raise ValueError(f"Model call budget exhausted at {stage}. Resume with a higher budget.")
        self.calls += 1
        logging.info("Running %s", stage)
        max_chars = int(self.config.get("max_input_chars", 160000))
        raw = json.dumps(payload, ensure_ascii=False)
        if len(raw) > max_chars:
            raise ValueError(f"{stage} needs {len(raw)} input characters, exceeding the configured limit of {max_chars}.")
        timeout = float(self.config.get("timeout", 180))
        if self.kind == "command":
            completed = subprocess.run(
                self.config["command"], input=raw, capture_output=True,
                text=True, encoding="utf-8", timeout=timeout, check=True,
            )
            answer = completed.stdout
        elif self.kind == "openai-responses":
            answer = self.openai_response(system, data, timeout)
        else:
            url = self.config["url"]
            token_env = self.config.get("api_key_env", None if self.loopback else "OPENAI_API_KEY")
            token = os.environ.get(token_env) if token_env else None
            headers = {"Content-Type": "application/json"}
            if token:
                headers["Authorization"] = f"Bearer {token}"
            body = {
                "model": self.config["model"],
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": json.dumps(data, ensure_ascii=False)},
                ],
                "max_tokens": int(self.config.get("max_output_tokens", 4000)),
            }
            req = Request(url, data=json.dumps(body).encode(), headers=headers)
            opener = build_opener(NoRedirect(), ProxyHandler({}))
            with opener.open(req, timeout=timeout) as response:
                answer = json.load(response)["choices"][0]["message"]["content"]
        result = validator(json.loads(answer))
        write_json(path, result)
        return result


    def openai_response(self, system, data, timeout):
        body = {
            "model": self.config["model"],
            "input": [
                {"role": "developer", "content": system},
                {"role": "user", "content": json.dumps(data, ensure_ascii=False)},
            ],
            "reasoning": {"effort": "medium"},
            "text": {"format": {"type": "json_object"}},
            "store": False,
            "max_output_tokens": int(self.config.get("max_output_tokens", 16000)),
        }
        request = Request(
            "https://api.openai.com/v1/responses", data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {os.environ['OPENAI_API_KEY'].strip()}"},
        )
        opener = build_opener(NoRedirect(), ProxyHandler({}))
        try:
            with opener.open(request, timeout=timeout) as response:
                result = json.load(response)
        except HTTPError as exc:
            hints = {
                401: "Check your OpenAI API key.",
                403: "Check your OpenAI project permissions and model access.",
                404: "Check that your OpenAI project can access the configured model.",
                429: "Check your OpenAI API quota or try again later.",
            }
            raise ValueError(f"OpenAI returned HTTP {exc.code}. {hints.get(exc.code, 'Try again later.')}") from exc
        if result.get("status") != "completed":
            reason = (result.get("incomplete_details") or {}).get("reason")
            raise ValueError("OpenAI did not complete the review step" + (f" ({reason})." if reason else "."))
        text = [
            part["text"] for item in result.get("output", []) if item.get("type") == "message"
            for part in item.get("content", []) if part.get("type") == "output_text"
        ]
        if not text:
            raise ValueError("OpenAI did not return review text.")
        return "".join(text)
