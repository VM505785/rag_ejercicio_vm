# src/ocr.py

import logging
from typing import List

import pytesseract
from pdf2image import convert_from_path
from PyPDF2 import PdfReader

from src.utils import clean_text, setup_logging

setup_logging()
logger = logging.getLogger(__name__)


def extract_text_from_pdf(file_path: str) -> str:
    """
    Extract text from PDF using hybrid approach:
    1. Try direct text extraction (fast)
    2. If poor results: fallback to OCR (robust)
    """

    logger.info(f"Starting text extraction for: {file_path}")

    text = extract_text_with_pypdf(file_path)

    # si el texto es muy corto usar OCR
    if not text or len(text.strip()) < 200:
        logger.info("Low text detected, switching to OCR...")
        text = extract_text_with_ocr(file_path)

    cleaned = clean_text(text)
    logger.info(f"Finished text extraction for: {file_path}")

    return cleaned


# -------------------------------
# Método 1: PyPDF2 (rápido)
# -------------------------------
def extract_text_with_pypdf(file_path: str) -> str:
    text = ""

    try:
        reader = PdfReader(file_path)

        for i, page in enumerate(reader.pages):
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n"
            else:
                logger.debug(f"No text on page {i}")

        logger.info("PyPDF extraction completed")

    except Exception as e:
        logger.error(f"PyPDF extraction failed: {e}")

    return text


# -------------------------------
# Método 2: OCR 
# -------------------------------
def extract_text_with_ocr(file_path: str) -> str:
    text = ""

    try:
        images = convert_from_path(file_path)

        for i, img in enumerate(images):
            logger.info(f"OCR processing page {i}")
            ocr_text = pytesseract.image_to_string(img, lang="spa")
            text += ocr_text + "\n"

        logger.info("OCR extraction completed")

    except Exception as e:
        logger.error(f"OCR extraction failed: {e}")

    return text