# Stop Valhalla Service
# Stops and optionally removes the Valhalla container

param(
    [switch]$Remove = $false
)

Write-Host "=====================================" -ForegroundColor Cyan
Write-Host "Stop Valhalla Service" -ForegroundColor Cyan
Write-Host "=====================================" -ForegroundColor Cyan
Write-Host ""

# Check if container exists
$container = docker ps -a --filter "name=valhalla-singapore" --format "{{.Names}}"

if (-not $container) {
    Write-Host "X No Valhalla container found" -ForegroundColor Red
    exit 1
}

# Stop container
Write-Host "Stopping container..." -ForegroundColor Yellow
docker stop valhalla-singapore | Out-Null

if ($LASTEXITCODE -eq 0) {
    Write-Host "V Container stopped" -ForegroundColor Green
} else {
    Write-Host "X Failed to stop container" -ForegroundColor Red
    exit 1
}

# Remove container if requested
if ($Remove) {
    Write-Host ""
    Write-Host "Removing container..." -ForegroundColor Yellow
    docker rm valhalla-singapore | Out-Null

    if ($LASTEXITCODE -eq 0) {
        Write-Host "V Container removed" -ForegroundColor Green
    } else {
        Write-Host "X Failed to remove container" -ForegroundColor Red
        exit 1
    }
}

Write-Host ""
Write-Host "=====================================" -ForegroundColor Cyan
Write-Host "Done!" -ForegroundColor Green
Write-Host "=====================================" -ForegroundColor Cyan
Write-Host ""

if (-not $Remove) {
    Write-Host "Container stopped but not removed." -ForegroundColor Yellow
    Write-Host ""
    Write-Host "To restart: docker start valhalla-singapore" -ForegroundColor Cyan
    Write-Host "To remove: .\stop-valhalla.ps1 -Remove" -ForegroundColor Cyan
} else {
    Write-Host "Container stopped and removed." -ForegroundColor Yellow
    Write-Host ""
    Write-Host "To start again: .\start-valhalla.ps1" -ForegroundColor Cyan
}

Write-Host ""
