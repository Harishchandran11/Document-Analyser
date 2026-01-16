from pypdf import PdfReader
import re

# Sections that should NOT be used for question generation
EXCLUDED_SECTIONS = [
    "INTRODUCTION",
    "ABSTRACT",
    "SUMMARY",
    "CONCLUSION",
    "REFERENCES",
    "BIBLIOGRAPHY",
    "ACKNOWLEDGEMENT",
    "ACKNOWLEDGMENTS",
    "PREFACE"
]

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
            clean_line = line.strip()
            upper_line = clean_line.upper()

            # Detect MAIN section headings (exam-relevant)
            if re.match(r"(CHAPTER|UNIT|MODULE|SECTION)\s+\d+", upper_line):
                current_section = clean_line
                sections[current_section] = []

            # Detect excluded sections (intro, references, etc.)
            elif any(keyword in upper_line for keyword in EXCLUDED_SECTIONS):
                current_section = "__EXCLUDED__"

            # Store content only if section is valid
            else:
                if current_section != "__EXCLUDED__":
                    sections.setdefault(current_section, []).append(clean_line)

    # Remove empty sections
    sections = {k: v for k, v in sections.items() if v}

    return sections
