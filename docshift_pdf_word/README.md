# DOCSHIFT PDF/Word Backend

This is the isolated Flask API backend for PDF-to-Word and Word-to-PDF conversion. It is namespaced under `docshift_pdf_word` to reduce filename and Python import collisions when combined with other team projects. It does not include or modify the DOCSHIFT website frontend.

## Requirements

- Python 3.10 or later.
- LibreOffice installed for DOCX-to-PDF conversion. The backend looks for `soffice` on `PATH` and checks standard Windows installation folders.

## Run on Windows (PowerShell)

From `DOCSHIFT_Backend`:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r .\docshift_pdf_word\requirements.txt
python -m docshift_pdf_word
```

By default, the API listens on `http://127.0.0.1:5097`. Set `$env:PORT` before starting it to use another port.

## API

- `GET /` — backend service and endpoint information.
- `GET /health` — health check.
- `POST /convert/pdf-to-word` — multipart upload with field `file`, expecting a PDF.
- `POST /convert/word-to-pdf` — multipart upload with field `file`, expecting a DOCX.

The conversion URLs are kept compatible with the original DOCSHIFT frontend. When the frontend and backend run on different origins, configure the frontend's API base URL and the backend's allowed-origin policy for the intended deployment; this local backend does not enable permissive cross-origin access by default.

## Run tests

```powershell
python -m unittest discover -s .\docshift_pdf_word\tests -v
```

The tests cover conversion validation, API uploads and downloads, temporary-file cleanup, and handling when LibreOffice is unavailable. The real DOCX-to-PDF conversion test runs only when LibreOffice is installed.

## Security and operational notes

- Uploads are limited to 20 MB.
- Upload names are sanitized, and only the expected file extensions are accepted.
- Uploaded and converted documents are stored in per-request temporary directories and removed after the response is sent or closed.
- Downloads are streamed with no-cache headers; converted files are not retained for later downloads.
- Run behind a production-ready server with deployment-specific HTTPS, authentication/rate limiting as needed, and appropriate storage and retention controls before public exposure. The built-in Flask server is for local development.
