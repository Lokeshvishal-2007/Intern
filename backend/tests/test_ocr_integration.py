"""Real Tesseract end-to-end test over a generated image-only PDF fixture."""
import io
import time

import fitz
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont

from app.main import app

pytestmark = pytest.mark.integration


def make_scanned_pdf(path, with_text_page=False):
    image = Image.new('RGB', (1600, 2200), 'white')
    draw = ImageDraw.Draw(image)
    font_path = r'C:\Windows\Fonts\arial.ttf'
    font = ImageFont.truetype(font_path, 82) if __import__('os').path.exists(font_path) else ImageFont.load_default()
    draw.text((140, 260), 'SEARCHABLE OCR TEST 12345', fill='black', font=font)
    stream = io.BytesIO()
    image.save(stream, format='PNG')
    doc = fitz.open()
    if with_text_page:
        text_page = doc.new_page(width=595, height=842)
        text_page.insert_textbox(
            fitz.Rect(50, 80, 540, 300),
            'This digitally authored page remains selectable without OCR processing.',
            fontsize=12,
        )
    page = doc.new_page(width=595, height=842)
    page.insert_image(page.rect, stream=stream.getvalue())
    doc.save(path)
    doc.close()


def test_real_ocr_api_and_searchable_download(tmp_path):
    import pytesseract
    try:
        pytesseract.get_tesseract_version()
        langs = pytesseract.get_languages(config='')
    except Exception as exc:
        pytest.skip(f'Tesseract executable is unavailable: {exc}')
    if 'eng' not in langs:
        pytest.skip('Tesseract English traineddata is unavailable.')

    source = tmp_path / 'scanned-real-ocr.pdf'
    make_scanned_pdf(source)
    with TestClient(app) as client:
        assert client.get('/api/health').json()['status'] == 'ok'
        with source.open('rb') as pdf:
            upload = client.post('/api/ocr/upload', files={'file': (source.name, pdf, 'application/pdf')})
        assert upload.status_code == 200, upload.text
        task_id = upload.json()['task_id']
        started = client.post('/api/ocr/process', json={'task_id': task_id, 'language': 'eng'})
        assert started.status_code == 200, started.text

        deadline = time.monotonic() + 120
        state = started.json()
        while state['status'] in {'queued', 'processing'} and time.monotonic() < deadline:
            time.sleep(0.25)
            state = client.get(f'/api/ocr/status/{task_id}').json()
        assert state['status'] == 'complete', state

        text_response = client.get(f'/api/ocr/text/{task_id}')
        assert text_response.status_code == 200
        extracted = text_response.json()['text'].upper()
        assert 'SEARCHABLE' in extracted and '12345' in extracted
        assert state['pages'][0]['confidence'] is not None
        assert state['pages'][0]['words']
        assert state['pages'][0]['words'][0]['box']

        results = client.get(f'/api/ocr/results/{task_id}')
        assert results.status_code == 200
        assert 'SEARCHABLE' in results.json()['text'].upper()
        text_download = client.get(f'/api/ocr/download-text/{task_id}')
        assert text_download.status_code == 200
        assert 'SEARCHABLE' in text_download.text.upper()
        assert 'attachment' in text_download.headers['content-disposition']

        download = client.get(f'/api/ocr/download/{task_id}')
        assert download.status_code == 200
        output = fitz.open(stream=download.content, filetype='pdf')
        assert output.page_count == 1
        with fitz.open(source) as original:
            assert output[0].rect == original[0].rect
            assert output[0].get_pixmap().samples == original[0].get_pixmap().samples
        searchable = output[0].get_text('text').upper()
        assert 'SEARCHABLE' in searchable and '12345' in searchable
        assert output[0].search_for('SEARCHABLE')
        output.close()


def test_mixed_pdf_preserves_digital_text_and_ocr_page(tmp_path):
    source = tmp_path / 'mixed-real-ocr.pdf'
    make_scanned_pdf(source, with_text_page=True)
    with TestClient(app) as client:
        with source.open('rb') as pdf:
            upload = client.post('/api/ocr/upload', files={'file': (source.name, pdf, 'application/pdf')})
        assert upload.status_code == 200, upload.text
        assert [page['kind'] for page in upload.json()['pages']] == ['text', 'image']
        task_id = upload.json()['task_id']
        started = client.post('/api/ocr/process', json={'task_id': task_id, 'language': 'eng'})
        assert started.status_code == 200, started.text

        deadline = time.monotonic() + 120
        state = started.json()
        while state['status'] in {'queued', 'processing'} and time.monotonic() < deadline:
            time.sleep(0.25)
            state = client.get(f'/api/ocr/status/{task_id}').json()
        assert state['status'] == 'complete', state
        assert [page['status'] for page in state['pages']] == ['skipped', 'complete']
        assert 'digitally authored' in state['pages'][0]['text']
        assert 'SEARCHABLE' in state['pages'][1]['text'].upper()

        download = client.get(f'/api/ocr/download/{task_id}')
        assert download.status_code == 200
        output = fitz.open(stream=download.content, filetype='pdf')
        assert output.page_count == 2
        assert 'digitally authored' in output[0].get_text('text')
        assert 'SEARCHABLE' in output[1].get_text('text').upper()
        output.close()


def test_smart_punctuation_pdf_is_searchable(tmp_path):
    source = tmp_path / 'smart-punctuation.pdf'
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    image = Image.new('RGB', (1600, 2200), 'white')
    font = ImageFont.truetype(r'C:\Windows\Fonts\arial.ttf', 82)
    ImageDraw.Draw(image).text((140, 260), 'READER’S GUIDE 12345', fill='black', font=font)
    stream = io.BytesIO()
    image.save(stream, format='PNG')
    page.insert_image(page.rect, stream=stream.getvalue())
    doc.save(source)
    doc.close()

    with TestClient(app) as client:
        with source.open('rb') as pdf:
            upload = client.post('/api/ocr/upload', files={'file': (source.name, pdf, 'application/pdf')})
        assert upload.status_code == 200, upload.text
        task_id = upload.json()['task_id']
        started = client.post('/api/ocr/process', json={'task_id': task_id, 'language': 'eng'})
        assert started.status_code == 200, started.text

        deadline = time.monotonic() + 120
        state = started.json()
        while state['status'] in {'queued', 'processing'} and time.monotonic() < deadline:
            time.sleep(0.25)
            state = client.get(f'/api/ocr/status/{task_id}').json()
        assert state['status'] == 'complete', state
        output = client.get(f'/api/ocr/download/{task_id}')
        assert output.status_code == 200
        searchable = fitz.open(stream=output.content, filetype='pdf')
        assert "READER'S" in searchable[0].get_text('text').upper()
        assert 'GUIDE' in searchable[0].get_text('text').upper()
        searchable.close()
