import io
from pdf2image import convert_from_bytes


def convert(raw_pdf: bytes, dpi: int = 200) -> list[bytes]:
    """
    Accept raw PDF bytes.
    Return a list of JPEG byte strings, one per page.
    dpi controls output resolution (default 200, use 300 for print quality).
    """
    pages = convert_from_bytes(raw_pdf, dpi=dpi)

    output = []
    for page in pages:
        buf = io.BytesIO()
        page.save(buf, format="JPEG", quality=92)
        output.append(buf.getvalue())

    return output
