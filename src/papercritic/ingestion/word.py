import xml.etree.ElementTree as ET
from zipfile import ZipFile

WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def read_word(path):
    with ZipFile(path) as archive:
        document = ET.fromstring(archive.read("word/document.xml"))
    paragraphs = document.findall(f".//{WORD}body//{WORD}p")
    blocks, section = [], "Front matter"
    for index, paragraph in enumerate(paragraphs, 1):
        text = "".join(node.text or "" for node in paragraph.iter(f"{WORD}t"))
        style = paragraph.find(f"{WORD}pPr/{WORD}pStyle")
        if style is not None and style.get(f"{WORD}val", "").lower().startswith("heading"):
            section = text
        if text.strip():
            blocks.append((f"paragraph {index}", section, text))
    return blocks
