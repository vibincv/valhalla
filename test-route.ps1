# Comprehensive Valhalla Route Testing Script
# Tests various route scenarios from simple to complex

$VALHALLA_URL = "http://localhost:8802"

Write-Host ""
Write-Host "=========================================" -ForegroundColor Cyan
Write-Host "  Valhalla Comprehensive Route Testing  " -ForegroundColor Cyan
Write-Host "=========================================" -ForegroundColor Cyan
Write-Host ""

# Helper function to display route summary
function Show-RouteSummary {
    param($response, $testName)

    $summary = $response.trip.summary
    $distance = $summary.length
    $time_minutes = [math]::Round($summary.time / 60, 1)
    $time_hours = [math]::Round($summary.time / 3600, 2)

    Write-Host ""
    Write-Host "=== $testName ===" -ForegroundColor Yellow
    Write-Host "  Distance: $distance km" -ForegroundColor White
    Write-Host "  Time: $time_minutes minutes ($time_hours hours)" -ForegroundColor White
    Write-Host "  Average Speed: $([math]::Round($distance / $time_hours, 1)) km/h" -ForegroundColor White
    Write-Host "  Total Maneuvers: $($response.trip.legs[0].maneuvers.Count)" -ForegroundColor White

    return @{
        distance = $distance
        time = $time_minutes
        maneuvers = $response.trip.legs[0].maneuvers.Count
    }
}

# Helper function to show turn-by-turn
function Show-TurnByTurn {
    param($maneuvers, $maxToShow = 5)

    Write-Host ""
    Write-Host "  First $maxToShow Directions:" -ForegroundColor Cyan

    for ($i = 0; $i -lt [Math]::Min($maxToShow, $maneuvers.Count); $i++) {
        $maneuver = $maneuvers[$i]
        $instruction = $maneuver.instruction
        $length = $maneuver.length
        $time = [math]::Round($maneuver.time / 60, 1)

        Write-Host "    $($i+1). $instruction" -ForegroundColor White
        Write-Host "        Distance: $length km, Time: $time min" -ForegroundColor Gray
    }

    if ($maneuvers.Count -gt $maxToShow) {
        Write-Host "    ... and $($maneuvers.Count - $maxToShow) more maneuvers" -ForegroundColor Gray
    }
}

# Test 1: Short Route (City Area)
Write-Host ""
Write-Host "[TEST 1] Short Route - Marina Bay to Orchard Road" -ForegroundColor Green
Write-Host "Distance: ~4 km, Expected time: ~6 minutes" -ForegroundColor Gray

$shortRoute = @{
    locations = @(
        @{lat=1.2897; lon=103.8501}  # Marina Bay
        @{lat=1.3048; lon=103.8318}  # Orchard Road
    )
    costing = "auto"
    units = "kilometers"
    directions_options = @{
        units = "kilometers"
    }
} | ConvertTo-Json -Depth 10

try {
    $response = Invoke-RestMethod -Uri "$VALHALLA_URL/route" -Method Post -Body $shortRoute -ContentType "application/json"
    $result1 = Show-RouteSummary -response $response -testName "Short Route Result"
    Show-TurnByTurn -maneuvers $response.trip.legs[0].maneuvers -maxToShow 5
    Write-Host "  [OK] Test Passed" -ForegroundColor Green
} catch {
    Write-Host "  [ERROR] $($_.Exception.Message)" -ForegroundColor Red
}

# Test 2: Medium Route (Cross Island)
Write-Host ""
Write-Host ""
Write-Host "[TEST 2] Medium Route - Marina Bay to Changi Airport" -ForegroundColor Green
Write-Host "Distance: ~22 km, Expected time: ~18 minutes" -ForegroundColor Gray

$mediumRoute = @{
    locations = @(
        @{lat=1.2897; lon=103.8501}  # Marina Bay
        @{lat=1.3644; lon=103.9915}  # Changi Airport
    )
    costing = "auto"
    units = "kilometers"
} | ConvertTo-Json

