from typing import Literal
from pydantic import BaseModel, Field

class UploadResponse(BaseModel):
    task_id: str
    filename: str
    size_bytes: int
    page_count: int
    pages: list[dict]

class ProcessRequest(BaseModel):
    task_id: str
    language: str = Field(default='eng', pattern=r'^[a-z]{3}(\+[a-z]{3})*$')

class PageResult(BaseModel):
    page_number: int
    status: Literal['pending', 'skipped', 'complete', 'failed']
    text: str = ''
    confidence: float | None = None
    elapsed_seconds: float | None = None
    reason: str | None = None

class TaskStatus(BaseModel):
    task_id: str
    status: Literal['uploaded', 'queued', 'processing', 'complete', 'failed']
    progress: float
    pages_total: int
    pages_completed: int
    error: str | None = None
    pages: list[PageResult] = Field(default_factory=list)
