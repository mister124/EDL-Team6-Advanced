$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$projectPython = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $projectPython)) { throw 'Project .venv is missing.' }
& $projectPython -m pip install 'torch==2.9.1' --index-url https://download.pytorch.org/whl/cpu
if ($LASTEXITCODE -ne 0) { throw 'CPU Torch installation failed.' }
& $projectPython -m pip install -r (Join-Path $projectRoot 'requirements-training.txt')
if ($LASTEXITCODE -ne 0) { throw 'Training requirements installation failed.' }
& $projectPython -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Dependency check failed.' }
Write-Output 'Training dependencies installed. Return to ChatGPT to continue.'
