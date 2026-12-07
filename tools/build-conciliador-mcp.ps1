param([string]$Release='2.1')
$ErrorActionPreference='Stop'
if($Release -notmatch '^[0-9]+\.[0-9]+$'){throw 'Versao de pacote invalida.'}
$projectRoot=Split-Path -Parent $PSScriptRoot
$pythonExe=Join-Path $projectRoot '.cache\mcp-venv\Scripts\python.exe'
$source=Join-Path $projectRoot 'integrations\conciliador_mcp'
$runtime=Join-Path $projectRoot '.cache\mcp-runtime-v0.0.21\tunnel-client-runtime-cloudflared.exe'
if(-not(Test-Path -LiteralPath $runtime)){throw 'Baixe e valide o runtime oficial antes da compilacao.'}
Push-Location -LiteralPath $source
try {
 & $pythonExe -m PyInstaller --noconfirm --onefile --windowed --name ConciliadorMCP --distpath "$projectRoot\dist\ConciliadorMCP-$Release" --workpath "$projectRoot\build\ConciliadorMCP-$Release" --specpath "$projectRoot\build\ConciliadorMCP-$Release" --hidden-import anyio._backends._asyncio --hidden-import win32crypt --hidden-import pystray._win32 --hidden-import pyarrow.parquet --collect-submodules sqlglot --copy-metadata mcp --copy-metadata sqlglot --copy-metadata pyarrow --add-binary "$runtime;." executavel.py
 if($LASTEXITCODE -ne 0){throw 'Falha ao compilar ConciliadorMCP.'}
} finally {Pop-Location}
