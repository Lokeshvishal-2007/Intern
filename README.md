# Searchable PDF OCR Backend

This project contains the FastAPI OCR backend. The frontend has been removed so the backend can be merged independently.

## Prerequisites and launch

Install Python 3.10+, Tesseract OCR, and its English language data. From the project root:

```powershell
py -3.10 -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\start_ocr_app.bat
```

The API is available at http://127.0.0.1:8000 and its interactive documentation at http://127.0.0.1:8000/docs. For manual launch, run `python -m uvicorn app.main:app --reload --port 8000` from `backend`. Run backend tests from `backend` with `python -m pytest`.

## Dataset management

Place supplied documents in `backend/datasets/{scanned,printed,handwritten,tables,low_quality,english,tamil}`. Held-out evaluation documents belong under `backend/datasets/evaluation`; place matching UTF-8 ground truth files in `evaluation/ground_truth`. Keep future training data under `datasets/training`, separate from evaluation. Check licenses before adding or redistributing data.

## API

- `POST /api/ocr/upload` — multipart `file`; returns task ID, metadata, and page analysis.
- `POST /api/ocr/process` — JSON `{ "task_id": "...", "language": "eng" }`.
- `GET /api/ocr/status/{task_id}` — progress and page results.
- `GET /api/ocr/results/{task_id}` — extracted page text and word-level OCR results.
- `GET /api/ocr/download/{task_id}` — searchable PDF.
- `GET /api/ocr/download-text/{task_id}` — plain-text download.
- `GET /api/ocr/text/{task_id}` — page-wise and joined extracted text JSON.
- `GET /api/ocr/text/{task_id}/plain` — plain text.
- `GET /api/ocr/text/{task_id}/download` — JSON file.
- `GET /api/pdf/analysis/{task_id}` — page-level analysis.

Jobs and task metadata are in process memory, so restarting the backend loses task lookup. Use a persistent queue and metadata store before multi-worker deployment. Temporary task files are removed after 24 hours.
