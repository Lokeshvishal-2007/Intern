"""Add invisible OCR spans using fonts that can encode their characters."""
import os
from functools import lru_cache
from pathlib import Path
import fitz


@lru_cache(maxsize=128)
def _unicode_font(characters: tuple[int, ...]) -> str | None:
    configured = os.getenv('OCR_UNICODE_FONT')
    candidates = [configured] if configured else []
    candidates += [r'C:\Windows\Fonts\Nirmala.ttf', '/usr/share/fonts/truetype/noto/NotoSansTamil-Regular.ttf',
                   r'C:\Windows\Fonts\arial.ttf', r'C:\Windows\Fonts\calibri.ttf',
                   r'C:\Windows\Fonts\segoeui.ttf', '/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf']
    for path in candidates:
        if path and Path(path).is_file():
            font = fitz.Font(fontfile=str(path))
            if all(font.has_glyph(codepoint) for codepoint in characters):
                return str(path)
    return None


def add_invisible_words(page: fitz.Page, words: list[dict]) -> None:
    for word in words:
        x0, y0, x1, y1 = word['box']
        rect = fitz.Rect(x0, y0, x1, y1) & page.rect
        if rect.is_empty or rect.width <= 0 or rect.height <= 0:
            continue
        text = word['text']
        needs_unicode_font = not text.isascii()
        unicode_font = _unicode_font(tuple(sorted({ord(char) for char in text if not char.isascii()}))) if needs_unicode_font else None
        if needs_unicode_font and not unicode_font:
            raise RuntimeError('No installed Unicode font supports all OCR characters in this word. Set OCR_UNICODE_FONT.')
        font_name = 'ocrunicode' if needs_unicode_font else 'helv'
        font = fitz.Font(fontfile=unicode_font) if needs_unicode_font else fitz.Font(fontname='helv')
        natural_width = max(0.01, font.text_length(text, fontsize=1))
        fontsize = max(2.0, min(72.0, rect.height * 0.82, rect.width / natural_width))
        baseline = min(rect.y1 - 0.1, rect.y0 + rect.height * 0.88)
        page.insert_text((rect.x0, baseline), text, fontsize=fontsize, fontname=font_name,
                         fontfile=unicode_font if needs_unicode_font else None,
                         render_mode=3, overlay=True)
