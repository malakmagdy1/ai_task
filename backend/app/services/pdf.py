import fitz


class PDFValidationError(ValueError):
    pass


def extract_pages(content: bytes) -> list[tuple[int, str]]:
    try:
        with fitz.open(stream=content, filetype='pdf') as pdf:
            if pdf.is_encrypted:
                raise PDFValidationError('Password-protected PDFs are not supported.')
            pages = [(i + 1, page.get_text('text').strip()) for i, page in enumerate(pdf)]
    except PDFValidationError:
        raise
    except Exception as exc:
        raise PDFValidationError('The PDF is invalid or cannot be read.') from exc
    if not any(text for _, text in pages):
        raise PDFValidationError('No selectable text found. Scanned PDFs need OCR, which is not supported yet.')
    return pages


def chunk_pages(pages: list[tuple[int, str]], size: int = 900, overlap: int = 150) -> list[tuple[int, str]]:
    if size <= overlap or overlap < 0:
        raise ValueError('Chunk size must be greater than overlap.')
    chunks = []
    for page, text in pages:
        text = ' '.join(text.split())
        offset = 0
        while offset < len(text):
            part = text[offset:offset + size]
            if part.strip():
                chunks.append((page, part))
            if offset + size >= len(text):
                break
            offset += size - overlap
    return chunks
