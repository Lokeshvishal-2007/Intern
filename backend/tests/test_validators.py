from io import BytesIO
import fitz
import pytest
from fastapi import HTTPException, UploadFile
from app.utils.validators import validate_pdf_upload

def sample_pdf(text='A meaningful selectable text paragraph for OCR classification.'):
    doc=fitz.open();page=doc.new_page();page.insert_text((72,72),text);data=doc.tobytes();doc.close();return data

@pytest.mark.asyncio
async def test_valid_pdf_upload():
    data,count=await validate_pdf_upload(UploadFile(filename='sample.pdf',file=BytesIO(sample_pdf())))
    assert data.startswith(b'%PDF-') and count==1

@pytest.mark.asyncio
async def test_rejects_non_pdf_extension():
    with pytest.raises(HTTPException) as error:
        await validate_pdf_upload(UploadFile(filename='sample.txt',file=BytesIO(b'%PDF-fake')))
    assert error.value.status_code==415

@pytest.mark.asyncio
async def test_rejects_invalid_pdf_signature():
    with pytest.raises(HTTPException) as error:
        await validate_pdf_upload(UploadFile(filename='sample.pdf',file=BytesIO(b'not pdf')))
    assert error.value.status_code==415
