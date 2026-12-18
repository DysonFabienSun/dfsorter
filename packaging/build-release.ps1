param(
    [string]$IsccPath,
    [string]$ChineseIsl
)

$ErrorActionPreference = 'Stop'
$buildInstaller = $IsccPath -or $ChineseIsl
if ($buildInstaller) {
    if (-not $IsccPath -or -not $ChineseIsl) {
        throw 'Provide both -IsccPath and -ChineseIsl to build the installer.'
    }
    $compiler = (Resolve-Path -LiteralPath $IsccPath).Path
    $languageFile = (Resolve-Path -LiteralPath $ChineseIsl).Path
}
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $root
if (-not $IsWindows) { throw 'Windows is required for the portable release build.' }
$versionMatch = Select-String -Path (Join-Path $root 'pyproject.toml') -Pattern '^version = "([0-9]+\.[0-9]+\.[0-9]+)"$' | Select-Object -First 1
if (-not $versionMatch) { throw 'Project version not found.' }
$version = $versionMatch.Matches[0].Groups[1].Value
& uv sync --locked --no-dev --group build --python 3.13
if ($LASTEXITCODE -ne 0) { throw 'uv sync failed.' }
if ($root.Contains(',')) {
    # Qt's QLibraryInfo truncates the compiled plugin path at a comma.
    $sitePackages = Join-Path $root '.venv/Lib/site-packages'
    Set-Content -LiteralPath (Join-Path $root '.venv/Scripts/qt.conf') -Value "[Paths]`nPrefix=."
    foreach ($name in @('plugins', 'translations', 'qml')) {
        $link = Join-Path $sitePackages $name
        $target = Join-Path $sitePackages "PySide6/$name"
        if ((Test-Path -LiteralPath $target) -and -not (Test-Path -LiteralPath $link)) {
            New-Item -ItemType Junction -Path $link -Target $target | Out-Null
        }
    }
}
. (Join-Path $root 'packaging/dependencies.ps1')
& (Join-Path $root 'setup-playback.ps1')
$dependency = Get-VerifiedDependency -Name ffmpeg -Root $root
$extracted = $dependency.Directory
$ffmpeg = Get-ChildItem -LiteralPath $extracted -Recurse -Filter ffmpeg.exe | Select-Object -First 1
$ffprobe = Get-ChildItem -LiteralPath $extracted -Recurse -Filter ffprobe.exe | Select-Object -First 1
if (-not $ffmpeg -or -not $ffprobe) { throw 'FFmpeg archive lacks ffmpeg.exe or ffprobe.exe.' }

