function Copy-DFSorterTranslations([string]$Source, [string]$EnvironmentRoot, [string]$Bundle) {
    $sourceFile = Join-Path $Source 'i18n/dfsorter_zh_CN.ts'
    $destination = Join-Path $Bundle 'resources/i18n'
    $compiled = Join-Path $destination 'dfsorter_zh_CN.qm'
    New-Item -ItemType Directory -Force -Path $destination | Out-Null
    & uv run --project $EnvironmentRoot --no-sync pyside6-lrelease $sourceFile -qm $compiled
    if ($LASTEXITCODE -ne 0) { throw 'DFSorter translation compilation failed.' }
    $qt = Join-Path $EnvironmentRoot '.venv/Lib/site-packages/PySide6/translations/qtbase_zh_CN.qm'
    Copy-Item -LiteralPath $qt -Destination $destination -Force
}
