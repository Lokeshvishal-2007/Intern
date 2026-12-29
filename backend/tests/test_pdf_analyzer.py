from app.services.pdf_analyzer import analyze_document
import fitz

def test_analyzer_marks_selectable_text_for_skip(tmp_path):
    path=tmp_path/'text.pdf';doc=fitz.open();page=doc.new_page();page.insert_textbox(fitz.Rect(40,40,500,300),'This document contains enough selectable text to bypass unnecessary OCR processing.',fontsize=12);doc.save(path);doc.close()
    page=analyze_document(str(path))[0]
    assert page['kind']=='text' and page['needs_ocr'] is False
