from pathlib import Path
import fitz
from fastapi import HTTPException, UploadFile
MAX_UPLOAD_BYTES = 50 * 1024 * 1024
MAX_PAGES = 300

async def validate_pdf_upload(upload: UploadFile) -> tuple[bytes, int]:
    name = Path(upload.filename or 'document.pdf').name
    if Path(name).suffix.lower() != '.pdf':
        raise HTTPException(415, 'Upload a PDF file.')
    data = await upload.read(MAX_UPLOAD_BYTES + 1)
    if not data:
        raise HTTPException(400, 'The uploaded file is empty.')
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, 'PDFs must be 50 MB or smaller.')
    if not data.startswith(b'%PDF-'):
        raise HTTPException(415, 'The file does not have a valid PDF signature.')
    try:
        with fitz.open(stream=data, filetype='pdf') as doc:
            if doc.is_encrypted:
                raise HTTPException(422, 'Password-protected PDFs are not supported.')
            if not 1 <= doc.page_count <= MAX_PAGES:
                raise HTTPException(422, f'PDFs must contain between 1 and {MAX_PAGES} pages.')
            return data, doc.page_count
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(422, 'The PDF could not be opened.') from exc
