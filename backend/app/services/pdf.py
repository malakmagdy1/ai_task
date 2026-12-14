import pymupdf


class PDFValidationError(ValueError):
    pass


def extract_pages(content: bytes) -> list[tuple[int, str]]:
    try:
        with pymupdf.open(stream=content, filetype='pdf') as pdf:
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
            end = min(offset + size, len(text))
            if end < len(text):
                # Prefer cutting at a sentence/paragraph boundary after halfway.
                window = text[offset + size // 2:end]
                candidates = [window.rfind(token) for token in ('. ', '! ', '? ', '؛ ', '۔ ')]
                split_at = max(candidates)
                if split_at >= 0:
                    end = offset + size // 2 + split_at + 1
            part = text[offset:end]
            if part.strip():
                chunks.append((page, part))
            if end >= len(text):
                break
            offset = max(offset + 1, end - overlap)
    return chunks
