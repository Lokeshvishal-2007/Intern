import logging
import os
import tempfile
from collections.abc import Callable, Iterator
from pathlib import Path

from flask import Flask, Response, jsonify, request
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.utils import secure_filename

from docshift_pdf_word.services.pdf_converter import convert_pdf_to_word
from docshift_pdf_word.services.word_converter import convert_word_to_pdf

MAX_UPLOAD_BYTES = 20 * 1024 * 1024


def stream_conversion_and_cleanup(path: Path, cleanup: Callable[[], None]) -> Iterator[bytes]:
    try:
        with path.open("rb") as converted_file:
            while True:
                chunk = converted_file.read(64 * 1024)
                if not chunk:
                    break
                yield chunk
    finally:
        cleanup()


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(MAX_CONTENT_LENGTH=MAX_UPLOAD_BYTES)
    if test_config:
        app.config.update(test_config)
    logging.basicConfig(level=logging.INFO)

    @app.errorhandler(RequestEntityTooLarge)
    def too_large(_error):
        return jsonify(error="File is too large. The maximum upload size is 20 MB."), 413

    @app.get("/")
    def api_info():
        return jsonify(
            service="DOCSHIFT PDF/Word API",
            endpoints={
                "health": "/health",
                "pdf_to_word": "/convert/pdf-to-word",
                "word_to_pdf": "/convert/word-to-pdf",
            },
        )

    @app.get("/health")
    def health():
        return jsonify(status="ok")

    def convert_upload(expected_extension, output_extension, converter):
        uploaded = request.files.get("file")
        if uploaded is None or not uploaded.filename:
            return jsonify(error="Choose a file to convert."), 400

        original_name = secure_filename(uploaded.filename)
        if not original_name or Path(original_name).suffix.lower() != expected_extension:
            return jsonify(error=f"Please upload a {expected_extension[1:].upper()} file."), 400

        temporary_files = tempfile.TemporaryDirectory(prefix="docshift-")
        temp_folder = Path(temporary_files.name)
        input_path = temp_folder / f"source{expected_extension}"
        output_path = temp_folder / f"converted{output_extension}"
        response_owns_temp_folder = False
        try:
            uploaded.save(input_path)
            if input_path.stat().st_size == 0:
                return jsonify(error="The uploaded file is empty."), 400
            converter(input_path, output_path)
            if not output_path.is_file() or output_path.stat().st_size == 0:
                raise RuntimeError("The converter did not produce a downloadable file.")
            download_name = f"{Path(original_name).stem}{output_extension}"
            content_type = (
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                if output_extension == ".docx"
                else "application/pdf"
            )
            response = Response(
                stream_conversion_and_cleanup(output_path, temporary_files.cleanup),
                mimetype=content_type,
                headers={
                    "Content-Disposition": f'attachment; filename="{download_name}"',
                    "Content-Length": str(output_path.stat().st_size),
                    "Cache-Control": "no-store",
                    "Pragma": "no-cache",
                    "X-Content-Type-Options": "nosniff",
                },
            )
            response.call_on_close(temporary_files.cleanup)
            response_owns_temp_folder = True
            return response
        except ValueError as error:
            return jsonify(error=str(error)), 400
        except RuntimeError as error:
            return jsonify(error=str(error)), 503
        except Exception:
            app.logger.exception("Document conversion failed")
            return jsonify(error="Conversion failed due to an unexpected server error."), 500
        finally:
            if not response_owns_temp_folder:
                temporary_files.cleanup()

    @app.post("/convert/pdf-to-word")
    def pdf_to_word():
        return convert_upload(".pdf", ".docx", convert_pdf_to_word)

    @app.post("/convert/word-to-pdf")
    def word_to_pdf():
        return convert_upload(".docx", ".pdf", convert_word_to_pdf)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5097")), debug=False)
