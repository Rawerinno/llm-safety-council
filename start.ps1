$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (Get-Command uv -ErrorAction SilentlyContinue) { uv run --python 3.12 python -m llm_safety_council.server }
elseif (Get-Command py -ErrorAction SilentlyContinue) { py -3 -m llm_safety_council.server }
else { python -m llm_safety_council.server }
exit $LASTEXITCODE
