import io
import img2pdf
from PIL import Image


def convert(files: list[bytes]) -> bytes:
    """
    Accept a list of raw image byte strings (JPEG, PNG, WEBP).
    Return a PDF as bytes with one page per image.
    Uses img2pdf for JPEG inputs (zero re-encoding, no quality loss).
    Converts non-JPEG to JPEG via Pillow first.
    """
    pdf_inputs = []

    for raw in files:
        img = Image.open(io.BytesIO(raw))

        if img.format == "JPEG":
            # Pass JPEG bytes straight through — no re-encoding
            pdf_inputs.append(raw)
        else:
            # Convert PNG / WEBP / etc. to JPEG in memory
            buf = io.BytesIO()
            rgb = img.convert("RGB")
            rgb.save(buf, format="JPEG", quality=92)
            pdf_inputs.append(buf.getvalue())

    return img2pdf.convert(pdf_inputs)
