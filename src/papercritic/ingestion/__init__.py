from .pdf import read_pdf
from .word import read_word


def import_units(path):
    return read_word(path) if path.suffix.lower() == ".docx" else read_pdf(path)
