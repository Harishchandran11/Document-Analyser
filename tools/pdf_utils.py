import fitz  # PyMuPDF
import re
from typing import Dict, List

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

def extract_pdf_sections(pdf_file) -> Dict[str, List[str]]:
    """
    Extract text from PDF using PyMuPDF (fitz)
    Returns: Dictionary of section_name -> list of text lines
    """
    
    # IMPORTANT: Reset file pointer to beginning
    pdf_file.seek(0)
    
    # Read the PDF file content
    pdf_bytes = pdf_file.read()
    
    if len(pdf_bytes) == 0:
        raise ValueError("PDF file is empty")
    
    # Open PDF with PyMuPDF
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    
    sections = {}
    current_section = "General"
    total_pages = len(doc)
    
    print(f"📄 Processing PDF with {total_pages} pages using PyMuPDF")
    
    for page_num in range(total_pages):
        page = doc.load_page(page_num)
        
        # Extract ALL text from page
        text = page.get_text()
        
        if not text or not text.strip():
            continue
        
        # Split into lines
        lines = text.split("\n")
        
        for line in lines:
            clean_line = line.strip()
            if not clean_line:
                continue
                
            upper_line = clean_line.upper()
            
            # Detect MAIN section headings (exam-relevant)
            if re.match(r"(CHAPTER|UNIT|MODULE|SECTION)\s+\d+", upper_line):
                current_section = clean_line
                sections.setdefault(current_section, [])
            
            # Detect excluded sections
            elif any(keyword in upper_line for keyword in EXCLUDED_SECTIONS):
                current_section = "__EXCLUDED__"
            
            # Store content only if section is valid
            else:
                if current_section != "__EXCLUDED__":
                    sections.setdefault(current_section, []).append(clean_line)
    
    doc.close()
    
    # If no sections were found with headings, create page-based sections
    if not sections or (len(sections) == 1 and "General" in sections):
        print("⚠️ No chapter headings found. Creating page-based sections...")
        
        # Re-open and extract by page
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        sections = {}
        
        for page_num in range(total_pages):
            page = doc.load_page(page_num)
            text = page.get_text()
            
            if text and text.strip():
                lines = [line.strip() for line in text.split("\n") if line.strip()]
                if lines:  # Only add if we have content
                    sections[f"Page {page_num + 1}"] = lines
        
        doc.close()
    
    # Remove empty sections
    sections = {k: v for k, v in sections.items() if v}
    
    print(f"✅ Extracted {len(sections)} sections with total {sum(len(v) for v in sections.values())} lines")
    
    # Reset file pointer again for any future reads
    pdf_file.seek(0)
    
    return sections


def extract_pdf_text(pdf_file) -> str:
    """
    Extract full text from PDF using PyMuPDF (fitz)
    Returns a single string with all text
    """
    pdf_file.seek(0)
    pdf_bytes = pdf_file.read()
    
    if len(pdf_bytes) == 0:
        return ""
    
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    full_text = ""
    
    for page_num in range(len(doc)):
        page = doc.load_page(page_num)
        text = page.get_text()
        if text and text.strip():
            full_text += text + "\n"
    
    doc.close()
    pdf_file.seek(0)
    return full_text
