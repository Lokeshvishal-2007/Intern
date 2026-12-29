import logging
import os
import re
import secrets
import shutil
import time
import uuid
from pathlib import Path
from tempfile import gettempdir

from flask import Flask, jsonify, render_template_string, request, send_file, session
from werkzeug.utils import secure_filename

from . import converter as convert


app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(32)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024
app.config["PERMANENT_SESSION_LIFETIME"] = 60 * 60 * 24

STORAGE_ROOT = Path(gettempdir()) / "pdf-converter-web"
FILE_TTL_SECONDS = 60 * 60 * 24
OWNER_ID_PATTERN = re.compile(r"^[0-9a-f]{32}$")
CONVERSION_ID_PATTERN = re.compile(r"^[0-9a-f]{32}$")


PAGE = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light">
  <title>File converter</title>
  <style>
    :root {
      color-scheme: light;
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      color: #17243b;
      background: #f5f7fb;
      font-synthesis: none;
    }
    * { box-sizing: border-box; }
    body { margin: 0; min-width: 320px; }
    .shell { max-width: 1050px; margin: 0 auto; padding: 48px 24px 64px; }
    header { text-align: center; margin: 0 auto 34px; }
    .brand { display: inline-flex; gap: 9px; align-items: center; color: #52627b; font-size: 13px; font-weight: 750; letter-spacing: .12em; text-transform: uppercase; }
    .brand-mark { display: grid; width: 30px; height: 30px; place-items: center; border-radius: 10px; background: #e7edff; color: #4c63d2; font-size: 17px; }
    h1 { margin: 18px 0 9px; color: #14213a; font-size: clamp(30px, 5vw, 43px); letter-spacing: -.045em; }
    header p { max-width: 590px; margin: 0 auto; color: #68758a; font-size: 16px; line-height: 1.65; }
    .cards { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 20px; }
    .card, .result-card { border: 1px solid #e4e9f2; border-radius: 18px; background: #fff; box-shadow: 0 12px 35px rgba(27, 45, 80, .055); }
    .card { padding: 24px; }
    .card-heading { display: flex; align-items: center; gap: 14px; margin-bottom: 22px; }
    .file-icon { display: grid; flex: 0 0 48px; height: 48px; place-items: center; border-radius: 14px; background: #edf1ff; color: #5368d7; font-size: 14px; font-weight: 800; }
    .ppt-icon { background: #fff1e9; color: #d2693e; }
    h2 { margin: 0 0 4px; font-size: 18px; letter-spacing: -.02em; }
    .subheading { color: #8490a2; font-size: 13px; }
    .drop-zone { display: flex; min-height: 154px; flex-direction: column; justify-content: center; align-items: center; padding: 18px; border: 1.5px dashed #cbd4e3; border-radius: 13px; background: #fafbfe; text-align: center; transition: border-color .16s, background .16s; }
    .drop-zone.dragging { border-color: #6175de; background: #f1f3ff; }
    .upload-symbol { color: #7181d7; font-size: 25px; line-height: 1; }
    .drop-label { margin: 11px 0 4px; color: #35435b; font-size: 14px; font-weight: 650; }
    .file-hint { color: #909bae; font-size: 12px; }
    input[type=file] { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0, 0, 0, 0); white-space: nowrap; clip-path: inset(50%); }
    .browse { margin-top: 12px; padding: 0; border: 0; background: transparent; color: #4e62ce; font: inherit; font-size: 13px; font-weight: 700; cursor: pointer; }
    .convert-button, .download-button { display: inline-flex; min-height: 44px; align-items: center; justify-content: center; gap: 9px; padding: 0 17px; border: 0; border-radius: 10px; background: #5368d7; color: #fff; font: inherit; font-size: 14px; font-weight: 700; text-decoration: none; cursor: pointer; transition: background .16s, transform .16s; }
    .convert-button { width: 100%; margin-top: 16px; }
    .convert-button:hover, .download-button:hover { background: #4055c1; transform: translateY(-1px); }
    button:disabled { opacity: .65; cursor: wait; transform: none; }
    .spinner { display: none; width: 16px; height: 16px; border: 2px solid rgba(255,255,255,.45); border-top-color: white; border-radius: 50%; animation: spin .7s linear infinite; }
    .is-loading .spinner { display: inline-block; }
    @keyframes spin { to { transform: rotate(360deg); } }
    .file-name { max-width: 100%; overflow: hidden; color: #59677d; font-size: 12px; text-overflow: ellipsis; white-space: nowrap; }
    .error { display: none; margin: 22px 0 0; padding: 13px 15px; border: 1px solid #f0caca; border-radius: 11px; background: #fff4f3; color: #a33f3f; font-size: 14px; line-height: 1.5; }
    .error.visible { display: block; }
    .result-card { display: none; margin-top: 26px; padding: 20px; }
    .result-card.visible { display: block; }
    .result-heading { display: flex; align-items: center; justify-content: space-between; gap: 14px; margin-bottom: 14px; }
    .result-title { min-width: 0; }
    .result-title h2 { margin-bottom: 4px; }
    .result-title p { margin: 0; overflow: hidden; color: #8490a2; font-size: 13px; text-overflow: ellipsis; white-space: nowrap; }
    .download-button { flex: 0 0 auto; }
    iframe { display: block; width: 100%; height: min(68vh, 700px); min-height: 360px; border: 1px solid #e5e9f0; border-radius: 12px; background: #eef1f6; }
    footer { margin-top: 26px; color: #96a0b0; font-size: 12px; text-align: center; }
    @media (max-width: 700px) {
      .shell { padding: 32px 16px 42px; }
      .cards { grid-template-columns: 1fr; gap: 14px; }
      .card { padding: 19px; }
      .result-card { padding: 15px; }
      .result-heading { align-items: flex-start; }
      .download-button { min-height: 40px; padding: 0 12px; font-size: 13px; }
      iframe { height: 62vh; min-height: 300px; }
    }
    @media (max-width: 420px) {
      .result-heading { flex-direction: column; }
      .download-button { width: 100%; }
    }
  </style>
</head>
<body>
  <main class="shell">
    <header>
      <div class="brand"><span class="brand-mark" aria-hidden="true">↗</span> File Converter</div>
      <h1>Convert documents, simply.</h1>
      <p>Turn PDFs into editable PowerPoint slides, or save presentations as PDFs. Drop a file in and we’ll take it from here.</p>
    </header>

    <section class="cards" aria-label="Conversion options">
      <article class="card">
        <div class="card-heading">
          <div class="file-icon" aria-hidden="true">PDF</div>
          <div><h2>PDF to PowerPoint</h2><div class="subheading">Create an editable .pptx presentation</div></div>
        </div>
        <form class="convert-form" data-direction="pdf-to-ppt" data-extension=".pdf">
          <input type="file" name="file" accept=".pdf,application/pdf" required>
          <div class="drop-zone" tabindex="0" role="button" aria-label="Choose or drop a PDF file">
            <span class="upload-symbol" aria-hidden="true">↑</span>
            <span class="drop-label">Drop your PDF here</span>
            <span class="file-hint">PDF files · up to 50 MB</span>
            <button type="button" class="browse">Browse files</button>
          </div>
          <button type="submit" class="convert-button"><span class="spinner" aria-hidden="true"></span><span class="button-label">Convert to PowerPoint</span></button>
        </form>
      </article>

      <article class="card">
        <div class="card-heading">
          <div class="file-icon ppt-icon" aria-hidden="true">PPT</div>
          <div><h2>PowerPoint to PDF</h2><div class="subheading">Make a shareable .pdf document</div></div>
        </div>
        <form class="convert-form" data-direction="ppt-to-pdf" data-extension=".pptx">
          <input type="file" name="file" accept=".pptx,application/vnd.openxmlformats-officedocument.presentationml.presentation" required>
          <div class="drop-zone" tabindex="0" role="button" aria-label="Choose or drop a PowerPoint file">
            <span class="upload-symbol" aria-hidden="true">↑</span>
            <span class="drop-label">Drop your presentation here</span>
            <span class="file-hint">PPTX files · up to 50 MB</span>
            <button type="button" class="browse">Browse files</button>
          </div>
          <button type="submit" class="convert-button"><span class="spinner" aria-hidden="true"></span><span class="button-label">Convert to PDF</span></button>
        </form>
      </article>
    </section>

    <div id="error" class="error" role="alert"></div>
    <section id="result" class="result-card" aria-live="polite">
      <div class="result-heading">
        <div class="result-title"><h2>Your preview is ready</h2><p id="result-filename"></p></div>
        <a id="download" class="download-button" href="#"><span aria-hidden="true">↓</span> Download file</a>
      </div>
      <iframe id="preview" title="Converted document preview"></iframe>
    </section>
    <footer>Files are kept private and automatically removed after 24 hours.</footer>
  </main>
  <script>
    const forms = document.querySelectorAll(".convert-form");
    const errorBox = document.getElementById("error");
    const result = document.getElementById("result");
    const preview = document.getElementById("preview");
    const download = document.getElementById("download");
    const filenameLabel = document.getElementById("result-filename");

    function showError(message) {
      errorBox.textContent = message;
      errorBox.classList.add("visible");
    }
    function clearResult() {
      result.classList.remove("visible");
      preview.removeAttribute("src");
      download.removeAttribute("href");
    }
    function setFile(form, file) {
      if (!file) return;
      const expected = form.dataset.extension;
      if (!file.name.toLowerCase().endsWith(expected)) {
        showError(`Please choose a ${expected} file.`);
        return;
      }
      const input = form.querySelector('input[type="file"]');
      const transfer = new DataTransfer();
      transfer.items.add(file);
      input.files = transfer.files;
      form.querySelector(".drop-label").textContent = file.name;
      form.querySelector(".file-hint").textContent = `${(file.size / (1024 * 1024)).toFixed(2)} MB · ready to convert`;
      errorBox.classList.remove("visible");
    }

    forms.forEach((form) => {
      const input = form.querySelector('input[type="file"]');
      const zone = form.querySelector(".drop-zone");
      const browse = form.querySelector(".browse");
      browse.addEventListener("click", () => input.click());
      zone.addEventListener("click", (event) => {
        if (event.target !== browse) input.click();
      });
      zone.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          input.click();
        }
      });
      input.addEventListener("change", () => setFile(form, input.files[0]));
      ["dragenter", "dragover"].forEach((name) => zone.addEventListener(name, (event) => {
        event.preventDefault();
        zone.classList.add("dragging");
      }));
      ["dragleave", "drop"].forEach((name) => zone.addEventListener(name, (event) => {
        event.preventDefault();
        zone.classList.remove("dragging");
      }));
      zone.addEventListener("drop", (event) => setFile(form, event.dataTransfer.files[0]));
      form.addEventListener("submit", async (event) => {
        event.preventDefault();
        errorBox.classList.remove("visible");
        clearResult();
        const file = input.files[0];
        if (!file) {
          showError("Choose a file before converting.");
          return;
        }
        const button = form.querySelector(".convert-button");
        const buttonLabel = form.querySelector(".button-label");
        button.disabled = true;
        button.classList.add("is-loading");
        buttonLabel.textContent = "Converting…";
        try {
          const response = await fetch(`/api/convert/${form.dataset.direction}`, {
            method: "POST",
            body: new FormData(form),
            headers: { "Accept": "application/json" }
          });
          const payload = await response.json();
          if (!response.ok) throw new Error(payload.error || "Conversion failed. Please try again.");
          preview.src = payload.preview_url;
          download.href = payload.download_url;
          filenameLabel.textContent = payload.filename;
          result.classList.add("visible");
          result.scrollIntoView({ behavior: "smooth", block: "start" });
        } catch (error) {
          showError(error.message || "Something went wrong while converting your file.");
        } finally {
          button.disabled = false;
          button.classList.remove("is-loading");
          buttonLabel.textContent = form.dataset.direction === "pdf-to-ppt" ? "Convert to PowerPoint" : "Convert to PDF";
        }
      });
    });
  </script>
</body>
</html>
"""


def _safe_owner_id(value):
    if not isinstance(value, str) or not OWNER_ID_PATTERN.fullmatch(value):
        return None
    return value


def _cleanup_expired_files():
    if STORAGE_ROOT.is_symlink():
        raise RuntimeError("The converter storage directory must not be a symbolic link.")
    STORAGE_ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not STORAGE_ROOT.is_dir():
        raise RuntimeError("The converter storage path is not a directory.")
    if os.name != "nt":
        os.chmod(STORAGE_ROOT, 0o700)
    cutoff = time.time() - FILE_TTL_SECONDS
    for candidate in STORAGE_ROOT.iterdir():
        if candidate.is_symlink() or not candidate.is_dir():
            continue
        try:
            if candidate.stat().st_mtime < cutoff:
                shutil.rmtree(candidate)
        except FileNotFoundError:
            continue
        except OSError:
            app.logger.exception("Could not remove expired converter files.")


@app.before_request
def prepare_user_storage():
    _cleanup_expired_files()
    owner_id = _safe_owner_id(session.get("owner_id"))
    if owner_id is None:
        owner_id = uuid.uuid4().hex
        session["owner_id"] = owner_id
    session.permanent = True
    owner_directory = STORAGE_ROOT / owner_id
    owner_directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.utime(owner_directory, None)


def _get_owner_directory():
    owner_id = _safe_owner_id(session.get("owner_id"))
    if owner_id is None:
        raise ValueError("Your session has expired. Refresh the page and try again.")
    owner_directory = (STORAGE_ROOT / owner_id).resolve()
    if owner_directory.parent != STORAGE_ROOT.resolve():
        raise ValueError("The requested file is not available.")
    return owner_directory


def _get_conversion_directory(conversion_id):
    if not CONVERSION_ID_PATTERN.fullmatch(conversion_id):
        return None
    owner_directory = _get_owner_directory()
    conversion_directory = (owner_directory / conversion_id).resolve()
    if conversion_directory.parent != owner_directory or not conversion_directory.is_dir():
        return None
    return conversion_directory


def _validate_upload(upload, extension):
    if upload is None or upload.filename == "":
        raise ValueError("Please choose a file.")
    filename = secure_filename(upload.filename)
    if not filename:
        raise ValueError("The uploaded filename is invalid.")
    if Path(filename).suffix.lower() != extension:
        raise ValueError(f"Please upload a {extension} file.")
    header = upload.stream.read(8)
    upload.stream.seek(0)
    if extension == ".pdf" and not header.startswith(b"%PDF-"):
        raise ValueError("The uploaded file is not a valid PDF.")
    if extension == ".pptx" and not header.startswith(b"PK"):
        raise ValueError("The uploaded file is not a valid PPTX file.")
    return filename


def _json_error(message, status):
    return jsonify(error=message), status


def _convert_upload(direction):
    specifications = {
        "pdf-to-ppt": (".pdf", ".pptx", "pdf2ppt"),
        "ppt-to-pdf": (".pptx", ".pdf", "ppt2pdf"),
    }
    extension, output_extension, command = specifications[direction]
    try:
        upload = request.files.get("file")
        filename = _validate_upload(upload, extension)
        stem = Path(filename).stem or "converted"
        owner_directory = _get_owner_directory()
        conversion_id = uuid.uuid4().hex
        conversion_directory = owner_directory / conversion_id
        conversion_directory.mkdir(mode=0o700)
        input_path = conversion_directory / f"source{extension}"
        output_path = conversion_directory / f"converted{output_extension}"
        preview_path = conversion_directory / "preview.pdf"
        upload.save(input_path)

        if command == "pdf2ppt":
            convert._pdf_to_ppt(input_path, output_path)
            convert._ppt_to_pdf(output_path, preview_path)
        else:
            convert._ppt_to_pdf(input_path, output_path)
            shutil.copyfile(output_path, preview_path)

        if not output_path.is_file() or not preview_path.is_file():
            raise ValueError("The converter did not create the expected output files.")

        os.utime(owner_directory, None)
        return jsonify(
            preview_url=f"/api/files/{conversion_id}/preview",
            download_url=f"/api/files/{conversion_id}/download?name={stem}{output_extension}",
            filename=f"{stem}{output_extension}",
        )
    except ValueError as exc:
        return _json_error(str(exc), 400)
    except convert.ConversionError as exc:
        return _json_error(str(exc), 422)
    except OSError:
        app.logger.exception("File conversion failed.")
        return _json_error("A file operation failed while converting. Please try again.", 500)


@app.get("/")
def index():
    return render_template_string(PAGE)


@app.post("/api/convert/<direction>")
def convert_file(direction):
    if direction not in ("pdf-to-ppt", "ppt-to-pdf"):
        return _json_error("Unsupported conversion type.", 404)
    return _convert_upload(direction)


@app.get("/api/files/<conversion_id>/preview")
def preview_file(conversion_id):
    conversion_directory = _get_conversion_directory(conversion_id)
    if conversion_directory is None:
        return _json_error("This preview is unavailable or has expired.", 404)
    preview_path = conversion_directory / "preview.pdf"
    if not preview_path.is_file():
        return _json_error("This preview is unavailable or has expired.", 404)
    response = send_file(preview_path, mimetype="application/pdf", conditional=True)
    response.headers["Content-Disposition"] = "inline"
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.get("/api/files/<conversion_id>/download")
def download_file(conversion_id):
    conversion_directory = _get_conversion_directory(conversion_id)
    if conversion_directory is None:
        return _json_error("This file is unavailable or has expired.", 404)
    extension = ".pptx" if (conversion_directory / "converted.pptx").is_file() else ".pdf"
    output_path = conversion_directory / f"converted{extension}"
    if not output_path.is_file():
        return _json_error("This file is unavailable or has expired.", 404)
    download_name = secure_filename(request.args.get("name", "")) or f"converted{extension}"
    if Path(download_name).suffix.lower() != extension:
        download_name = f"converted{extension}"
    response = send_file(
        output_path,
        mimetype=(
            "application/vnd.openxmlformats-officedocument.presentationml.presentation"
            if extension == ".pptx"
            else "application/pdf"
        ),
        as_attachment=True,
        download_name=download_name,
        conditional=True,
    )
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.errorhandler(413)
def file_too_large(_error):
    return _json_error("The uploaded file is too large. Maximum size is 50 MB.", 413)


if __name__ == "__main__":
    app.run(debug=False)
