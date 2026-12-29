#!/usr/bin/env python3
"""Convert PDFs to editable PowerPoint slides and PowerPoint files to PDF."""

from __future__ import annotations

import argparse
from io import BytesIO
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Sequence


class ConversionError(Exception):
    """An error that can be presented directly to the command-line user."""


def _validate_paths(input_path: Path, output_path: Path) -> None:
    if not input_path.is_file():
        raise ConversionError(f"Input file does not exist: {input_path}")
    if os.path.normcase(str(input_path.resolve())) == os.path.normcase(
        str(output_path.resolve())
    ):
        raise ConversionError("Input and output paths must be different.")
    if not output_path.parent.is_dir():
        raise ConversionError(
            f"Output directory does not exist: {output_path.parent}"
        )


def _find_soffice() -> str:
    executable_names = ("soffice.exe", "soffice") if os.name == "nt" else ("soffice",)
    for name in executable_names:
        executable = shutil.which(name)
        if executable:
            return executable

    candidates: list[Path] = []
    if sys.platform == "win32":
        for variable in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            base = os.environ.get(variable)
            if base:
                candidates.append(Path(base) / "LibreOffice" / "program" / "soffice.exe")
                candidates.append(
                    Path(base) / "LibreOffice" / "program" / "soffice.com"
                )
    elif sys.platform == "darwin":
        candidates.extend(
            (
                Path("/Applications/LibreOffice.app/Contents/MacOS/soffice"),
                Path("/opt/homebrew/bin/soffice"),
                Path("/usr/local/bin/soffice"),
            )
        )
    else:
        candidates.extend((Path("/usr/bin/soffice"), Path("/usr/local/bin/soffice")))

    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    raise ConversionError(
        "LibreOffice was not found. Install it and add 'soffice' to PATH."
    )


def _pdf_to_ppt(input_path: Path, output_path: Path) -> None:
    try:
        import pymupdf
        from pptx import Presentation
        from pptx.dml.color import RGBColor
        from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE
        from pptx.util import Inches, Pt
    except ImportError as exc:
        raise ConversionError(
            "PDF-to-PowerPoint requires PyMuPDF and python-pptx. "
            "Install them with: python -m pip install PyMuPDF python-pptx"
        ) from exc

    _validate_paths(input_path, output_path)

    try:
        document = pymupdf.open(str(input_path))
    except (OSError, RuntimeError) as exc:
        raise ConversionError(f"Could not open PDF '{input_path}': {exc}") from exc

    with document:
        if len(document) == 0:
            raise ConversionError(f"The PDF has no pages: {input_path}")

        first_page = document[0]
        presentation = Presentation()
        presentation.slide_width = Inches(first_page.rect.width / 72)
        presentation.slide_height = Inches(first_page.rect.height / 72)
        blank_layout = presentation.slide_layouts[6]

        for page_number, page in enumerate(document, start=1):
            slide = presentation.slides.add_slide(blank_layout)
            try:
                page_data = page.get_text("dict")
            except (RuntimeError, ValueError) as exc:
                raise ConversionError(
                    f"Could not extract content from PDF page {page_number}: {exc}"
                ) from exc

            for block in page_data["blocks"]:
                bbox = block.get("bbox")
                if not bbox:
                    continue
                x0, y0, x1, y1 = bbox

                if block.get("type") == 1:
                    image_data = block.get("image")
                    if not image_data:
                        continue
                    try:
                        slide.shapes.add_picture(
                            BytesIO(image_data),
                            Inches(x0 / 72),
                            Inches(y0 / 72),
                            width=Inches((x1 - x0) / 72),
                            height=Inches((y1 - y0) / 72),
                        )
                    except (OSError, ValueError) as exc:
                        raise ConversionError(
                            f"Could not place an image on PDF page {page_number}: {exc}"
                        ) from exc
                    continue

                if block.get("type") != 0:
                    continue

                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        text = span.get("text", "")
                        span_bbox = span.get("bbox")
                        if not text or not span_bbox:
                            continue

                        sx0, sy0, sx1, sy1 = span_bbox
                        font_size = float(span.get("size", 12))
                        width = max(sx1 - sx0, 0.1)
                        height = max(sy1 - sy0, font_size * 1.2)
                        textbox = slide.shapes.add_textbox(
                            Inches(sx0 / 72),
                            Inches(sy0 / 72),
                            Inches(width / 72),
                            Inches(height / 72),
                        )
                        text_frame = textbox.text_frame
                        text_frame.clear()
                        text_frame.auto_size = MSO_AUTO_SIZE.NONE
                        text_frame.word_wrap = False
                        text_frame.margin_left = 0
                        text_frame.margin_right = 0
                        text_frame.margin_top = 0
                        text_frame.margin_bottom = 0
                        text_frame.vertical_anchor = MSO_ANCHOR.TOP

                        paragraph = text_frame.paragraphs[0]
                        paragraph.space_before = Pt(0)
                        paragraph.space_after = Pt(0)
                        paragraph.line_spacing = 1.0
                        run = paragraph.add_run()
                        run.text = text
                        font = run.font
                        font.name = span.get("font") or None
                        font.size = Pt(font_size)
                        flags = int(span.get("flags", 0))
                        font.italic = bool(flags & 2)
                        font.bold = bool(flags & 16)
                        color = int(span.get("color", 0))
                        font.color.rgb = RGBColor(
                            (color >> 16) & 0xFF,
                            (color >> 8) & 0xFF,
                            color & 0xFF,
                        )

        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                suffix=".pptx", dir=output_path.parent, delete=False
            ) as temporary_file:
                temporary_path = Path(temporary_file.name)
            presentation.save(str(temporary_path))
            os.replace(temporary_path, output_path)
        except (OSError, ValueError) as exc:
            raise ConversionError(
                f"Could not write PowerPoint file '{output_path}': {exc}"
            ) from exc
        finally:
            if temporary_path and temporary_path.exists():
                temporary_path.unlink()


