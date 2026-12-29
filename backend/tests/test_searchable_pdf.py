import os

import fitz
import pytest

from app.services.searchable_pdf import add_invisible_words


def test_smart_punctuation_uses_available_unicode_font():
    if not os.path.isfile(r'C:\Windows\Fonts\arial.ttf'):
        pytest.skip('Test requires the standard Windows Arial font.')

    doc = fitz.open()
    page = doc.new_page()
    add_invisible_words(page, [{
        'text': 'reader’s',
        'box': (50, 50, 130, 75),
    }])

    assert 'reader’s' in page.get_text()
    doc.close()