$dist = Join-Path $root 'build/dist'
$work = Join-Path $root 'build/pyinstaller'
$spec = Join-Path $root 'build/spec'
& uv run --no-sync pyinstaller --noconfirm --clean --onedir --windowed --name DFSorter --icon (Join-Path $root 'resources/mascot/dfsorter.ico') --paths src --distpath $dist --workpath $work --specpath $spec packaging/app_entry.py
if ($LASTEXITCODE -ne 0) { throw 'App packaging failed.' }
& uv run --no-sync pyinstaller --noconfirm --clean --onefile --windowed --name DFSorterUpdater --paths src --distpath $dist --workpath $work --specpath $spec packaging/updater_entry.py
if ($LASTEXITCODE -ne 0) { throw 'Updater packaging failed.' }
$portable = Join-Path $dist 'DFSorter'
. (Join-Path $PSScriptRoot 'translations.ps1')
Copy-DFSorterTranslations -Source $root -EnvironmentRoot $root -Bundle $portable
Copy-Item (Join-Path $dist 'DFSorterUpdater.exe') $portable
Copy-Item (Join-Path $root '.venv/Lib/site-packages/PySide6/plugins') (Join-Path $portable '_internal/PySide6/plugins') -Recurse
New-Item -ItemType Directory -Force (Join-Path $portable 'resources/mascot'), (Join-Path $portable 'runtime/mpv') | Out-Null
Copy-Item (Join-Path $root 'resources/icons') (Join-Path $portable 'resources/icons') -Recurse
Copy-Item (Join-Path $root 'resources/fonts') (Join-Path $portable 'resources/fonts') -Recurse
Copy-Item (Join-Path $root 'resources/mascot/dfsorter.ico') (Join-Path $portable 'resources/mascot')
Copy-Item (Join-Path $root 'runtime/mpv/libmpv-2.dll') (Join-Path $portable 'runtime/mpv')
Copy-Item (Join-Path $root 'runtime/mpv/Copyright') (Join-Path $portable 'runtime/mpv')
Copy-Item (Join-Path $root 'runtime/mpv/LICENSE.*') (Join-Path $portable 'runtime/mpv')
New-Item -ItemType Directory -Force (Join-Path $portable 'bin'), (Join-Path $portable 'defaults/games'), (Join-Path $portable 'defaults/tips'), (Join-Path $portable 'licenses/ffmpeg'), (Join-Path $portable 'licenses/python-packages') | Out-Null
Copy-Item $ffmpeg.FullName (Join-Path $portable 'bin/ffmpeg.exe')
Copy-Item $ffprobe.FullName (Join-Path $portable 'bin/ffprobe.exe')
Copy-Item (Join-Path $root 'configs/shipped/*.yaml') (Join-Path $portable 'defaults/games')
Copy-Item (Join-Path $root 'configs/tips/*.yaml') (Join-Path $portable 'defaults/tips')
$chineseTips = Join-Path $root 'configs/tips/zh_CN'
if (Test-Path -LiteralPath $chineseTips -PathType Container) {
    Copy-Item -LiteralPath $chineseTips -Destination (Join-Path $portable 'defaults/tips') -Recurse
}
Copy-Item (Join-Path $root 'resources/agent-skill') (Join-Path $portable 'defaults/agent-skill') -Recurse
Copy-Item (Join-Path $root 'LICENSE') $portable
Copy-Item (Join-Path $root 'packaging/THIRD-PARTY-NOTICES.txt') $portable
Get-ChildItem -LiteralPath $extracted -Recurse -File | Where-Object { $_.Name -match '^(LICENSE|COPYING|COPYRIGHT)' } | ForEach-Object {
    Copy-Item $_.FullName (Join-Path $portable "licenses/ffmpeg/$($_.Name)") -Force
}
Get-ChildItem -LiteralPath (Join-Path $root '.venv/Lib/site-packages') -Directory -Filter '*.dist-info' | ForEach-Object {
    $licenses = Get-ChildItem -LiteralPath $_.FullName -Recurse -File | Where-Object { $_.Name -match '^(LICENSE|COPYING|COPYRIGHT|NOTICE)' }
    foreach ($license in $licenses) {
        $destination = Join-Path $portable "licenses/python-packages/$($_.Name)/$($license.Name)"
        New-Item -ItemType Directory -Force (Split-Path $destination) | Out-Null
        Copy-Item $license.FullName $destination -Force
    }
}
& uv run --no-sync python packaging/write_manifest.py $portable $version
if ($LASTEXITCODE -ne 0) { throw 'Release manifest generation failed.' }
$zip = Join-Path $root 'build/DFSorter-Windows-x64.zip'
Compress-Archive -LiteralPath $portable -DestinationPath $zip -Force
Write-Output "Portable release: $zip"

if ($buildInstaller) {
    $output = Join-Path $root 'build'
    $installer = Join-Path $output 'DFSorter-Windows-x64-Setup.exe'
    & $compiler "/DAppVersion=$version" "/DPayloadDir=$portable" "/DChineseIsl=$languageFile" `
        "/O$output" '/FDFSorter-Windows-x64-Setup' (Join-Path $PSScriptRoot 'DFSorter.iss')
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $installer -PathType Leaf)) {
        throw 'Inno Setup did not produce the release installer.'
    }
    Write-Output "Windows installer: $installer"
}
