$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (Get-Command uv -ErrorAction SilentlyContinue) { uv run --python 3.12 python -m trijudge.server }
elseif (Get-Command py -ErrorAction SilentlyContinue) { py -3 -m trijudge.server }
else { python -m trijudge.server }
exit $LASTEXITCODE
