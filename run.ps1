$ProjectDir = $PSScriptRoot
$Python = Join-Path $ProjectDir ".venv\Scripts\python.exe"
$DashboardURL = "http://127.0.0.1:8000"
$HealthURL = "$DashboardURL/api/health"

function Start-Dashboard {
    # Check whether the dashboard is already running
    try {
        Invoke-RestMethod -Uri $HealthURL -TimeoutSec 2 | Out-Null
        Write-Host "Dashboard is already running."
        Start-Process $DashboardURL
        return
    }
    catch {
        # Server is not running; start it below
    }

    Write-Host "Starting dashboard..."

    $Process = Start-Process -FilePath $Python `
        -ArgumentList "-m uvicorn dashboard.api:app --host 127.0.0.1 --port 8000" `
        -WorkingDirectory $ProjectDir `
        -PassThru -NoNewWindow

    try {
        # Wait for the server to become available
        $Ready = $false

        for ($i = 0; $i -lt 30; $i++) {
            if ($Process.HasExited) {
                throw "Dashboard server stopped unexpectedly."
            }

            try {
                Invoke-RestMethod -Uri $HealthURL -TimeoutSec 1 | Out-Null
                $Ready = $true
                break
            }
            catch {
                Start-Sleep -Milliseconds 500
            }
        }

        if (-not $Ready) {
            throw "Dashboard failed to start."
        }

        Start-Process $DashboardURL
        Write-Host "Dashboard is running. Press Ctrl+C to stop."

        $Process.WaitForExit()
    }
    finally {
        if (-not $Process.HasExited) {
            Stop-Process -Id $Process.Id -Force
        }
    }
}

while ($true) {
    Write-Host "`n===== Letterboxd Data Analyzer ====="
    Write-Host "1. Import / Update Database"
    Write-Host "2. Display Dashboard"
    Write-Host "3. Exit"

    $Choice = Read-Host "`nSelect an option"

    switch ($Choice) {
        "1" {
            & $Python -m core.main
        }
        "2" {
            Start-Dashboard
        }
        "3" {
            Write-Host "Goodbye!"
            break
        }
        default {
            Write-Host "Invalid option. Please try again."
        }
    }
}
