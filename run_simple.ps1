# Simple PDF summarization script - CPU mode only
# No RAG, no vector stores, no images - just basic summarization

Write-Host "Simple PDF Summarization (CPU Mode)" -ForegroundColor Cyan
Write-Host "=" * 80

# Force CPU mode
$env:OLLAMA_GPU_LAYERS = "0"
Write-Host "  Using CPU mode (OLLAMA_GPU_LAYERS=0)" -ForegroundColor Yellow

# Check Ollama
Write-Host "`nChecking Ollama..." -ForegroundColor Cyan
try {
    $response = Invoke-WebRequest -Uri "http://localhost:11434/api/tags" -TimeoutSec 2 -UseBasicParsing
    Write-Host "✓ Ollama is running" -ForegroundColor Green
} catch {
    Write-Host "❌ Ollama is not running" -ForegroundColor Red
    Write-Host "   Start it with: ollama serve" -ForegroundColor Yellow
    exit 1
}

Write-Host "`nRunning simple summarization..." -ForegroundColor Cyan
Write-Host "=" * 80
Write-Host ""

python simple_summarize.py

