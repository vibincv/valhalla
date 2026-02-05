# Monitor Valhalla Logs
# Shows live logs from the Valhalla container

Write-Host "Monitoring Valhalla logs (Press Ctrl+C to stop)..." -ForegroundColor Yellow
Write-Host ""

docker logs -f valhalla-singapore