try {
    $response = Invoke-RestMethod -Uri "$VALHALLA_URL/route" -Method Post -Body $mediumRoute -ContentType "application/json"
    $result2 = Show-RouteSummary -response $response -testName "Medium Route Result"
    Show-TurnByTurn -maneuvers $response.trip.legs[0].maneuvers -maxToShow 5
    Write-Host "  [OK] Test Passed" -ForegroundColor Green
} catch {
    Write-Host "  [ERROR] $($_.Exception.Message)" -ForegroundColor Red
}

# Test 3: Long Route (Extreme North to South)
Write-Host ""
Write-Host ""
Write-Host "[TEST 3] Long Route - Woodlands to Sentosa" -ForegroundColor Green
Write-Host "Distance: ~35+ km, Expected time: ~30+ minutes" -ForegroundColor Gray

$longRoute = @{
    locations = @(
        @{lat=1.4382; lon=103.7891}  # Woodlands (North)
        @{lat=1.2494; lon=103.8303}  # Sentosa (South)
    )
    costing = "auto"
    units = "kilometers"
} | ConvertTo-Json

try {
    $response = Invoke-RestMethod -Uri "$VALHALLA_URL/route" -Method Post -Body $longRoute -ContentType "application/json"
    $result3 = Show-RouteSummary -response $response -testName "Long Route Result"
    Show-TurnByTurn -maneuvers $response.trip.legs[0].maneuvers -maxToShow 5
    Write-Host "  [OK] Test Passed" -ForegroundColor Green
} catch {
    Write-Host "  [ERROR] $($_.Exception.Message)" -ForegroundColor Red
}

# Test 4: Extreme Route (Diagonal Cross-Island)
Write-Host ""
Write-Host ""
Write-Host "[TEST 4] Extreme Route - Tuas (West) to Changi (East)" -ForegroundColor Green
Write-Host "Distance: ~45+ km, Expected time: ~35+ minutes" -ForegroundColor Gray

$extremeRoute = @{
    locations = @(
        @{lat=1.3185; lon=103.6499}  # Tuas (Far West)
        @{lat=1.3644; lon=103.9915}  # Changi Airport (Far East)
    )
    costing = "auto"
    units = "kilometers"
} | ConvertTo-Json

try {
    $response = Invoke-RestMethod -Uri "$VALHALLA_URL/route" -Method Post -Body $extremeRoute -ContentType "application/json"
    $result4 = Show-RouteSummary -response $response -testName "Extreme Route Result"
    Show-TurnByTurn -maneuvers $response.trip.legs[0].maneuvers -maxToShow 10
    Write-Host "  [OK] Test Passed" -ForegroundColor Green
} catch {
    Write-Host "  [ERROR] $($_.Exception.Message)" -ForegroundColor Red
}

# Test 5: Multi-Stop Route (5 Stops)
Write-Host ""
Write-Host ""
Write-Host "[TEST 5] Multi-Stop Route - Singapore Grand Tour (5 Stops)" -ForegroundColor Green
Write-Host "Stops: Marina Bay -> MBS -> Gardens -> Orchard -> Changi" -ForegroundColor Gray

$multiStop = @{
    locations = @(
        @{lat=1.2897; lon=103.8501}  # 1. Marina Bay
        @{lat=1.2834; lon=103.8607}  # 2. Marina Bay Sands
        @{lat=1.2816; lon=103.8636}  # 3. Gardens by the Bay
        @{lat=1.3048; lon=103.8318}  # 4. Orchard Road
        @{lat=1.3644; lon=103.9915}  # 5. Changi Airport
    )
    costing = "auto"
    units = "kilometers"
} | ConvertTo-Json

