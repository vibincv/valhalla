# Master Test Runner - Windows PowerShell
# Runs all Valhalla test suites

Write-Host ""
Write-Host "============================================================================" -ForegroundColor Cyan
Write-Host "          VALHALLA TRAFFIC SYSTEM - TEST RUNNER (PowerShell)               " -ForegroundColor Cyan
Write-Host "============================================================================" -ForegroundColor Cyan
Write-Host ""

# Check if services are running
Write-Host "Checking services..." -ForegroundColor Blue

$services = docker-compose ps 2>&1
if ($services -notmatch "Up") {
    Write-Host "Error: Services are not running!" -ForegroundColor Red
    Write-Host "Start services first: docker-compose --profile traffic up -d" -ForegroundColor Yellow
    exit 1
}

Write-Host "Services are running" -ForegroundColor Green
Write-Host ""

# Parse arguments
$testType = $args[0]

switch ($testType) {
    "--quick" {
        Write-Host "Running quick test only..." -ForegroundColor Blue
        Write-Host ""
        python quick_test.py
    }
    "--full" {
        Write-Host "Running comprehensive test suite only..." -ForegroundColor Blue
        Write-Host ""
        python test_all_services.py
    }
    default {
        Write-Host "Running all test suites..." -ForegroundColor Blue
        Write-Host ""
        python run_all_tests.py
    }
}

$exitCode = $LASTEXITCODE

if ($exitCode -eq 0) {
    Write-Host ""
    Write-Host "All tests passed!" -ForegroundColor Green
} else {
    Write-Host ""
    Write-Host "Some tests failed (exit code: $exitCode)" -ForegroundColor Red
}

exit $exitCode