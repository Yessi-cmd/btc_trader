param(
    [ValidateSet('run', 'check', 'report')]
    [string]$Command = 'run'
)

$projectRoot = Split-Path -Parent $PSScriptRoot
Push-Location $projectRoot
try {
    $pythonPath = Join-Path $projectRoot '.venv\Scripts\python.exe'
    if (!(Test-Path -LiteralPath $pythonPath)) {
        throw '请先创建 .venv 并执行 python -m pip install -e .'
    }
    & $pythonPath -m btc_trader $Command
    $resultCode = $LASTEXITCODE
} finally {
    Pop-Location
}
exit $resultCode