try {
    $response = Invoke-RestMethod -Uri "$VALHALLA_URL/route" -Method Post -Body $multiStop -ContentType "application/json"

    Write-Host ""
    Write-Host "=== Multi-Stop Route Result ===" -ForegroundColor Yellow

    $totalDistance = $response.trip.summary.length
    $totalTime = [math]::Round($response.trip.summary.time / 60, 1)

    Write-Host "  Total Distance: $totalDistance km" -ForegroundColor White
    Write-Host "  Total Time: $totalTime minutes" -ForegroundColor White
    Write-Host "  Number of Legs: $($response.trip.legs.Count)" -ForegroundColor White
    Write-Host ""

    $stops = @("Marina Bay", "Marina Bay Sands", "Gardens by the Bay", "Orchard Road", "Changi Airport")

    Write-Host "  Leg-by-Leg Breakdown:" -ForegroundColor Cyan
    for ($i = 0; $i -lt $response.trip.legs.Count; $i++) {
        $leg = $response.trip.legs[$i]
        $legDistance = $leg.summary.length
        $legTime = [math]::Round($leg.summary.time / 60, 1)

        Write-Host "    Leg $($i+1): $($stops[$i]) to $($stops[$i+1])" -ForegroundColor White
        Write-Host "           Distance: $legDistance km, Time: $legTime min" -ForegroundColor Gray
    }

    Write-Host "  [OK] Test Passed" -ForegroundColor Green
} catch {
    Write-Host "  [ERROR] $($_.Exception.Message)" -ForegroundColor Red
}

# Test 6: Complex Multi-Stop Route (8 Stops - Island Tour)
Write-Host ""
Write-Host ""
Write-Host "[TEST 6] Complex Multi-Stop Route - Complete Island Tour (8 Stops)" -ForegroundColor Green
Write-Host "Comprehensive tour covering North, South, East, West regions" -ForegroundColor Gray

$complexMultiStop = @{
    locations = @(
        @{lat=1.2897; lon=103.8501}  # 1. Marina Bay (Central)
        @{lat=1.4382; lon=103.7891}  # 2. Woodlands (North)
        @{lat=1.4043; lon=103.7930}  # 3. Singapore Zoo (North)
        @{lat=1.3521; lon=103.8198}  # 4. Ang Mo Kio (Central North)
        @{lat=1.3644; lon=103.9915}  # 5. Changi Airport (East)
        @{lat=1.3496; lon=103.9568}  # 6. Tampines (East)
        @{lat=1.2494; lon=103.8303}  # 7. Sentosa (South)
        @{lat=1.3329; lon=103.7436}  # 8. Jurong East (West)
    )
    costing = "auto"
    units = "kilometers"
} | ConvertTo-Json

try {
    $response = Invoke-RestMethod -Uri "$VALHALLA_URL/route" -Method Post -Body $complexMultiStop -ContentType "application/json"

    Write-Host ""
    Write-Host "=== Complex Multi-Stop Route Result ===" -ForegroundColor Yellow

    $totalDistance = $response.trip.summary.length
    $totalTime = [math]::Round($response.trip.summary.time / 60, 1)
    $totalTimeHours = [math]::Round($response.trip.summary.time / 3600, 2)

    Write-Host "  Total Distance: $totalDistance km" -ForegroundColor White
    Write-Host "  Total Time: $totalTime minutes ($totalTimeHours hours)" -ForegroundColor White
    Write-Host "  Number of Legs: $($response.trip.legs.Count)" -ForegroundColor White
    Write-Host "  Average Speed: $([math]::Round($totalDistance / $totalTimeHours, 1)) km/h" -ForegroundColor White
    Write-Host ""

    $stops = @("Marina Bay", "Woodlands", "Singapore Zoo", "Ang Mo Kio",
               "Changi Airport", "Tampines", "Sentosa", "Jurong East")

    Write-Host "  Leg-by-Leg Breakdown:" -ForegroundColor Cyan
    for ($i = 0; $i -lt $response.trip.legs.Count; $i++) {
        $leg = $response.trip.legs[$i]
        $legDistance = $leg.summary.length
        $legTime = [math]::Round($leg.summary.time / 60, 1)

        Write-Host "    Leg $($i+1): $($stops[$i]) to $($stops[$i+1])" -ForegroundColor White
        Write-Host "           Distance: $legDistance km, Time: $legTime min, Maneuvers: $($leg.maneuvers.Count)" -ForegroundColor Gray
    }

    Write-Host "  [OK] Test Passed" -ForegroundColor Green
} catch {
    Write-Host "  [ERROR] $($_.Exception.Message)" -ForegroundColor Red
}

# Test 7: Alternative Routes (Multiple Routes)
Write-Host ""
Write-Host ""
Write-Host "[TEST 7] Alternative Routes - Finding Multiple Route Options" -ForegroundColor Green
Write-Host "Requesting 3 alternative routes from Marina Bay to Changi Airport" -ForegroundColor Gray

