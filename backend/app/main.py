import asyncio
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routes.ocr_routes import router as ocr_router
from app.routes.pdf_routes import router as pdf_router
from app.services.job_manager import cleanup_expired

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s %(message)s')

@asynccontextmanager
async def lifespan(_: FastAPI):
    cleanup_expired()
    async def janitor():
        while True:
            await asyncio.sleep(3600)
            cleanup_expired()
    job = asyncio.create_task(janitor())
    try:
        yield
    finally:
        job.cancel()

app = FastAPI(title='Searchable PDF OCR', version='0.1.0',
              description='Convert scanned PDFs into searchable PDFs.', lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=['http://localhost:5173', 'http://127.0.0.1:5173'],
                   allow_credentials=False, allow_methods=['*'], allow_headers=['*'])
app.include_router(ocr_router)
app.include_router(pdf_router)

@app.get('/api/health')
def health():
    return {'status': 'ok'}
