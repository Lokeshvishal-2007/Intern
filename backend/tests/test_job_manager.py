import fitz

from app.services import job_manager


def test_processing_failure_reports_page_number(tmp_path, monkeypatch):
    monkeypatch.setattr(job_manager, 'STORAGE', tmp_path)

    doc = fitz.open()
    doc.new_page()
    data = doc.tobytes()
    doc.close()

    task = job_manager.create_task('failed-ocr-task', 'scan.pdf', data, 1)

    def fail_recognition(page, language):
        raise RuntimeError('simulated OCR failure')

    monkeypatch.setattr(job_manager, 'recognize_page', fail_recognition)
    job_manager._process(task, 'eng')

    assert task['status'] == 'failed'
    assert task['error'] == 'OCR failed during page 1. Check server logs for details.'
