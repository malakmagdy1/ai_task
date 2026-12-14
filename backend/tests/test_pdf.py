import pymupdf
import pytest
from app.services.pdf import extract_pages, chunk_pages, PDFValidationError


def sample_pdf(text: str) -> bytes:
    document = pymupdf.open()
    page = document.new_page()
    if text:
        page.insert_text((70, 70), text)
    result = document.tobytes()
    document.close()
    return result


def test_extraction_keeps_page_number():
    assert extract_pages(sample_pdf('Annual leave is 21 days'))[0] == (1, 'Annual leave is 21 days')


def test_empty_scan_rejected():
    with pytest.raises(PDFValidationError, match='OCR'):
        extract_pages(sample_pdf(''))


def test_chunk_overlap():
    chunks = chunk_pages([(1, 'a' * 35)], size=20, overlap=5)
    assert len(chunks) == 2
    assert chunks[0][1][-5:] == chunks[1][1][:5]
