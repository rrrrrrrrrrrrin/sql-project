
$ErrorActionPreference = "Stop"

$ComposeFile = "docker-compose-with-init.yml"
$EnvFile = ".env.docker"

Write-Host "Checking deployment files..."

if (-not (Test-Path $ComposeFile)) {
    throw "Docker Compose file not found: $ComposeFile"
}

if (-not (Test-Path $EnvFile)) {
    throw "Environment file not found: $EnvFile"
}

Write-Host "Validating Docker Compose configuration..."

docker compose --env-file $EnvFile -f $ComposeFile config --quiet

if ($LASTEXITCODE -ne 0) {
    throw "Docker Compose configuration is invalid."
}

Write-Host "Building and starting GameStore..."

docker compose --env-file $EnvFile -f $ComposeFile up -d --build

if ($LASTEXITCODE -ne 0) {
    throw "Failed to start GameStore containers."
}

Write-Host "Checking container status..."

docker compose --env-file $EnvFile -f $ComposeFile ps

Write-Host "Checking backend health through frontend..."

try {
    $response = Invoke-WebRequest `
        -Uri "http://localhost:5173/api/health" `
        -TimeoutSec 10

    if ($response.StatusCode -eq 200) {
        Write-Host "GameStore deployment successful!"
    }
}
catch {
    Write-Warning "Containers started, but health endpoint did not respond."
    Write-Host "Check logs with:"
    Write-Host "docker compose --env-file $EnvFile -f $ComposeFile logs"
}
