# Restart Ollama in CPU mode to avoid GPU memory errors
Write-Host "Restarting Ollama in CPU mode..." -ForegroundColor Cyan

# Stop any running Ollama processes
Write-Host "Stopping Ollama..." -ForegroundColor Yellow
Stop-Process -Name ollama -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 3

# Set environment variable BEFORE starting Ollama
$env:OLLAMA_GPU_LAYERS = "0"
$env:OLLAMA_NUM_GPU = "0"

Write-Host "Starting Ollama with CPU mode..." -ForegroundColor Yellow
Write-Host "  OLLAMA_GPU_LAYERS = $($env:OLLAMA_GPU_LAYERS)" -ForegroundColor Gray

# Start Ollama in background with CPU mode
$ollamaProcess = Start-Process -FilePath "ollama" -ArgumentList "serve" -WindowStyle Hidden -PassThru

Start-Sleep -Seconds 5

# Verify Ollama started
try {
    $response = Invoke-WebRequest -Uri "http://localhost:11434/api/tags" -TimeoutSec 2 -UseBasicParsing
    if ($response.StatusCode -eq 200) {
        Write-Host "✓ Ollama restarted successfully in CPU mode" -ForegroundColor Green
        Write-Host "  You can now run your script" -ForegroundColor Gray
    }
} catch {
    Write-Host "⚠️  Ollama may still be starting. Wait a few more seconds." -ForegroundColor Yellow
    Write-Host "  Check with: ollama ps" -ForegroundColor Gray
}

