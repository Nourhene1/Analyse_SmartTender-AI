# app/services/pdf_service.py
import io
import PyPDF2
import pdfplumber
from typing import Optional

def extract_text_from_pdf(pdf_bytes: bytes) -> str:
    """
    Extrait le texte d'un PDF avec plusieurs stratégies de fallback
    """
    # Strategy 1: Try pdfplumber (best quality)
    try:
        text = extract_with_pdfplumber(pdf_bytes)
        if text and len(text.strip()) > 50:
            print(f"✅ PDF extracted with pdfplumber: {len(text)} chars")
            return text
    except Exception as e:
        print(f"⚠️ pdfplumber failed: {e}")
    
    # Strategy 2: Fallback to PyPDF2
    try:
        text = extract_with_pypdf2(pdf_bytes)
        if text and len(text.strip()) > 50:
            print(f"✅ PDF extracted with PyPDF2: {len(text)} chars")
            return text
    except Exception as e:
        print(f"⚠️ PyPDF2 failed: {e}")
    
    # Strategy 3: Try pymupdf (if installed)
    try:
        text = extract_with_pymupdf(pdf_bytes)
        if text and len(text.strip()) > 50:
            print(f"✅ PDF extracted with PyMuPDF: {len(text)} chars")
            return text
    except Exception as e:
        print(f"⚠️ PyMuPDF not available or failed: {e}")
    
    raise Exception("Impossible d'extraire le texte du PDF avec aucune méthode")


def extract_with_pdfplumber(pdf_bytes: bytes) -> str:
    """Extract text using pdfplumber (best for complex layouts)"""
    pdf_file = io.BytesIO(pdf_bytes)
    text_parts = []
    
    with pdfplumber.open(pdf_file) as pdf:
        for page_num, page in enumerate(pdf.pages, 1):
            try:
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(page_text)
            except Exception as e:
                print(f"⚠️ Error extracting page {page_num}: {e}")
                continue
    
    return "\n\n".join(text_parts)


def extract_with_pypdf2(pdf_bytes: bytes) -> str:
    """Extract text using PyPDF2 (fallback)"""
    pdf_file = io.BytesIO(pdf_bytes)
    reader = PyPDF2.PdfReader(pdf_file)
    text_parts = []
    
    for page_num, page in enumerate(reader.pages, 1):
        try:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
        except Exception as e:
            print(f"⚠️ Error extracting page {page_num}: {e}")
            continue
    
    return "\n\n".join(text_parts)


def extract_with_pymupdf(pdf_bytes: bytes) -> str:
    """Extract text using PyMuPDF/fitz (optional, best quality)"""
    try:
        import fitz  # PyMuPDF
        
        pdf_file = io.BytesIO(pdf_bytes)
        doc = fitz.open(stream=pdf_file, filetype="pdf")
        text_parts = []
        
        for page_num in range(len(doc)):
            try:
                page = doc[page_num]
                page_text = page.get_text()
                if page_text:
                    text_parts.append(page_text)
            except Exception as e:
                print(f"⚠️ Error extracting page {page_num + 1}: {e}")
                continue
        
        doc.close()
        return "\n\n".join(text_parts)
    except ImportError:
        raise Exception("PyMuPDF not installed")


def clean_extracted_text(text: str) -> str:
    """Clean and normalize extracted text"""
    if not text:
        return ""
    
    # Remove excessive whitespace
    lines = [line.strip() for line in text.split('\n')]
    lines = [line for line in lines if line]
    
    # Join with single newlines
    cleaned = '\n'.join(lines)
    
    # Remove multiple spaces
    import re
    cleaned = re.sub(r' +', ' ', cleaned)
    
    return cleaned