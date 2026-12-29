"""Evaluation metrics for OCR output; confidence is reported separately."""
from __future__ import annotations
import re

def _levenshtein(a: list[str], b: list[str]) -> int:
    previous = list(range(len(b) + 1))
    for i, left in enumerate(a, 1):
        current = [i]
        for j, right in enumerate(b, 1):
            current.append(min(current[-1] + 1, previous[j] + 1, previous[j - 1] + (left != right)))
        previous = current
    return previous[-1]

def cer(reference: str, hypothesis: str) -> float:
    ref = list(reference)
    return _levenshtein(ref, list(hypothesis)) / max(1, len(ref))

def wer(reference: str, hypothesis: str) -> float:
    ref = re.findall(r"\S+", reference)
    hyp = re.findall(r"\S+", hypothesis)
    return _levenshtein(ref, hyp) / max(1, len(ref))
