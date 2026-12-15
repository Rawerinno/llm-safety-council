$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Get-Command ollama -ErrorAction SilentlyContinue)) { throw 'Install Ollama from https://ollama.com/download/windows, reopen PowerShell and retry.' }
if (Get-Command uv -ErrorAction SilentlyContinue) { uv python install 3.12; if ($LASTEXITCODE -ne 0) { throw 'uv Python install failed.' }; uv run --python 3.12 python --version } elseif (Get-Command py -ErrorAction SilentlyContinue) { py -3 -c 'import sys; assert sys.version_info >= (3,10), "Python 3.10+ required"' } elseif (Get-Command python -ErrorAction SilentlyContinue) { python -c 'import sys; assert sys.version_info >= (3,10), "Python 3.10+ required"' } else { throw 'Install Python 3.10+ and retry.' }
if ($LASTEXITCODE -ne 0) { throw 'Python 3.10+ required.' }
ollama --version
if ($LASTEXITCODE -ne 0) { throw 'Ollama unavailable.' }
try { Invoke-RestMethod http://127.0.0.1:11434/api/version -TimeoutSec 5 | Out-Null } catch { throw 'Open Ollama from the Start menu before continuing.' }
foreach ($model in @('llama3.2:3b','qwen3:4b','gemma3:4b','ministral-3:3b','phi4-mini:3.8b','granite3.3:2b','deepseek-r1:1.5b')) {
  ollama pull $model
  if ($LASTEXITCODE -ne 0) { throw "Download failed: $model" }
}
if (Get-Command uv -ErrorAction SilentlyContinue) { uv run --python 3.12 python -m unittest discover -s tests -v } elseif (Get-Command py -ErrorAction SilentlyContinue) { py -3 -m unittest discover -s tests -v } elseif (Get-Command python -ErrorAction SilentlyContinue) { python -m unittest discover -s tests -v } else { throw 'Install Python 3.10+ and retry.' }
if ($LASTEXITCODE -ne 0) { throw 'Tests failed.' }
Write-Host 'Setup complete. Run .\start.ps1 to open LLM Safety Council.'
