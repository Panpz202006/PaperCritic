import re


def read_pdf(path):
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise ValueError("PDF input requires the pdf extra: pip install '.[pdf]'") from exc
    blocks = []
    for index, page in enumerate(PdfReader(path).pages, 1):
        for part, paragraph in enumerate(re.split(r"\n\s*\n", page.extract_text() or ""), 1):
            if paragraph.strip():
                blocks.append((f"page {index}, block {part}", f"Page {index}", paragraph.strip()))
    return blocks
