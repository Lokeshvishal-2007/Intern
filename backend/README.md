# Backend

FastAPI OCR service. Install `requirements.txt`, then run `python -m uvicorn app.main:app --reload --port 8000` from this directory. The separately installed Tesseract executable must be on PATH. Set `TESSERACT_CMD` when needed; set `OCR_UNICODE_FONT` to a font with glyphs for OCR language scripts (the Windows Nirmala font is detected by default).

Run tests from this directory with `python -m pytest`. Use `python -m app.services.evaluation_runner RESULTS.json REFERENCE.txt` to calculate page-level CER, WER, time, and confidence summaries from an OCR JSON export and form-feed-separated ground truth.
