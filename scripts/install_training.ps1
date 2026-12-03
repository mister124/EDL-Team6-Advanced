param(
    [ValidateSet('cpu', 'cuda')]
    [string]$Device = 'cpu'
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$projectPython = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $projectPython)) { throw 'Project .venv is missing.' }
$build = if ($Device -eq 'cuda') { 'cu128' } else { 'cpu' }
& $projectPython -m pip install "torch==2.9.1+$build" --index-url "https://download.pytorch.org/whl/$build"
if ($LASTEXITCODE -ne 0) { throw "PyTorch $build installation failed." }
& $projectPython -m pip install -r (Join-Path $projectRoot 'requirements-training.txt')
if ($LASTEXITCODE -ne 0) { throw 'Training requirements installation failed.' }
& $projectPython -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Dependency check failed.' }
if ($Device -eq 'cuda') {
    & $projectPython -c "import torch; print(torch.__version__, torch.cuda.get_device_name(0), (torch.ones(1, device='cuda') + 1).item())"
    if ($LASTEXITCODE -ne 0) { throw 'PyTorch could not run a CUDA operation on this PC.' }
}
Write-Output "Training dependencies installed ($build)."
