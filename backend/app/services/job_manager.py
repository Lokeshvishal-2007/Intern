import json
import logging
import shutil
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock
import fitz
from app.services.ocr_engine import recognize_page
from app.services.pdf_analyzer import analyze_document
from app.services.searchable_pdf import add_invisible_words

logger = logging.getLogger(__name__)
STORAGE = Path(__file__).resolve().parents[2] / 'runtime'
STORAGE.mkdir(parents=True, exist_ok=True)
_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix='ocr')
_lock = Lock()
_tasks: dict[str, dict] = {}

def create_task(task_id: str, filename: str, data: bytes, page_count: int) -> dict:
    folder = STORAGE / task_id
    folder.mkdir(mode=0o700)
    source = folder / 'source.pdf'
    source.write_bytes(data)
    pages = analyze_document(str(source))
    task = {'task_id': task_id, 'filename': filename, 'folder': folder, 'source': source,
        'page_count': page_count, 'pages_info': pages, 'status': 'uploaded', 'progress': 0,
        'pages_completed': 0, 'results': [], 'error': None, 'created': time.time()}
    with _lock: _tasks[task_id] = task
    return task

def get_task(task_id: str) -> dict | None:
    with _lock: return _tasks.get(task_id)

def start_task(task_id: str, language: str) -> dict:
    task = get_task(task_id)
    if task is None: raise KeyError(task_id)
    if task['status'] in {'queued', 'processing', 'complete'}: return task
    task['status'] = 'queued'
    _executor.submit(_process, task, language)
    return task

def _process(task: dict, language: str) -> None:
    task['status'] = 'processing'
    results = []
    started = time.perf_counter()
    page_number = 0
    try:
        output = task['folder'] / 'searchable.pdf'
        with fitz.open(task['source']) as doc:
            for i, page in enumerate(doc):
                page_number = i + 1
                page_start = time.perf_counter()
                info = task['pages_info'][i]
                if not info['needs_ocr']:
                    item = {'page_number': i + 1, 'status': 'skipped', 'text': page.get_text('text'),
                            'confidence': None, 'reason': 'Existing selectable text retained.'}
                else:
                    recognition = recognize_page(page, language)
                    add_invisible_words(page, recognition['words'])
                    pieces = []
                    previous_line = None
                    for word in recognition['words']:
                        line = word.get('line')
                        separator = '\n' if previous_line is not None and line != previous_line else ' '
                        pieces.append((separator if pieces else '') + word['text'])
                        previous_line = line
                    item = {'page_number': i + 1, 'status': 'complete',
                            'text': ''.join(pieces), 'words': recognition['words'],
                            'confidence': recognition['confidence']}
                item['elapsed_seconds'] = round(time.perf_counter() - page_start, 3)
                results.append(item)
                task['results'] = results.copy()
                task['pages_completed'] = i + 1
                task['progress'] = round((i + 1) / len(doc) * 100, 1)
            doc.save(output, garbage=4, deflate=True)
        task['output'] = output
        task['status'] = 'complete'
        task['elapsed_seconds'] = round(time.perf_counter() - started, 3)
        (task['folder'] / 'results.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
    except Exception as exc:
        location = f'page {page_number}' if page_number else 'document initialization'
        logger.exception('OCR task %s failed during %s', task['task_id'], location)
        task['status'] = 'failed'
        task['error'] = f'OCR failed during {location}. Check server logs for details.'

def cleanup_expired(max_age_seconds: int = 86400) -> None:
    now = time.time()
    with _lock:
        expired = [key for key, value in _tasks.items() if now - value['created'] > max_age_seconds]
        for key in expired:
            shutil.rmtree(_tasks.pop(key)['folder'], ignore_errors=True)
        active = {value['folder'].resolve() for value in _tasks.values()}
    for folder in STORAGE.iterdir():
        if folder.is_dir() and folder.resolve() not in active:
            try:
                if now - folder.stat().st_mtime > max_age_seconds:
                    shutil.rmtree(folder, ignore_errors=True)
            except OSError:
                logger.warning('Could not inspect old OCR folder %s', folder.name)

