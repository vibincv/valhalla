# Valhalla Startup Script for Windows PowerShell
# Run this from Windows PowerShell (not WSL)
# Usage: .\start-valhalla.ps1

Write-Host "=====================================" -ForegroundColor Cyan
Write-Host "Valhalla Routing Engine Startup" -ForegroundColor Cyan
Write-Host "=====================================" -ForegroundColor Cyan
Write-Host ""

# Check if Docker is running
Write-Host "[1/5] Checking Docker status..." -ForegroundColor Yellow
try {
    $dockerInfo = docker info 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-Host "X Docker is not running" -ForegroundColor Red
        Write-Host "Please start Docker Desktop and try again" -ForegroundColor Red
        exit 1
    }
    Write-Host "V Docker is running" -ForegroundColor Green
}
catch {
    Write-Host "X Docker is not installed or not in PATH" -ForegroundColor Red
    exit 1
}

# Check if container already exists
Write-Host ""
Write-Host "[2/5] Checking for existing container..." -ForegroundColor Yellow
$existingContainer = docker ps -a --filter "name=valhalla-singapore" --format "{{.Names}}"
if ($existingContainer -eq "valhalla-singapore") {
    Write-Host "Found existing container. Removing it..." -ForegroundColor Yellow
    docker rm -f valhalla-singapore | Out-Null
    Write-Host "V Old container removed" -ForegroundColor Green
}
else {
    Write-Host "V No existing container found" -ForegroundColor Green
}

# Pull latest image
Write-Host ""
Write-Host "[3/5] Checking Valhalla Docker image..." -ForegroundColor Yellow
$image = docker images ghcr.io/gis-ops/docker-valhalla/valhalla:latest --format "{{.Repository}}"
if ($image) {
    Write-Host "V Valhalla image already available" -ForegroundColor Green
}
else {
    Write-Host "Pulling Valhalla image (this may take 5-10 minutes)..." -ForegroundColor Yellow
    docker pull ghcr.io/gis-ops/docker-valhalla/valhalla:latest
    Write-Host "V Image pulled successfully" -ForegroundColor Green
}

# Create directories if they don't exist
Write-Host ""
Write-Host "[4/5] Preparing directories..." -ForegroundColor Yellow
$dataDir = Join-Path $PSScriptRoot "data"
$configDir = Join-Path $PSScriptRoot "config"

if (-not (Test-Path $dataDir)) {
    New-Item -ItemType Directory -Path $dataDir | Out-Null
}
if (-not (Test-Path $configDir)) {
    New-Item -ItemType Directory -Path $configDir | Out-Null
}
Write-Host "V Directories ready" -ForegroundColor Green

# Start container using docker-compose
Write-Host ""
Write-Host "[5/5] Starting Valhalla container..." -ForegroundColor Yellow
Write-Host ""

# Use docker-compose
$composeFile = Join-Path $PSScriptRoot "docker-compose.yml"
if (Test-Path $composeFile) {
    Write-Host "Using docker-compose..." -ForegroundColor Cyan
    docker compose up -d

    if ($LASTEXITCODE -eq 0) {
        Write-Host "V Container started successfully!" -ForegroundColor Green
        Write-Host ""
        Write-Host "=====================================" -ForegroundColor Cyan
        Write-Host "Next Steps" -ForegroundColor Cyan
        Write-Host "=====================================" -ForegroundColor Cyan
        Write-Host ""
        Write-Host "The container is now starting Valhalla service." -ForegroundColor White
        Write-Host "If tiles need to be built, this will take 30-60 minutes." -ForegroundColor White
        Write-Host ""
        Write-Host "Monitor progress with:" -ForegroundColor Yellow
        Write-Host "  docker logs -f valhalla-singapore" -ForegroundColor Cyan
        Write-Host "  OR" -ForegroundColor Yellow
        Write-Host "  .\monitor-logs.ps1" -ForegroundColor Cyan
        Write-Host ""
        Write-Host "Test when ready:" -ForegroundColor Yellow
        Write-Host "  .\test-service.ps1" -ForegroundColor Cyan
        Write-Host "  OR" -ForegroundColor Yellow
        Write-Host "  Invoke-RestMethod http://localhost:8802/status" -ForegroundColor Cyan
        Write-Host ""
    }
    else {
        Write-Host "X Failed to start container" -ForegroundColor Red
        Write-Host "Error: Check Docker logs for details" -ForegroundColor Red
        exit 1
    }
}
else {
    Write-Host "X docker-compose.yml not found" -ForegroundColor Red
    exit 1
}
