"""Create annotated copies of Word and PDF inputs."""

from collections import defaultdict
import re
from xml.dom import minidom
from zipfile import ZipFile

from ..ingestion.word import WORD
from .latex import STYLE
from ..agents import CATEGORIES


NAMESPACE = WORD[1:-1]
COLORS = dict(re.findall(r"\\definecolor\{PaperCritic(\w+)\}\{HTML\}\{(\w+)\}", STYLE))


def comment_text(finding):
    heading = " | ".join(finding[field] for field in ("id", "category", "priority", "status"))
    return "\n".join([heading] + [
        f"{field.capitalize()}. {finding[field]}"
        for field in ("quote", "what", "why", "how", "implications")
    ])


def annotate_word(source, output, grouped):
    with ZipFile(source) as original:
        document = minidom.parseString(original.read("word/document.xml"))
        body = document.getElementsByTagNameNS(NAMESPACE, "body")[0]
        paragraphs = list(body.getElementsByTagNameNS(NAMESPACE, "p"))

        def element(name):
            return document.createElementNS(NAMESPACE, f"w:{name}")

        for index, findings in grouped.items():
            paragraph = paragraphs[index - 1]
            following = paragraph.nextSibling
            for finding in findings:
                note = element("p")
                note.setAttribute("xmlns:w", NAMESPACE)
                run = note.appendChild(element("r"))
                style = run.appendChild(element("rPr"))
                color = style.appendChild(element("color"))
                color.setAttributeNS(NAMESPACE, "w:val", COLORS[CATEGORIES[finding["category"]][0]])
                for i, line in enumerate(comment_text(finding).splitlines()):
                    if i:
                        run.appendChild(element("br"))
                    node = run.appendChild(element("t"))
                    node.appendChild(document.createTextNode(line))
                paragraph.parentNode.insertBefore(note, following)
        with ZipFile(output, "w") as updated:
            for member in original.infolist():
                payload = document.toxml(encoding="utf-8") if member.filename == "word/document.xml" else original.read(member)
                updated.writestr(member, payload)
    with ZipFile(output) as updated:
        data = updated.read("word/document.xml")
        return all(f["id"].encode() in data for group in grouped.values() for f in group)


def annotate_pdf(source, output, grouped):
    from pypdf import PdfReader, PdfWriter
    from pypdf.annotations import Text
    from pypdf.generic import ArrayObject, FloatObject, NameObject

    writer = PdfWriter(clone_from=source)
    for page_number, findings in grouped.items():
        page = writer.pages[page_number - 1]
        box = page.cropbox
        for i, finding in enumerate(findings):
            right = float(box.right) - 8 - 18 * (i % 5)
            top = float(box.top) - 8 - 18 * (i // 5)
            contents = finding["location"]["original"] + "\n" + comment_text(finding)
            note = Text(rect=(right - 16, top - 16, right, top), text=contents, open=False)
            color = COLORS[CATEGORIES[finding["category"]][0]]
            note[NameObject("/C")] = ArrayObject([FloatObject(int(color[j:j + 2], 16) / 255) for j in (0, 2, 4)])
            writer.add_annotation(page_number - 1, note)
    writer.write(output)
    reader = PdfReader(output)
    contents = [
        str(note.get_object().get("/Contents", ""))
        for page in reader.pages for note in page.get("/Annots", [])
    ]
    return all(any(f["id"] in note for note in contents) for group in grouped.values() for f in group)


def annotate_original(source, stage, findings):
    grouped = defaultdict(list)
    word = source.suffix.lower() == ".docx"
    for finding in findings:
        locator = finding["location"]["original"]
        index = int(locator.split()[1].rstrip(","))
        grouped[index].append(finding)
    name = "annotated.docx" if word else "annotated_original.pdf"
    write = annotate_word if word else annotate_pdf
    return {"output": name, "comments": len(findings), "verified_ids": write(source, stage / name, grouped)}
