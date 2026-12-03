import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from papercritic.core.config import load_config
from papercritic.providers.backend import Backend


PROFILE = Path(__file__).resolve().parents[2] / "configs/profiles/openai.yaml"


class OpenAIResponsesTests(unittest.TestCase):
    def test_review_requires_explicit_consent_and_key(self):
        config = load_config(PROFILE)["backend"]
        with TemporaryDirectory() as directory, patch.dict("os.environ", {"OPENAI_API_KEY": ""}):
            with self.assertRaisesRegex(ValueError, "allow-external"):
                Backend(config, Path(directory), False)
            with self.assertRaisesRegex(ValueError, "API key"):
                Backend(config, Path(directory), True)

    def test_review_uses_openai_responses_with_latest_configured_model(self):
        config = load_config(PROFILE)["backend"]
        response = {
            "status": "completed",
            "output": [
                {"type": "reasoning"},
                {"type": "message", "content": [
                    {"type": "output_text", "text": '{"findings":[]}'},
                ]},
            ],
        }
        with (TemporaryDirectory() as directory,
              patch.dict("os.environ", {"OPENAI_API_KEY": "test-key"}),
              patch("papercritic.providers.backend.build_opener") as opener):
            opener.return_value.open.return_value = io.BytesIO(json.dumps(response).encode())
            backend = Backend(config, Path(directory), True)
            result = backend.ask("writing", "Return JSON.", {"text": "A synthetic draft."}, lambda x: x)
            self.assertEqual(result, {"findings": []})
            request = opener.return_value.open.call_args.args[0]
            body = json.loads(request.data)
            self.assertEqual(request.full_url, "https://api.openai.com/v1/responses")
            self.assertEqual(request.get_header("Authorization"), "Bearer test-key")
            self.assertEqual(body["model"], "gpt-6.2-astra")
            self.assertEqual(body["input"][0]["role"], "developer")
            self.assertIn("A synthetic draft.", body["input"][1]["content"])
            self.assertFalse(body["store"])
            self.assertEqual(body["text"]["format"]["type"], "json_object")