def _ppt_to_pdf(input_path: Path, output_path: Path) -> None:
    _validate_paths(input_path, output_path)
    soffice = _find_soffice()

    try:
        with tempfile.TemporaryDirectory(dir=output_path.parent) as temp_directory:
            result = subprocess.run(
                [
                    soffice,
                    "--headless",
                    "--convert-to",
                    "pdf",
                    "--outdir",
                    temp_directory,
                    str(input_path.resolve()),
                ],
                check=False,
                capture_output=True,
                text=True,
                timeout=300,
            )
            generated_pdf = Path(temp_directory) / f"{input_path.stem}.pdf"
            if result.returncode != 0:
                details = (result.stderr or result.stdout).strip()
                raise ConversionError(
                    "LibreOffice could not convert the PowerPoint file"
                    + (f": {details}" if details else ".")
                )
            if not generated_pdf.is_file():
                details = (result.stderr or result.stdout).strip()
                raise ConversionError(
                    "LibreOffice did not create the expected PDF"
                    + (f": {details}" if details else ".")
                )
            os.replace(generated_pdf, output_path)
    except subprocess.TimeoutExpired as exc:
        raise ConversionError(
            "LibreOffice conversion timed out after 300 seconds."
        ) from exc
    except OSError as exc:
        raise ConversionError(f"Could not run LibreOffice or write the PDF: {exc}") from exc


def pdf_to_ppt(input_file: str | Path, output_file: str | Path) -> None:
    """Convert a PDF to an editable .pptx file."""
    _pdf_to_ppt(Path(input_file), Path(output_file))


def ppt_to_pdf(input_file: str | Path, output_file: str | Path) -> None:
    """Convert a PowerPoint file to PDF (needs LibreOffice)."""
    _ppt_to_pdf(Path(input_file), Path(output_file))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Convert between PDF and PowerPoint presentations."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    pdf2ppt_parser = subparsers.add_parser(
        "pdf2ppt", help="convert a PDF to an editable PowerPoint file"
    )
    pdf2ppt_parser.add_argument("input", type=Path, help="input PDF file")
    pdf2ppt_parser.add_argument("output", type=Path, help="output PPTX file")

    ppt2pdf_parser = subparsers.add_parser(
        "ppt2pdf", help="convert a PowerPoint file to PDF using LibreOffice"
    )
    ppt2pdf_parser.add_argument("input", type=Path, help="input PPTX file")
    ppt2pdf_parser.add_argument("output", type=Path, help="output PDF file")

    args = parser.parse_args(argv)
    try:
        if args.command == "pdf2ppt":
            _pdf_to_ppt(args.input, args.output)
        else:
            _ppt_to_pdf(args.input, args.output)
    except ConversionError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(f"Created: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
