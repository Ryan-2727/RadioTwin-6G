param(
    [ValidateSet('cpu', 'rt')]
    [string] $Mode = 'cpu'
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$environment = if ($Mode -eq 'rt') { '.venv-rt' } else { '.venv' }
$python = Join-Path $root "$environment/Scripts/python.exe"
$frontend = Join-Path $root 'frontend'
$vite = Join-Path $frontend 'node_modules/vite/bin/vite.js'

if (!(Test-Path -LiteralPath $python) -or !(Test-Path -LiteralPath $vite)) {
    throw "Install the $environment and frontend dependencies listed in README.md before starting."
}

$node = (Get-Command node.exe -CommandType Application | Select-Object -First 1).Source
$processes = @()
try {
    $processes += Start-Process -FilePath $python -WorkingDirectory $root -NoNewWindow -PassThru -ArgumentList @(
        '-m', 'uvicorn', 'backend.api:app', '--host', '127.0.0.1', '--port', '8000'
    )
    $processes += Start-Process -FilePath $node -WorkingDirectory $frontend -NoNewWindow -PassThru -ArgumentList @(
        'node_modules/vite/bin/vite.js', '--host', '127.0.0.1', '--port', '5173', '--strictPort'
    )
    Write-Host "RadioTwin-6G ($Mode) at http://127.0.0.1:5173. Press Ctrl+C to stop."
    while (!($processes | Where-Object HasExited)) {
        Start-Sleep -Milliseconds 200
    }
    $failed = $processes | Where-Object { $_.HasExited -and $_.ExitCode -ne 0 } | Select-Object -First 1
    if ($failed) {
        throw "A development server exited with code $($failed.ExitCode). See its output above."
    }
}
finally {
    foreach ($process in $processes) {
        if (!$process.HasExited) { Stop-Process -InputObject $process -ErrorAction SilentlyContinue }
        $process.Dispose()
    }
}
