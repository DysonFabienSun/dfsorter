$ErrorActionPreference = 'Stop'

$venvConfigPath = Join-Path $PSScriptRoot '.venv\pyvenv.cfg'
if (-not (Test-Path -LiteralPath $venvConfigPath)) {
    throw 'Python environment missing. Run uv sync --python 3.13 first.'
}

$pythonHome = Get-Content -LiteralPath $venvConfigPath |
    Where-Object { $_ -match '^home\s*=\s*(.+)$' } |
    ForEach-Object { $Matches[1].Trim() } |
    Select-Object -First 1
if (-not $pythonHome) {
    throw 'Python environment configuration has no home interpreter.'
}

$pythonwPath = Join-Path $pythonHome 'pythonw.exe'
if (-not (Test-Path -LiteralPath $pythonwPath)) {
    throw "GUI Python interpreter missing at $pythonwPath."
}

. (Join-Path $PSScriptRoot 'packaging/shortcut.ps1')
$shortcutPath = Join-Path ([Environment]::GetFolderPath('Programs')) 'DFSuite\DFSorter Dev.lnk'
$launcher = Join-Path $PSScriptRoot 'launch.pyw'
Write-DFSorterShortcut -Path $shortcutPath -TargetPath $pythonwPath -WorkingDirectory $PSScriptRoot `
    -IconPath (Join-Path $PSScriptRoot 'resources/mascot/dfsorter-dev.ico') -AppId 'DFSorter.Dev' `
    -Arguments ('"' + $launcher + '"')
Write-Output "Created $shortcutPath"
