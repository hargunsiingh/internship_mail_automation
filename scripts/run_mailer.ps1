$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

$LogDir = Join-Path $ProjectRoot "logs"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

$Python = "python"
$RuntimePython = "C:\Users\Hargun\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if (Test-Path $RuntimePython) {
    $Python = $RuntimePython
}

$Timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$LogPath = Join-Path $LogDir "run-$Timestamp.log"

& $Python ".\src\internship_mailer.py" *> $LogPath

