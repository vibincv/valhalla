# Test Valhalla Service
# Checks if the service is ready and tests a basic route

Write-Host "=====================================" -ForegroundColor Cyan
Write-Host "Valhalla Service Test" -ForegroundColor Cyan
Write-Host "=====================================" -ForegroundColor Cyan
Write-Host ""

# Test 1: Check if container is running
Write-Host "[Test 1] Checking container status..." -ForegroundColor Yellow
$containerStatus = docker ps --filter "name=valhalla-singapore" --format "{{.Status}}"
if ($containerStatus) {
    Write-Host "V Container is running: $containerStatus" -ForegroundColor Green
} else {
    Write-Host "X Container is not running" -ForegroundColor Red
    Write-Host "Run: .\start-valhalla.ps1 to start the container" -ForegroundColor Yellow
    exit 1
}

Write-Host ""

# Test 2: Check service status endpoint
Write-Host "[Test 2] Checking service status..." -ForegroundColor Yellow
try {
    $statusResponse = Invoke-RestMethod -Uri "http://localhost:8802/status" -Method Get -ErrorAction Stop
    Write-Host "V Service is responding" -ForegroundColor Green
    Write-Host "  Version: $($statusResponse.version)" -ForegroundColor Gray
    Write-Host "  Available actions: $($statusResponse.available_actions.Count)" -ForegroundColor Gray
} catch {
    Write-Host "X Service is not responding on port 8802" -ForegroundColor Red
    Write-Host "  This is normal if tiles are still building" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "Check logs with: docker logs valhalla-singapore" -ForegroundColor Yellow
    Write-Host "Wait for: [INFO] Starting Valhalla service" -ForegroundColor Yellow
    exit 1
}

Write-Host ""

# Test 3: Test a basic route
Write-Host "[Test 3] Testing route calculation (Raffles Place to Orchard)..." -ForegroundColor Yellow
try {
    $routeRequest = @{
        locations = @(
            @{ lat = 1.2897; lon = 103.8501 }
            @{ lat = 1.3048; lon = 103.8318 }
        )
        costing = "auto"
        units = "kilometers"
    } | ConvertTo-Json -Depth 10

    $routeResponse = Invoke-RestMethod -Uri "http://localhost:8802/route" -Method Post -Body $routeRequest -ContentType "application/json" -ErrorAction Stop

    $distance = [math]::Round($routeResponse.trip.summary.length, 2)
    $timeMinutes = [math]::Round($routeResponse.trip.summary.time / 60, 1)

    Write-Host "V Route calculated successfully" -ForegroundColor Green
    Write-Host "  Distance: $distance km" -ForegroundColor Gray
    Write-Host "  Time: $timeMinutes minutes" -ForegroundColor Gray
    Write-Host "  Maneuvers: $($routeResponse.trip.legs[0].maneuvers.Count)" -ForegroundColor Gray
} catch {
    Write-Host "X Route calculation failed" -ForegroundColor Red
    Write-Host "  Error: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "=====================================" -ForegroundColor Cyan
Write-Host "All Tests Passed!" -ForegroundColor Green
Write-Host "=====================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Valhalla is ready to use on port 8802" -ForegroundColor Green
Write-Host ""
Write-Host "Example API calls:" -ForegroundColor Yellow
Write-Host "  Invoke-RestMethod -Uri 'http://localhost:8802/status'" -ForegroundColor Cyan
Write-Host ""
Write-Host "View testing guide:" -ForegroundColor Yellow
Write-Host "  Get-Content .\test-examples.md" -ForegroundColor Cyan
Write-Host ""
