"""Attach one native review comment per section containing findings."""

from collections import defaultdict
from itertools import groupby
import posixpath
from xml.dom import minidom
from zipfile import ZIP_DEFLATED, ZipFile

from .native import NAMESPACE, comment_text


REL = "http://schemas.openxmlformats.org/package/2006/relationships"
TYPES = "http://schemas.openxmlformats.org/package/2006/content-types"
COMMENTS_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/comments"
COMMENTS_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml"
DOCUMENT = "word/document.xml"
RELATIONSHIPS = "word/_rels/document.xml.rels"
MANIFEST = "[Content_Types].xml"


def groups_for(units, findings, milestones=()):
    roadmap = {item["finding_id"]: item for item in milestones}
    by_location = defaultdict(list)
    for finding in findings:
        by_location[finding["location"]["original"]].append({**finding, "milestone": roadmap.get(finding["id"])})
    groups = []
    for section, rows in groupby(units, key=lambda unit: unit[1]):
        rows = list(rows)
        items = [finding for locator, _, _ in rows for finding in by_location[locator]]
        if items:
            index = int(rows[0][0].split()[1].rstrip(","))
            groups.append((index, section, sorted(items, key=lambda item: item["priority"])))
    return groups


def section_text(section, findings):
    blocks = [section]
    for finding in findings:
        block = finding["location"]["original"].capitalize() + "\n" + comment_text(finding)
        if item := finding.get("milestone"):
            block += "\nProposed experiment\n" + "\n".join(
                f"{key.replace('_', ' ').capitalize()}. {value}"
                for key, value in item.items() if key != "finding_id"
            )
        blocks.append(block)
    return "\n\n".join(blocks)


def word_element(document, name, **attrs):
    node = document.createElementNS(NAMESPACE, f"w:{name}")
    for key, value in attrs.items():
        node.setAttributeNS(NAMESPACE, f"w:{key}", value)
    return node


def word_sections(source, output, groups):
    with ZipFile(source) as original:
        members = set(original.namelist())
        document = minidom.parseString(original.read(DOCUMENT))
        paragraphs = document.getElementsByTagNameNS(NAMESPACE, "body")[0].getElementsByTagNameNS(NAMESPACE, "p")
        rels = minidom.parseString(original.read(RELATIONSHIPS) if RELATIONSHIPS in members else f'<Relationships xmlns="{REL}"/>')
        manifest = minidom.parseString(original.read(MANIFEST))
        entries = rels.getElementsByTagNameNS(REL, "Relationship")
        relation = next((entry for entry in entries if entry.getAttribute("Type") == COMMENTS_REL), None)
        if relation is None:
            comments_part = "word/papercritic-comments.xml"
            existing_ids = {entry.getAttribute("Id") for entry in entries}
            rel_id = next(f"rId{i}" for i in range(1, len(existing_ids) + 2) if f"rId{i}" not in existing_ids)
            relation = rels.createElementNS(REL, "Relationship")
            for key, value in {"Id": rel_id, "Type": COMMENTS_REL, "Target": posixpath.basename(comments_part)}.items():
                relation.setAttribute(key, value)
            relation.setAttribute("xmlns", REL)
            rels.documentElement.appendChild(relation)
            override = manifest.createElementNS(TYPES, "Override")
            override.setAttribute("xmlns", TYPES)
            override.setAttribute("PartName", "/" + comments_part)
            override.setAttribute("ContentType", COMMENTS_TYPE)
            manifest.documentElement.appendChild(override)
        else:
            target = relation.getAttribute("Target")
            comments_part = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join("word", target))

        comments = minidom.parseString(original.read(comments_part) if comments_part in members else f'<w:comments xmlns:w="{NAMESPACE}"/>')
        used_ids = {int(node.getAttributeNS(NAMESPACE, "id")) for node in comments.getElementsByTagNameNS(NAMESPACE, "comment")}
        next_id = max(used_ids, default=-1) + 1
        for offset, (index, section, findings) in enumerate(groups):
            ident = str(next_id + offset)
            comment = word_element(comments, "comment", id=ident, author="PaperCritic", initials="PC")
            comment.setAttribute("xmlns:w", NAMESPACE)
            comments.documentElement.appendChild(comment)
            for line in section_text(section, findings).splitlines():
                para = comment.appendChild(word_element(comments, "p"))
                run = para.appendChild(word_element(comments, "r"))
                run.appendChild(word_element(comments, "t")).appendChild(comments.createTextNode(line))
            anchor = paragraphs[index - 1]
            reference = word_element(document, "r")
            reference.setAttribute("xmlns:w", NAMESPACE)
            reference.appendChild(word_element(document, "commentReference", id=ident))
            anchor.appendChild(reference)

        replacements = {DOCUMENT: document, RELATIONSHIPS: rels, MANIFEST: manifest, comments_part: comments}
        with ZipFile(output, "w", ZIP_DEFLATED) as updated:
            for member in original.infolist():
                if member.filename not in replacements:
                    updated.writestr(member, original.read(member))
            for name, xml in replacements.items():
                updated.writestr(name, xml.toxml(encoding="utf-8"))
    with ZipFile(output) as updated:
        data = updated.read(comments_part)
        return all(finding["id"].encode() in data for _, _, items in groups for finding in items)


def pdf_sections(source, output, groups):
    from pypdf import PdfReader, PdfWriter
    from pypdf.annotations import Text
    from pypdf.generic import NameObject, TextStringObject

    writer = PdfWriter(clone_from=source)
    slots = defaultdict(int)
    for index, section, findings in groups:
        page = writer.pages[index - 1]
        box = page.cropbox
        slot = slots[index]
        slots[index] += 1
        right = float(box.right) - 8 - 18 * (slot % 5)
        top = float(box.top) - 8 - 18 * (slot // 5)
        note = Text(rect=(right - 16, top - 16, right, top), text=section_text(section, findings))
        note[NameObject("/T")] = TextStringObject("PaperCritic")
        note[NameObject("/Subj")] = TextStringObject(section)
        writer.add_annotation(index - 1, note)
    writer.write(output)
    pages = PdfReader(output).pages
    return all(
        any(
            str(note.get_object().get("/Contents", "")) == section_text(section, findings)
            for note in pages[index - 1].get("/Annots", [])
        )
        for index, section, findings in groups
    )
