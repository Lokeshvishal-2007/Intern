# Backend module

Put the `backend` folder in your project, then run these from the folder that contains it.

    python -m pip install -r backend/requirements.txt
    python -m backend.app                              # website at http://127.0.0.1:5000
    python -m backend.converter pdf2ppt in.pdf out.pptx
    python -m backend.converter ppt2pdf in.pptx out.pdf

In code:

    from backend import pdf_to_ppt, ppt_to_pdf, ConversionError

LibreOffice must be installed separately (PPT to PDF, and website previews).
