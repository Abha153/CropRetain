$ErrorActionPreference = "Stop"

$repoRoot = $PSScriptRoot
$backendDir = Join-Path $repoRoot "backend"
$frontendDir = Join-Path $repoRoot "frontend"
$python = Join-Path $backendDir ".venv\Scripts\python.exe"
$backendTemplate = Join-Path $backendDir ".env.example"
$frontendTemplate = Join-Path $frontendDir ".env.example"
$backendEnv = Join-Path $backendDir ".env"
$frontendEnv = Join-Path $frontendDir ".env"

foreach ($template in @($backendTemplate, $frontendTemplate)) {
    if (-not (Test-Path -LiteralPath $template -PathType Leaf)) {
        throw "Required environment template is missing: $template"
    }
}
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    # Create backend\.venv like start-dev.sh does (Python 3.12, same as CI).
    Write-Host "Creating backend\.venv with Python 3.12..."
    $venvDir = Join-Path $backendDir ".venv"
    $launchers = @()
    $pyLauncher = Get-Command "py.exe" -ErrorAction SilentlyContinue
    if ($pyLauncher) { $launchers += ,@($pyLauncher.Source, "-3.12") }
    $py312 = Get-Command "python3.12.exe" -ErrorAction SilentlyContinue
    if ($py312) { $launchers += ,@($py312.Source) }
    foreach ($launcher in $launchers) {
        $exe = $launcher[0]
        $launcherArgs = @($launcher | Select-Object -Skip 1) + @("-m", "venv", $venvDir)
        try {
            cmd.exe /c "`"$exe`" $($launcherArgs -join ' ') >nul 2>&1"
        } catch { }
        if (Test-Path -LiteralPath $python -PathType Leaf) { break }
    }
    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
        throw "Python 3.12 is required to create backend\.venv, but neither 'py -3.12' nor 'python3.12' worked. Install Python 3.12 and retry."
    }
}

if (-not (Test-Path -LiteralPath $backendEnv)) {
    Copy-Item -LiteralPath $backendTemplate -Destination $backendEnv
    Write-Host "Created backend\.env from its template."
} else {
    Write-Host "Keeping existing backend\.env."
}
if (-not (Test-Path -LiteralPath $frontendEnv)) {
    Copy-Item -LiteralPath $frontendTemplate -Destination $frontendEnv
    Write-Host "Created frontend\.env from its template."
} else {
    Write-Host "Keeping existing frontend\.env."
}

function Invoke-CheckedCommand {
    param(
        [Parameter(Mandatory = $true)][string]$FilePath,
        [Parameter(Mandatory = $true)][string[]]$Arguments,
        [Parameter(Mandatory = $true)][string]$WorkingDirectory,
        [Parameter(Mandatory = $true)][string]$Description
    )
    Push-Location $WorkingDirectory
    try {
        & $FilePath @Arguments
        if ($LASTEXITCODE -ne 0) {
            throw "$Description failed with exit code $LASTEXITCODE."
        }
    } finally {
        Pop-Location
    }
}

function Assert-PortAvailable {
    param([int]$Port)
    $listener = [System.Net.Sockets.TcpListener]::new(
        [System.Net.IPAddress]::Loopback, $Port
    )
    try {
        $listener.Start()
    } catch {
        throw "Port $Port is already in use. Stop the existing service and retry."
    } finally {
        $listener.Stop()
    }
}

# Stop a process AND its children. Stop-Process only ends the top process, so
# uvicorn's reload worker or Vite's node process would keep the port bound.
function Stop-ProcessTree {
    param($Process)
    if ($null -eq $Process) { return }
    if (Get-Process -Id $Process.Id -ErrorAction SilentlyContinue) {
        cmd.exe /c "taskkill /PID $($Process.Id) /T /F >nul 2>&1"
    }
}

function Wait-ForEndpoint {
    param(
        [int]$ProcessId,
        [string]$Url,
        [string]$Description,
        [int]$TimeoutSeconds = 60
    )
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        if (-not (Get-Process -Id $ProcessId -ErrorAction SilentlyContinue)) {
            throw "$Description exited before becoming ready."
        }
        try {
            $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 2
            if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 400) {
                return
            }
        } catch {
            # Keep polling while the process starts; timeout includes log details below.
        }
        Start-Sleep -Seconds 2
    }
    throw "$Description did not become ready at $Url within $TimeoutSeconds seconds."
}

Invoke-CheckedCommand -FilePath $python -Arguments @(
    "-m", "pip", "install", "-r", (Join-Path $backendDir "requirements.txt")
) -WorkingDirectory $backendDir -Description "Backend dependency installation"

$npmCommand = Get-Command "npm.cmd" -ErrorAction Stop
Invoke-CheckedCommand -FilePath $npmCommand.Source -Arguments @(
    "install"
) -WorkingDirectory $frontendDir -Description "Frontend dependency installation"

Invoke-CheckedCommand -FilePath $python -Arguments @(
    "-m", "app.init_db"
) -WorkingDirectory $backendDir -Description "Database initialization"

Assert-PortAvailable -Port 8000
Assert-PortAvailable -Port 5173

$logDir = Join-Path $env:TEMP ("cropretain-dev-" + (Get-Date -Format "yyyyMMdd-HHmmss"))
New-Item -ItemType Directory -Path $logDir | Out-Null
$backendOut = Join-Path $logDir "backend.stdout.log"
$backendErr = Join-Path $logDir "backend.stderr.log"
$frontendOut = Join-Path $logDir "frontend.stdout.log"
$frontendErr = Join-Path $logDir "frontend.stderr.log"
$backendProcess = $null
$frontendProcess = $null

try {
    $backendProcess = Start-Process -FilePath $python `
        -ArgumentList @("-m", "uvicorn", "app.main:app", "--reload", "--host", "127.0.0.1", "--port", "8000") `
        -WorkingDirectory $backendDir -PassThru `
        -RedirectStandardOutput $backendOut -RedirectStandardError $backendErr
    Wait-ForEndpoint -ProcessId $backendProcess.Id `
        -Url "http://127.0.0.1:8000/health" -Description "Backend"

    $frontendProcess = Start-Process -FilePath $npmCommand.Source `
        -ArgumentList @("run", "dev", "--", "--host", "127.0.0.1", "--strictPort") `
        -WorkingDirectory $frontendDir -PassThru `
        -RedirectStandardOutput $frontendOut -RedirectStandardError $frontendErr
    Wait-ForEndpoint -ProcessId $frontendProcess.Id `
        -Url "http://127.0.0.1:5173/" -Description "Frontend"
} catch {
    Write-Host "Startup failed: $_" -ForegroundColor Red
    foreach ($log in @($backendOut, $backendErr, $frontendOut, $frontendErr)) {
        if (Test-Path -LiteralPath $log) {
            Write-Host "`n--- $log ---" -ForegroundColor Yellow
            Get-Content -LiteralPath $log -Tail 40
        }
    }
    Stop-ProcessTree -Process $frontendProcess
    Stop-ProcessTree -Process $backendProcess
    throw
}

Write-Host "`nCropRetain is ready:" -ForegroundColor Green
Write-Host "  Backend:  http://127.0.0.1:8000 (health: /health)"
Write-Host "  Frontend: http://127.0.0.1:5173"
Write-Host "  Logs:     $logDir"
Write-Host "Press Ctrl+C to stop both development servers."

# Stay in the foreground so Ctrl+C (or closing the window) stops both servers
# and their child processes instead of leaving them running on ports 8000/5173.
try {
    while ($true) {
        if (-not (Get-Process -Id $backendProcess.Id -ErrorAction SilentlyContinue)) {
            throw "Backend process exited unexpectedly. See logs in $logDir"
        }
        if (-not (Get-Process -Id $frontendProcess.Id -ErrorAction SilentlyContinue)) {
            throw "Frontend process exited unexpectedly. See logs in $logDir"
        }
        Start-Sleep -Seconds 2
    }
} finally {
    Stop-ProcessTree -Process $frontendProcess
    Stop-ProcessTree -Process $backendProcess
    Write-Host "Development servers stopped."
}
