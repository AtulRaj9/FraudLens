$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Invoke-CheckedPython {
    & .\.venv\Scripts\python.exe @args
    if ($LASTEXITCODE) { throw "Failed at $args" }
}
if (!(Test-Path .venv\Scripts\python.exe)) {
    $local = "$HOME\AppData\Local\Programs\Python\Python313\python.exe"
    if (Test-Path $local) { & $local -m venv .venv } else { py -3.13 -m venv .venv }
}
if (!(Test-Path .git) -and (Get-Command git -ErrorAction SilentlyContinue)) { git init }
$env:Path = "$PSScriptRoot\.venv\Scripts;$env:Path"
Invoke-CheckedPython -m pip install -r requirements.txt
Invoke-CheckedPython -m pip check
Write-Host 'Loading the 284,807-row dataset and training seven candidates. The first download may take several minutes.'
Invoke-CheckedPython -m src.train
Write-Host 'Checking database integrity, model predictions and all six pages...'
Invoke-CheckedPython -m pytest -q
Write-Host 'Executing the analysis notebook and preparing the PDF...'
Invoke-CheckedPython -m nbconvert --execute --to notebook --inplace notebooks/analysis.ipynb --ExecutePreprocessor.timeout=300
Invoke-CheckedPython -m src.report
Add-Content PROJECT_STATUS.md "- $(Get-Date -Format s) Training, database, pytest, notebook and PDF completed by setup. See reports for measured results."
& .\run.ps1