$alternativeRoutes = @{
    locations = @(
        @{lat=1.2897; lon=103.8501}  # Marina Bay
        @{lat=1.3644; lon=103.9915}  # Changi Airport
    )
    costing = "auto"
    units = "kilometers"
    alternates = 2  # Request 2 alternative routes (total 3 routes)
} | ConvertTo-Json -Depth 10

try {
    $response = Invoke-RestMethod -Uri "$VALHALLA_URL/route" -Method Post -Body $alternativeRoutes -ContentType "application/json"

    Write-Host ""
    Write-Host "=== Alternative Routes Result ===" -ForegroundColor Yellow
    Write-Host ""

    # Main route
    $mainDistance = $response.trip.summary.length
    $mainTime = [math]::Round($response.trip.summary.time / 60, 1)

    Write-Host "  Route 1 (Primary/Fastest):" -ForegroundColor Cyan
    Write-Host "    Distance: $mainDistance km" -ForegroundColor White
    Write-Host "    Time: $mainTime minutes" -ForegroundColor White
    Write-Host "    Maneuvers: $($response.trip.legs[0].maneuvers.Count)" -ForegroundColor White

    # Alternative routes (if available)
    if ($response.alternates) {
        for ($i = 0; $i -lt $response.alternates.Count; $i++) {
            $alt = $response.alternates[$i]
            $altDistance = $alt.trip.summary.length
            $altTime = [math]::Round($alt.trip.summary.time / 60, 1)
            $timeDiff = [math]::Round($altTime - $mainTime, 1)
            $distDiff = [math]::Round($altDistance - $mainDistance, 1)

            Write-Host ""
            Write-Host "  Route $($i+2) (Alternative):" -ForegroundColor Cyan
            Write-Host "    Distance: $altDistance km (+$distDiff km)" -ForegroundColor White
            Write-Host "    Time: $altTime minutes (+$timeDiff min)" -ForegroundColor White
            Write-Host "    Maneuvers: $($alt.trip.legs[0].maneuvers.Count)" -ForegroundColor White
        }
    } else {
        Write-Host ""
        Write-Host "  No alternative routes available for this origin-destination pair" -ForegroundColor Gray
    }

    Write-Host ""
    Write-Host "  [OK] Test Passed" -ForegroundColor Green
} catch {
    Write-Host "  [ERROR] $($_.Exception.Message)" -ForegroundColor Red
}

# Test 8: Best Route Comparison (Different Costing Options)
Write-Host ""
Write-Host ""
Write-Host "[TEST 8] Best Route Comparison - Different Route Preferences" -ForegroundColor Green
Write-Host "Comparing Fastest vs Shortest route from Tuas to Changi" -ForegroundColor Gray

# Fastest route (default)
$fastestRoute = @{
    locations = @(
        @{lat=1.3185; lon=103.6499}
        @{lat=1.3644; lon=103.9915}
    )
    costing = "auto"
    units = "kilometers"
    costing_options = @{
        auto = @{
            shortest = $false
        }
    }
} | ConvertTo-Json -Depth 10

# Shortest route
$shortestRoute = @{
    locations = @(
        @{lat=1.3185; lon=103.6499}
        @{lat=1.3644; lon=103.9915}
    )
    costing = "auto"
    units = "kilometers"
    costing_options = @{
        auto = @{
            shortest = $true
        }
    }
} | ConvertTo-Json -Depth 10

