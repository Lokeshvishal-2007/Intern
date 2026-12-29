import uuid
import subprocess
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, Form, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
import pdfplumber
import openpyxl

from ocr_utils import pdf_ocr_to_excel

app = FastAPI(title="iLovePDF Clone - Backend Module")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

TEMP_DIR = Path("temp")
TEMP_DIR.mkdir(exist_ok=True)


def cleanup_files(*paths: Path):
    """Delete temporary uploaded and converted files after download."""
    for p in paths:
        if p.exists():
            p.unlink(missing_ok=True)


# ---------------------------------------------------------
# 1. EXCEL -> PDF (LibreOffice Headless)
# ---------------------------------------------------------
@app.post("/excel-to-pdf")
async def excel_to_pdf(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
):
    job_id = str(uuid.uuid4())
    ext = Path(file.filename).suffix or ".xlsx"
    input_path = TEMP_DIR / f"{job_id}{ext}"
    output_path = TEMP_DIR / f"{job_id}.pdf"

    input_path.write_bytes(await file.read())

    result = subprocess.run(
        [
            "soffice", "--headless", "--convert-to", "pdf",
            "--outdir", str(TEMP_DIR), str(input_path),
        ],
        capture_output=True,
        text=True,
    )

    if result.returncode != 0 or not output_path.exists():
        cleanup_files(input_path)
        return JSONResponse(
            status_code=500,
            content={"error": "Conversion failed", "details": result.stderr},
        )

    background_tasks.add_task(cleanup_files, input_path, output_path)
    return FileResponse(
        path=output_path,
        media_type="application/pdf",
        filename=f"{Path(file.filename).stem}.pdf",
    )


# ---------------------------------------------------------
# 2. PDF -> EXCEL (No OCR + Optional OCR)
# ---------------------------------------------------------
@app.post("/pdf-to-excel")
async def pdf_to_excel(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    one_sheet: bool = Form(False),
    use_ocr: bool = Form(False),
    lang: str = Form("eng"),
):
    job_id = str(uuid.uuid4())
    input_path = TEMP_DIR / f"{job_id}.pdf"
    output_path = TEMP_DIR / f"{job_id}.xlsx"

    input_path.write_bytes(await file.read())

    if use_ocr:
        pdf_ocr_to_excel(
            str(input_path), str(output_path), lang=lang, one_sheet=one_sheet
        )
    else:
        wb = openpyxl.Workbook()
        ws = wb.active if one_sheet else None
        if one_sheet:
            ws.title = "All_Pages"

        with pdfplumber.open(input_path) as pdf:
            for i, page in enumerate(pdf.pages, start=1):
                if not one_sheet:
                    ws = wb.active if i == 1 else wb.create_sheet()
                    ws.title = f"Page_{i}"

                tables = page.extract_tables()
                if tables:
                    for table in tables:
                        for row in table:
                            ws.append([cell if cell is not None else "" for cell in row])
                        if one_sheet:
                            ws.append([])
                else:
                    text = page.extract_text() or ""
                    for line in text.splitlines():
                        ws.append([line])

        wb.save(output_path)

    background_tasks.add_task(cleanup_files, input_path, output_path)
    return FileResponse(
        path=output_path,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=f"{Path(file.filename).stem}.xlsx",
    )
