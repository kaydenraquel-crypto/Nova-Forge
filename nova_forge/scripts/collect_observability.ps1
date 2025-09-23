param(
    [string]$ApiBase = "http://localhost:8100",
    [string]$LogFile = "nova_forge_run.log"
)

Write-Host "Tailing telemetry and scraping metrics..." -ForegroundColor Cyan

Start-Process powershell -ArgumentList "-NoLogo", "-Command", "Get-Content -Path $LogFile -Wait" -WindowStyle Hidden

Invoke-WebRequest "$ApiBase/metrics" | Select-Object -ExpandProperty Content

Write-Host "Metrics collected. Stop the tail process manually when finished." -ForegroundColor Green