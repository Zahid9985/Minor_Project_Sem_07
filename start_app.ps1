# Start SynapseExam AI Backend + Frontend
Write-Host "Starting SynapseExam AI Backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
$backend = Start-Process -FilePath ".\.venv\Scripts\python.exe" -ArgumentList "-m", "uvicorn", "app.main:app", "--reload", "--port", "8000" -WorkingDirectory "backend" -PassThru

Write-Host "Starting SynapseExam AI Frontend on http://localhost:3000 ..." -ForegroundColor Magenta
Set-Location frontend
npm run dev
