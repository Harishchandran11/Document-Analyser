
from pypdf import PdfReader
import re

def extract_pdf_sections(pdf_file):
    reader = PdfReader(pdf_file)
    sections = {}
    current_section = "General"

    for page in reader.pages:
        text = page.extract_text()
        if not text:
            continue

        lines = text.split("\n")
        for line in lines:
            # Detect section headings
            if re.match(r"(CHAPTER|UNIT|MODULE|SECTION)\s+\d+", line.upper()):
                current_section = line.strip()
                sections[current_section] = []
            else:
                sections.setdefault(current_section, []).append(line)

    return sections
