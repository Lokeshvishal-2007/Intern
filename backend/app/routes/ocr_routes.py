from uuid import uuid4
from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse
from app.models.schemas import ProcessRequest
from app.services.job_manager import create_task, get_task, start_task
from app.utils.validators import validate_pdf_upload
router = APIRouter(prefix='/api/ocr', tags=['ocr'])

def public_status(task: dict) -> dict:
    return {'task_id': task['task_id'], 'status': task['status'], 'progress': task['progress'],
            'pages_total': task['page_count'], 'pages_completed': task['pages_completed'],
            'error': task['error'], 'pages': task['results']}

def task_or_404(task_id: str) -> dict:
    task = get_task(task_id)
    if task is None: raise HTTPException(404, 'OCR task not found.')
    return task

def require_complete(task: dict) -> None:
    if task['status'] != 'complete': raise HTTPException(409, 'OCR results are not ready.')

@router.post('/upload')
async def upload_pdf(file: UploadFile = File(...)):
    data, page_count = await validate_pdf_upload(file)
    name = (file.filename or 'document.pdf').replace('\\', '/').split('/')[-1]
    task = create_task(uuid4().hex, name, data, page_count)
    return {'task_id': task['task_id'], 'filename': name, 'size_bytes': len(data),
            'page_count': page_count, 'pages': task['pages_info']}

@router.post('/process')
def process_pdf(request: ProcessRequest):
    try: task = start_task(request.task_id, request.language)
    except KeyError as exc: raise HTTPException(404, 'OCR task not found.') from exc
    return public_status(task)

@router.get('/status/{task_id}')
def status(task_id: str): return public_status(task_or_404(task_id))

@router.get('/download/{task_id}')
def download(task_id: str):
    task = task_or_404(task_id); require_complete(task)
    return FileResponse(task['output'], media_type='application/pdf', filename='searchable.pdf')

@router.get('/results/{task_id}')
@router.get('/text/{task_id}')
def text_result(task_id: str):
    task = task_or_404(task_id); require_complete(task)
    return {'task_id': task_id, 'pages': task['results'],
            'text': '\n\n'.join(p['text'] for p in task['results'])}

@router.get('/download-text/{task_id}', response_class=PlainTextResponse)
def download_text(task_id: str):
    task = task_or_404(task_id); require_complete(task)
    text = '\n\n'.join(p['text'] for p in task['results'])
    return PlainTextResponse(text, headers={'Content-Disposition': 'attachment; filename="ocr-results.txt"'})

@router.get('/text/{task_id}/plain', response_class=PlainTextResponse)
def plain_text(task_id: str):
    task = task_or_404(task_id); require_complete(task)
    return '\n\n'.join(p['text'] for p in task['results'])

@router.get('/text/{task_id}/download')
def download_json(task_id: str):
    task = task_or_404(task_id); require_complete(task)
    return FileResponse(task['folder'] / 'results.json', media_type='application/json', filename='ocr-results.json')
