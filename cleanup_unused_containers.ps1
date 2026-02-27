# Cleanup Unused Docker Containers
# These containers are from old configuration and no longer needed

Write-Host "🧹 Cleaning up unused Docker containers..." -ForegroundColor Cyan

# Remove postgres-bridge (unused)
Write-Host "`nRemoving postgres-bridge (Port 5435)..." -ForegroundColor Yellow
docker rm postgres-bridge 2>$null
if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ postgres-bridge removed" -ForegroundColor Green
} else {
    Write-Host "⚠️  postgres-bridge not found or already removed" -ForegroundColor Gray
}

# Remove redis-bridge (unused)
Write-Host "`nRemoving redis-bridge (Port 6382)..." -ForegroundColor Yellow
docker rm redis-bridge 2>$null
if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ redis-bridge removed" -ForegroundColor Green
} else {
    Write-Host "⚠️  redis-bridge not found or already removed" -ForegroundColor Gray
}

Write-Host "`n📊 Current running containers:" -ForegroundColor Cyan
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"

Write-Host "`n✅ Cleanup complete!" -ForegroundColor Green
Write-Host "`nYour active services:" -ForegroundColor Cyan
Write-Host "  ✅ valhalla-singapore (8802)" -ForegroundColor White
Write-Host "  ✅ traffic-plugin (8804)" -ForegroundColor White
Write-Host "  ✅ postgres-traffic (5434)" -ForegroundColor White
Write-Host "  ✅ redis-traffic (6380)" -ForegroundColor White
Write-Host "  ✅ traffic-bridge (8805)" -ForegroundColor White
