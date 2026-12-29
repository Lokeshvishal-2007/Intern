param([switch]$OpenBrowser)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$backend = Join-Path $root 'backend'

$python = Join-Path $backend '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) {
    throw "Backend virtual environment not found at $python. Create it and install backend\requirements.txt first."
}
$tesseractDir = Join-Path $env:LOCALAPPDATA 'Programs\Tesseract-OCR'
if (-not (Test-Path (Join-Path $tesseractDir 'tesseract.exe'))) {
    $tesseractDir = Join-Path $env:ProgramFiles 'Tesseract-OCR'
}
if (Test-Path (Join-Path $tesseractDir 'tesseract.exe')) {
    $env:PATH = "$tesseractDir;$env:PATH"
    $env:TESSERACT_CMD = Join-Path $tesseractDir 'tesseract.exe'
}
$missing = @(& $python -c "import importlib.util as u; print(' '.join(name for name in ['fastapi','uvicorn','fitz','pytesseract','cv2','PIL','multipart'] if not u.find_spec(name)))")
if ($LASTEXITCODE -ne 0 -or $missing.Trim()) {
    throw "Missing backend modules: $missing. Install backend requirements before starting services."
}
if (-not (Get-Command tesseract -ErrorAction SilentlyContinue)) {
    throw 'Tesseract is not on PATH. Install Tesseract OCR and reopen PowerShell before starting.'
}
$backendProcess = Start-Process -FilePath $python -ArgumentList @('-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8000') -WorkingDirectory $backend -PassThru -WindowStyle Normal

try {
    $backendReady = $false
    for ($attempt = 0; $attempt -lt 40; $attempt++) {
        if (-not $backendReady) {
            try { $health = Invoke-RestMethod 'http://localhost:8000/api/health' -TimeoutSec 2; $backendReady = $health.status -eq 'ok' } catch { }
        }
        if ($backendReady) { break }
        Start-Sleep -Milliseconds 500
    }
    if (-not $backendReady) {
        throw 'Backend startup check failed. Review the backend window for errors.'
    }
    Write-Host 'Backend: http://localhost:8000 (health OK)'
    Write-Host 'API docs: http://localhost:8000/docs'
    if ($OpenBrowser) { Start-Process 'http://localhost:8000/docs' }
} catch {
    Stop-Process -Id $backendProcess.Id -Force -ErrorAction SilentlyContinue
    throw
}
