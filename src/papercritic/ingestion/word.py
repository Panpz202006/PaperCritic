import xml.etree.ElementTree as ET
from zipfile import ZipFile

WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def read_word(path):
    styles = {}
    with ZipFile(path) as archive:
        document = ET.fromstring(archive.read("word/document.xml"))
        if "word/styles.xml" in archive.namelist():
            definitions = ET.fromstring(archive.read("word/styles.xml"))
            styles = {item.get(f"{WORD}styleId"): item for item in definitions.findall(f"{WORD}style")}

    def is_heading(style_id):
        seen = set()
        while style_id and style_id not in seen:
            if style_id.lower().startswith("heading"):
                return True
            seen.add(style_id)
            style = styles.get(style_id)
            if style is None:
                return False
            level = style.find(f"{WORD}pPr/{WORD}outlineLvl")
            if level is not None:
                return level.get(f"{WORD}val") in set("012345678")
            parent = style.find(f"{WORD}basedOn")
            style_id = parent.get(f"{WORD}val") if parent is not None else None
        return False
    paragraphs = document.findall(f".//{WORD}body//{WORD}p")
    blocks, section = [], "Front matter"
    for index, paragraph in enumerate(paragraphs, 1):
        text = "".join(node.text or "" for node in paragraph.iter(f"{WORD}t"))
        style = paragraph.find(f"{WORD}pPr/{WORD}pStyle")
        level = paragraph.find(f"{WORD}pPr/{WORD}outlineLvl")
        if text.strip() and (
            (level is not None and level.get(f"{WORD}val") in set("012345678"))
            or (level is None and style is not None and is_heading(style.get(f"{WORD}val")))
        ):
            section = text
        if text.strip():
            blocks.append((f"paragraph {index}", section, text))
    return blocks
