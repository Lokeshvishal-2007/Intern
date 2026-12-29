"""Run Tesseract and map word boxes back to original PDF page coordinates."""
import io
import os

import fitz
import numpy as np
import pytesseract
from PIL import Image
from pytesseract import Output

from app.services.image_preprocessor import preprocess

if os.getenv('TESSERACT_CMD'):
    pytesseract.pytesseract.tesseract_cmd = os.environ['TESSERACT_CMD']


def recognize_page(page: fitz.Page, language: str = 'eng') -> dict:
    scale = 2.5
    pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
    image = np.asarray(Image.open(io.BytesIO(pix.tobytes('png'))).convert('RGB'))
    prepared = preprocess(image)
    data = pytesseract.image_to_data(
        prepared.image, lang=language, config='--oem 3 --psm 3', output_type=Output.DICT
    )
    words = []
    for i, raw in enumerate(data['text']):
        word = raw.strip()
        try:
            confidence = float(data['conf'][i])
        except (ValueError, TypeError):
            confidence = -1
        if not word or confidence < 0:
            continue

        left, top = data['left'][i], data['top'][i]
        right, bottom = left + data['width'][i], top + data['height'][i]
        corners = np.array([[[left, top], [right, top], [right, bottom], [left, bottom]]], dtype=np.float32)
        original = cv2_transform(corners, prepared.inverse_deskew)[0]
        x0 = max(0.0, float(original[:, 0].min()) / scale)
        y0 = max(0.0, float(original[:, 1].min()) / scale)
        x1 = min(float(page.rect.width), float(original[:, 0].max()) / scale)
        y1 = min(float(page.rect.height), float(original[:, 1].max()) / scale)
        if x1 <= x0 or y1 <= y0:
            continue
        words.append({
            'text': word,
            'confidence': confidence,
            'line': f"{data['block_num'][i]}:{data['par_num'][i]}:{data['line_num'][i]}",
            'box': (x0, y0, x1, y1),
        })
    mean_confidence = sum(item['confidence'] for item in words) / len(words) if words else None
    return {'words': words, 'confidence': mean_confidence}


def cv2_transform(points: np.ndarray, matrix: np.ndarray) -> np.ndarray:
    """Apply an affine transform without exposing OpenCV to callers."""
    import cv2
    return cv2.transform(points, matrix)
