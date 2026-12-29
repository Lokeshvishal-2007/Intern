import pytest
from app.services.evaluation import cer, wer

def test_cer_exact_match():
    assert cer('paper trail', 'paper trail') == 0

def test_cer_edits():
    assert cer('cat', 'cut') == pytest.approx(1 / 3)

def test_wer_exact_match():
    assert wer('one two', 'one two') == 0

def test_wer_insertions():
    assert wer('one two', 'one very two') == pytest.approx(0.5)

def test_empty_reference_is_defined():
    assert cer('', 'abc') == 3
    assert wer('', 'one two') == 2
