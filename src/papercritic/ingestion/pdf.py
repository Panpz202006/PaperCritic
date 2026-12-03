import re


HEADING = re.compile(
    r"(?:(?:\d+(?:\.\d+)*\.?|[IVX]+\.)\s+[^\W\d][\w ,/&–-]{1,75}|"
    r"abstract|(?:\d+\.?\s+)?(?:introduction|background|related work|methods?|methodology|"
    r"materials and methods|experimental setup|experiments?|results(?: and discussion)?|"
    r"discussion|limitations|conclusions?|references|acknowledg(?:e)?ments|appendix))",
    re.IGNORECASE,
)


def read_pdf(path):
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise ValueError("PDF input requires the pdf extra: pip install '.[pdf]'") from exc

    reader = PdfReader(path)
    pages = [(page.extract_text() or "").splitlines() for page in reader.pages]
    bookmarks = set()

    def collect_titles(items):
        for item in items:
            if isinstance(item, list):
                collect_titles(item)
            elif item.title:
                bookmarks.add(" ".join(item.title.casefold().split()))

    try:
        collect_titles(reader.outline)
    except (KeyError, TypeError, ValueError):
        bookmarks.clear()

    def is_heading(line):
        return bool(HEADING.fullmatch(line) or " ".join(line.casefold().split()) in bookmarks)

    if not any(is_heading(line.strip()) for page in pages for line in page):
        return [
            (f"page {i}, block {j}", f"Page {i}", text.strip())
            for i, lines in enumerate(pages, 1)
            for j, text in enumerate(re.split(r"\n\s*\n", "\n".join(lines)), 1)
            if text.strip()
        ]

    blocks = []
    section = "Front matter"
    for index, lines in enumerate(pages, 1):
        pending = []
        part = 0

        def flush():
            nonlocal part
            if pending:
                part += 1
                blocks.append((f"page {index}, block {part}", section, "\n".join(pending)))
                pending.clear()

        for line in lines:
            line = line.strip()
            if is_heading(line):
                flush()
                section = line
            if line:
                pending.append(line)
            else:
                flush()
        flush()
    return blocks
