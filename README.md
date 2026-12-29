# PDF Compression API

A Flask API that compresses PDFs with PyMuPDF. It has no web interface,
database, or accounts. Uploaded and compressed PDFs are processed in memory.

## Requirements

- Python 3.9 or newer
- Dependencies from `requirements.txt`

## Run locally on Windows

From PowerShell in this project folder:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

The API listens at <http://127.0.0.1:5000>.

## Run locally on Linux

Install Python and pip using your distribution's package manager. For Debian
or Ubuntu:

```bash
sudo apt update
sudo apt install python3 python3-venv python3-pip
```

Then from this project folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

The API listens at <http://127.0.0.1:5000>.

## API

`GET /` returns a JSON status response.

`POST /compress` accepts multipart form data with:

- `file`: a PDF file
- `level`: `/screen` (high compression), `/ebook` (recommended), or `/printer` (high quality)

Example PowerShell request that saves the compressed PDF:

```powershell
curl.exe -F "file=@sample.pdf" -F "level=/ebook" -D response-headers.txt -o compressed.pdf http://127.0.0.1:5000/compress
```

Successful responses are PDF downloads. Response headers include the original
and result sizes, percent saved, and whether the original was already
optimized. Errors return JSON.

Uploads are limited to 20 MB. The API rejects invalid PDF headers,
password-protected PDFs, and damaged or unreadable PDFs. When compression
cannot make the PDF smaller, it returns the original file and marks it as
already optimized.

## Deploy on Render

1. Push this project to a GitHub repository.
2. In Render, create a **New Web Service** and connect the repository.
3. Choose **Docker** as the runtime. The included Dockerfile installs the
   Python dependencies and runs Gunicorn.
4. Deploy. Render supplies the `PORT` environment variable; the container uses
   it automatically. No database or extra environment variables are needed.
