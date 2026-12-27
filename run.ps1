Set-Location $PSScriptRoot
if (!(Test-Path models/current.json)) { throw 'Run setup.ps1 first' }
Write-Host 'Open http://localhost:8501 after Streamlit starts. Keep this window open.'
& .\.venv\Scripts\python.exe -m streamlit run app/main.py --server.address localhost --server.port 8501 --server.headless true
if ($LASTEXITCODE) { throw "Streamlit exited with code $LASTEXITCODE" }
