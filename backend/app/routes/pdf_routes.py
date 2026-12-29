from fastapi import APIRouter, HTTPException
from app.services.job_manager import get_task
router = APIRouter(prefix='/api/pdf', tags=['pdf'])

@router.get('/analysis/{task_id}')
def analysis(task_id: str):
    task = get_task(task_id)
    if task is None:
        raise HTTPException(404, 'PDF task not found.')
    return {'task_id': task_id, 'page_count': task['page_count'], 'pages': task['pages_info']}