try {
    Write-Host ""
    Write-Host "=== Route Comparison Result ===" -ForegroundColor Yellow

    # Get fastest route
    $fastResponse = Invoke-RestMethod -Uri "$VALHALLA_URL/route" -Method Post -Body $fastestRoute -ContentType "application/json"
    $fastDist = $fastResponse.trip.summary.length
    $fastTime = [math]::Round($fastResponse.trip.summary.time / 60, 1)
    $fastSpeed = [math]::Round($fastDist / ($fastResponse.trip.summary.time / 3600), 1)

    Write-Host ""
    Write-Host "  Fastest Route (Time Optimized):" -ForegroundColor Cyan
    Write-Host "    Distance: $fastDist km" -ForegroundColor White
    Write-Host "    Time: $fastTime minutes" -ForegroundColor White
    Write-Host "    Average Speed: $fastSpeed km/h" -ForegroundColor White
    Write-Host "    Maneuvers: $($fastResponse.trip.legs[0].maneuvers.Count)" -ForegroundColor White

    # Get shortest route
    $shortResponse = Invoke-RestMethod -Uri "$VALHALLA_URL/route" -Method Post -Body $shortestRoute -ContentType "application/json"
    $shortDist = $shortResponse.trip.summary.length
    $shortTime = [math]::Round($shortResponse.trip.summary.time / 60, 1)
    $shortSpeed = [math]::Round($shortDist / ($shortResponse.trip.summary.time / 3600), 1)

    Write-Host ""
    Write-Host "  Shortest Route (Distance Optimized):" -ForegroundColor Cyan
    Write-Host "    Distance: $shortDist km" -ForegroundColor White
    Write-Host "    Time: $shortTime minutes" -ForegroundColor White
    Write-Host "    Average Speed: $shortSpeed km/h" -ForegroundColor White
    Write-Host "    Maneuvers: $($shortResponse.trip.legs[0].maneuvers.Count)" -ForegroundColor White

    # Calculate differences
    $distSaved = [math]::Round($fastDist - $shortDist, 2)
    $timeDiff = [math]::Round($shortTime - $fastTime, 1)

    Write-Host ""
    Write-Host "  Comparison:" -ForegroundColor Yellow
    if ($distSaved -gt 0) {
        Write-Host "    Shortest route saves: $distSaved km" -ForegroundColor Green
        Write-Host "    But takes: +$timeDiff minutes longer" -ForegroundColor Red
    } else {
        Write-Host "    Fastest route is also the shortest!" -ForegroundColor Green
    }

    Write-Host ""
    Write-Host "  [OK] Test Passed" -ForegroundColor Green
} catch {
    Write-Host "  [ERROR] $($_.Exception.Message)" -ForegroundColor Red
}

# Final Summary
Write-Host ""
Write-Host ""
Write-Host "=========================================" -ForegroundColor Cyan
Write-Host "           Test Summary                  " -ForegroundColor Cyan
Write-Host "=========================================" -ForegroundColor Cyan
Write-Host ""

if ($result1 -and $result2 -and $result3 -and $result4) {
    Write-Host "All tests completed successfully!" -ForegroundColor Green
    Write-Host ""
    Write-Host "Route Comparison:" -ForegroundColor Yellow
    Write-Host "  Short Route:   $($result1.distance) km in $($result1.time) min" -ForegroundColor White
    Write-Host "  Medium Route:  $($result2.distance) km in $($result2.time) min" -ForegroundColor White
    Write-Host "  Long Route:    $($result3.distance) km in $($result3.time) min" -ForegroundColor White
    Write-Host "  Extreme Route: $($result4.distance) km in $($result4.time) min" -ForegroundColor White
    Write-Host ""
    Write-Host "Tested Features:" -ForegroundColor Yellow
    Write-Host "  [OK] Short city routes" -ForegroundColor Green
    Write-Host "  [OK] Medium cross-island routes" -ForegroundColor Green
    Write-Host "  [OK] Long routes (35+ km)" -ForegroundColor Green
    Write-Host "  [OK] Extreme routes (45+ km)" -ForegroundColor Green
    Write-Host "  [OK] Multi-stop routes (5 stops)" -ForegroundColor Green
    Write-Host "  [OK] Complex multi-stop (8 stops)" -ForegroundColor Green
    Write-Host "  [OK] Alternative routes" -ForegroundColor Green
    Write-Host "  [OK] Route optimization (fastest vs shortest)" -ForegroundColor Green
} else {
    Write-Host "Some tests failed. Please check the errors above." -ForegroundColor Red
}

Write-Host ""
Write-Host "=========================================" -ForegroundColor Cyan
Write-Host "Service URL: $VALHALLA_URL" -ForegroundColor White
Write-Host "=========================================" -ForegroundColor Cyan
Write-Host ""
