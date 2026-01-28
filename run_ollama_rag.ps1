# Refresh PATH to include Ollama
$env:PATH = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")

Write-Host "Checking Ollama installation..." -ForegroundColor Cyan
$ollamaCheck = ollama list 2>&1
if ($LASTEXITCODE -eq 0) {
    Write-Host "✓ Ollama is ready!" -ForegroundColor Green
    ollama list
} else {
    Write-Host "⚠️  Warning: Ollama may not be in PATH. Trying to refresh..." -ForegroundColor Yellow
}

# Check AMD GPU
Write-Host "`nChecking AMD GPU..." -ForegroundColor Cyan
$gpuInfo = Get-WmiObject Win32_VideoController | Where-Object {$_.Name -like "*AMD*" -or $_.Name -like "*Radeon*"}
if ($gpuInfo) {
    Write-Host "✓ Found AMD GPU: $($gpuInfo.Name)" -ForegroundColor Green
    Write-Host "  Driver Version: $($gpuInfo.DriverVersion)" -ForegroundColor Gray
} else {
    Write-Host "⚠️  No AMD GPU detected" -ForegroundColor Yellow
}

# AMD GPU Configuration
# Note: AMD GPU support on Windows may be limited - Ollama may use CPU fallback
Write-Host "`nConfiguring GPU settings..." -ForegroundColor Cyan
$env:OLLAMA_NUM_GPU = "1"

# For AMD GPUs, you might need to set GPU layers explicitly
# Adjust based on your GPU VRAM:
# RX 7900/7800 (24GB): 35-40 layers
# RX 6900/6800 (16GB): 25-30 layers  
# RX 6700/6600 (12GB): 20-25 layers
# RX 6600/6500 (8GB): 15-20 layers
# Smaller GPUs (4-6GB): 10-15 layers
# If you get GPU memory errors, reduce this number or set to 0 for CPU

# Force CPU mode to avoid GPU memory errors on AMD GPUs
# CPU mode is slower but more reliable, especially on Windows with AMD GPUs
$env:OLLAMA_GPU_LAYERS = "0"  # Force CPU mode - change to a number (5-15) if you want to try GPU

Write-Host "  GPU Layers: $($env:OLLAMA_GPU_LAYERS) (0 = CPU mode)" -ForegroundColor Yellow
Write-Host "  Note: If you still get GPU memory errors, you may need to restart Ollama:" -ForegroundColor Cyan
Write-Host "    1. Stop Ollama: Stop-Process -Name ollama -Force" -ForegroundColor Gray
Write-Host "    2. Start Ollama with CPU mode: `$env:OLLAMA_GPU_LAYERS='0'; ollama serve" -ForegroundColor Gray

# Check active processes to verify GPU usage
Write-Host "`nCurrent Ollama processes:" -ForegroundColor Cyan
ollama ps 2>&1

Write-Host "`nRunning multimodal RAG script..." -ForegroundColor Cyan
Write-Host "=" * 80

python langchain_multimodal_ollama.py