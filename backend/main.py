"""
AshPDF — Backend API
Run:  uvicorn main:app --reload
Docs: http://127.0.0.1:8000/docs
"""

import io
import zipfile
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

import jpg_to_pdf
import pdf_to_image

app = FastAPI(title="AshPDF API", version="1.0.0")

# Allow the local index.html (and any future frontend) to call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],       # tighten this in production
    allow_methods=["POST"],
    allow_headers=["*"],
)


# ── Health check ─────────────────────────────────────────────────────────────
@app.get("/")
def health():
    return {"status": "ok", "service": "AshPDF"}


# ── Tool 1: JPG → PDF ────────────────────────────────────────────────────────
@app.post(
    "/jpg-to-pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
    summary="Convert one or more images to a single PDF",
)
async def jpg_to_pdf_route(
    files: list[UploadFile] = File(..., description="JPEG / PNG / WEBP images"),
):
    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded.")

    allowed = {"image/jpeg", "image/png", "image/webp"}
    raw_images = []

    for f in files:
        if f.content_type not in allowed:
            raise HTTPException(
                status_code=415,
                detail=f"{f.filename} is not a supported image type.",
            )
        raw_images.append(await f.read())

    try:
        pdf_bytes = jpg_to_pdf.convert(raw_images)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="AshPDF_output.pdf"'},
    )


# ── Tool 2: PDF → Images ─────────────────────────────────────────────────────
@app.post(
    "/pdf-to-image",
    response_class=Response,
    responses={200: {"content": {"application/zip": {}}}},
    summary="Convert every PDF page to a JPEG — returns a ZIP",
)
async def pdf_to_image_route(
    file: UploadFile = File(..., description="A PDF file"),
    dpi: int = 200,
):
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=415, detail="Only PDF files are accepted.")

    raw_pdf = await file.read()

    try:
        pages = pdf_to_image.convert(raw_pdf, dpi=dpi)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    # Pack all page JPEGs into a single ZIP for download
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for i, jpg_bytes in enumerate(pages, start=1):
            zf.writestr(f"page_{i:03d}.jpg", jpg_bytes)

    return Response(
        content=zip_buf.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="AshPDF_pages.zip"'},
    )
