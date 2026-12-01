from dataclasses import dataclass
import hashlib


@dataclass(frozen=True)
class Anchor:
    id: str
    file: str
    start: int
    end: int
    section: str
    kind: str
    text: str


def anchor(file, start, end, section, kind, text):
    signature = f"{file}\0{start}\0{kind}\0{text}"
    ident = hashlib.sha256(signature.encode()).hexdigest()[:16]
    return Anchor(f"A-{ident}", file, start, end, section, kind, text)
