import io
import os
from pathlib import Path

from flask import Flask, jsonify, request, send_file
import pymupdf
from werkzeug.utils import secure_filename


app = Flask(__name__, static_folder=None)

MAX_FILE_SIZE = 20 * 1024 * 1024
app.config["MAX_CONTENT_LENGTH"] = MAX_FILE_SIZE + 64 * 1024

COMPRESSION_LEVELS = {
    "/screen": {"dpi_threshold": 100, "dpi_target": 72, "quality": 40},
    "/ebook": {"dpi_threshold": 200, "dpi_target": 150, "quality": 65},
    "/printer": {"dpi_threshold": 330, "dpi_target": 300, "quality": 85},
}


@app.errorhandler(413)
def request_too_large(_error):
    return jsonify(error="The upload is too large. Maximum file size is 20 MB."), 413


@app.errorhandler(500)
def internal_server_error(_error):
    return jsonify(error="An unexpected server error occurred. Check the server logs and try again."), 500


@app.get("/")
def home():
    return jsonify(status="ok", service="PDF compression API")


@app.post("/compress")
def compress_pdf():
    upload = request.files.get("file")
    if upload is None or not upload.filename:
        return jsonify(error="Choose a PDF file to compress."), 400

    if Path(upload.filename).suffix.lower() != ".pdf":
        return jsonify(error="Only files with a .pdf extension are accepted."), 400

    level = request.form.get("level", "")
    if level not in COMPRESSION_LEVELS:
        return jsonify(error="Choose one of the available compression levels."), 400

    original_bytes = upload.stream.read(MAX_FILE_SIZE + 1)
    if len(original_bytes) > MAX_FILE_SIZE:
        return jsonify(error="The file is too large. Maximum file size is 20 MB."), 413
    if not original_bytes.startswith(b"%PDF-"):
        return jsonify(error="This file does not have a valid PDF header."), 400

    try:
        with pymupdf.open(stream=original_bytes, filetype="pdf") as doc:
            if doc.needs_pass or doc.is_encrypted:
                return jsonify(error="Password-protected PDFs are not supported. Remove the password and try again."), 422
            if doc.is_repaired:
                return jsonify(error="This PDF appears damaged. Please repair it or export a new copy, then try again."), 422

            doc.rewrite_images(**COMPRESSION_LEVELS[level])
            doc.subset_fonts()

            compressed_output = io.BytesIO()
            doc.save(compressed_output, garbage=4, deflate=True, use_objstms=1)
            compressed_bytes = compressed_output.getvalue()
    except (pymupdf.FileDataError, pymupdf.mupdf.FzErrorBase):
        return jsonify(error="This PDF is damaged or unreadable. Please repair it or export a new copy, then try again."), 422

    already_optimized = len(compressed_bytes) >= len(original_bytes)
    result_bytes = original_bytes if already_optimized else compressed_bytes
    saved_percent = 0.0
    if not already_optimized:
        saved_percent = (len(original_bytes) - len(compressed_bytes)) / len(original_bytes) * 100

    safe_name = secure_filename(upload.filename) or "document.pdf"
    download_name = f"{Path(safe_name).stem}-compressed.pdf"
    response = send_file(
        io.BytesIO(result_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=download_name,
    )
    response.headers["X-Original-Size"] = str(len(original_bytes))
    response.headers["X-Result-Size"] = str(len(result_bytes))
    response.headers["X-Saved-Percent"] = f"{saved_percent:.1f}"
    response.headers["X-Already-Optimized"] = "true" if already_optimized else "false"
    response.headers["Cache-Control"] = "no-store"
    return response


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")), debug=False)
