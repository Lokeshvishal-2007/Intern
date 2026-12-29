import pytest
from app.models.schemas import ProcessRequest

def test_language_codes_support_multiple_tesseract_languages():
    assert ProcessRequest(task_id='a', language='eng+tam').language == 'eng+tam'

def test_language_codes_reject_invalid_values():
    with pytest.raises(ValueError):
        ProcessRequest(task_id='a', language='english')
