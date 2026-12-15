[CmdletBinding(DefaultParameterSetName = 'Tag')]
param(
    [Parameter(Mandatory, ParameterSetName = 'Tag')][string]$Tag,
    [Parameter(ParameterSetName = 'Tag')][switch]$Force,
    [Parameter(Mandatory, ParameterSetName = 'Verification')][string]$Ref,
    [Parameter(Mandatory, ParameterSetName = 'Verification')][string]$OutDir,
    [Parameter(Mandatory, ParameterSetName = 'Verification')][switch]$NoShortcut
)

$ErrorActionPreference = 'Stop'
if (-not $IsWindows) { throw 'Windows is required for the live build.' }

function Test-BuildRunning([string]$Directory) {
    $executable = Join-Path $Directory 'DFSorter.exe'
    foreach ($process in Get-CimInstance Win32_Process -Filter "Name = 'DFSorter.exe'") {
        # An inaccessible executable path cannot be ruled out.
        if (-not $process.ExecutablePath -or $process.ExecutablePath -eq $executable) {
            return $true
        }
    }
    return $false
}

function Get-BuildDirectory([string]$Path, [string]$Parent) {
    $item = Get-Item -LiteralPath $Path -Force
    if (-not $item.PSIsContainer -or $item.LinkType -or $item.Parent.FullName -ne $Parent) {
        throw "Expected a regular directory under $Parent at $Path."
    }
    return $item
}

function Publish-Build([string]$Bundle, [string]$Destination) {
    $parent = Split-Path -Parent $Destination
    New-Item -ItemType Directory -Path $parent -Force | Out-Null
    $suffix = [Guid]::NewGuid().ToString('N')
    $stage = Join-Path $parent ".stage-$suffix"
    $backup = Join-Path $parent ".backup-$suffix"
    try {
        Copy-Item -LiteralPath $Bundle -Destination $stage -Recurse
        if (Test-Path -LiteralPath $Destination) {
            if (-not $Force) { throw "Build destination already exists: $Destination" }
            $existing = Get-BuildDirectory $Destination $parent
            if (Test-BuildRunning $existing.FullName) { throw "Close DFSorter before replacing $Destination." }
            [IO.Directory]::Move($existing.FullName, $backup)
        }
        try {
            [IO.Directory]::Move($stage, $Destination)
        } catch {
            if (Test-Path -LiteralPath $backup) { [IO.Directory]::Move($backup, $Destination) }
            throw
        }
        if (Test-Path -LiteralPath $backup) {
            $previous = Get-BuildDirectory $backup $parent
            Remove-Item -LiteralPath $previous.FullName -Recurse -Force
        }
    } finally {
        if (Test-Path -LiteralPath $stage) {
            $temporary = Get-BuildDirectory $stage $parent
            Remove-Item -LiteralPath $temporary.FullName -Recurse -Force
        }
    }
}

function Remove-OldBuilds([string]$InstallRoot, [string]$Destination) {
    # Always retain the just-published build. Creation time orders the rest
    # without a launch or settings change altering the retention order.
    $oldBuilds = Get-ChildItem -LiteralPath $InstallRoot -Directory |
        Where-Object {
            $_.FullName -ne $Destination -and -not $_.LinkType -and
            $_.Name -cmatch '^v[0-9]+\.[0-9]+\.[0-9]+$' -and
            (Test-Path -LiteralPath (Join-Path $_.FullName 'live-build.json') -PathType Leaf) -and
            (Test-Path -LiteralPath (Join-Path $_.FullName 'DFSorter.exe') -PathType Leaf)
        } |
        Sort-Object CreationTimeUtc -Descending | Select-Object -Skip 2
    foreach ($build in $oldBuilds) {
        $candidate = Get-BuildDirectory $build.FullName $InstallRoot
        if (-not (Test-BuildRunning $candidate.FullName)) {
            Remove-Item -LiteralPath $candidate.FullName -Recurse -Force
        }
    }
}

$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$installRoot = 'D:\2. Library\.SYS\DFSorter'
$verification = $PSCmdlet.ParameterSetName -eq 'Verification'
if ($verification) {
    if (-not $NoShortcut) { throw 'Verification requires -NoShortcut.' }
    $revision = $Ref
    $label = 'verification'
    $destination = [IO.Path]::GetFullPath($OutDir, (Get-Location).ProviderPath)
} else {
    if ($Tag -cnotmatch '^v[0-9]+\.[0-9]+\.[0-9]+$') { throw 'Tag must have the form vX.Y.Z.' }
    $revision = "refs/tags/$Tag"
    $label = $Tag
    $destination = Join-Path $installRoot $Tag
}

$buildLock = [Threading.Mutex]::new($false, 'Local\DFSorter.LiveBuild')
$locked = $false
Push-Location -LiteralPath $root
try {
    try {
        $locked = $buildLock.WaitOne(0)
    } catch [Threading.AbandonedMutexException] {
        $locked = $true
    }
    if (-not $locked) { throw 'A DFSorter live build is already in progress.' }
    $commit = git rev-parse --verify --quiet --end-of-options "${revision}^{commit}"
    if ($LASTEXITCODE -ne 0) { throw "Git ref or tag not found: $revision." }
    $tagLock = git rev-parse --verify --quiet "${commit}:uv.lock"
    if ($LASTEXITCODE -ne 0) { throw "The selected ref has no uv.lock: $revision." }
    $checkoutLock = git hash-object -- uv.lock
    if ($LASTEXITCODE -ne 0) { throw 'Could not read the checkout uv.lock.' }
    if ($tagLock -ne $checkoutLock) {
        throw "The uv.lock at $revision differs from the checkout's uv.lock. Build with a matching environment."
    }
    git grep -F -q -e 'live-build.json' $commit -- src/dfsorter/app_paths.py
    if ($LASTEXITCODE -ne 0) { throw "The selected ref does not support live-build.json: $revision." }

    if (Test-Path -LiteralPath $destination) {
        if (-not $Force) { throw "Build destination already exists: $destination. Replacement requires -Force." }
        if (Test-BuildRunning $destination) { throw "Close DFSorter before replacing $destination." }
    }
    $shortCommit = git rev-parse --short $commit
    if ($LASTEXITCODE -ne 0) { throw 'Could not read the short git commit.' }
    $sitePackages = Join-Path $root '.venv/Lib/site-packages'
    $runtime = Join-Path $root 'runtime/mpv'
    if (-not (Test-Path -LiteralPath (Join-Path $runtime 'libmpv-2.dll') -PathType Leaf)) {
        throw 'Installed playback runtime missing. Run setup-playback.ps1 first.'
    }
    if ($root.Contains(',')) {
        # Qt's QLibraryInfo truncates the compiled plugin path at a comma.
        Set-Content -LiteralPath (Join-Path $root '.venv/Scripts/qt.conf') -Value "[Paths]`nPrefix=."
        foreach ($name in @('plugins', 'translations', 'qml')) {
            $link = Join-Path $sitePackages $name
            $target = Join-Path $sitePackages "PySide6/$name"
            if ((Test-Path -LiteralPath $target) -and -not (Test-Path -LiteralPath $link)) {
                New-Item -ItemType Junction -Path $link -Target $target | Out-Null
            }
        }
    }

    $buildRoot = Join-Path $root 'build/live'
    $source = Join-Path $buildRoot "src-$label"
    $dist = Join-Path $buildRoot 'dist'
    $work = Join-Path $buildRoot 'work'
    $spec = Join-Path $buildRoot 'spec'
    if (Test-Path -LiteralPath $source) { throw "Build worktree path already exists: $source." }
    try {
        git worktree add --detach $source $commit
        if ($LASTEXITCODE -ne 0) { throw "Could not create the build worktree at $source." }
        Push-Location -LiteralPath $source
        try {
            $releaseIcon = Join-Path $source 'resources/mascot/dfsorter.ico'
            & uv run --project $root --no-sync pyinstaller --noconfirm --clean --onedir --windowed `
                --name DFSorter --icon $releaseIcon --paths src --distpath $dist --workpath $work `
                --specpath $spec packaging/app_entry.py
            if ($LASTEXITCODE -ne 0) { throw 'Live app packaging failed.' }
        } finally {
            Pop-Location
        }
        $bundle = Join-Path $dist 'DFSorter'
        if (Test-Path -LiteralPath (Join-Path $source 'i18n/dfsorter_zh_CN.ts')) {
            . (Join-Path $PSScriptRoot 'translations.ps1')
            Copy-DFSorterTranslations -Source $source -EnvironmentRoot $root -Bundle $bundle
        }
        $plugins = Join-Path $bundle '_internal/PySide6/plugins'
        $mascot = Join-Path $bundle 'resources/mascot'
        $playback = Join-Path $bundle 'runtime/mpv'
        New-Item -ItemType Directory -Force -Path $plugins, $mascot, $playback | Out-Null
        Copy-Item -Path (Join-Path $sitePackages 'PySide6/plugins/*') -Destination $plugins -Recurse -Force
        foreach ($directory in @('icons', 'fonts', 'agent-skill')) {
            Copy-Item -LiteralPath (Join-Path $source "resources/$directory") `
                -Destination (Join-Path $bundle "resources/$directory") -Recurse
        }
        Copy-Item -LiteralPath $releaseIcon -Destination $mascot
        Copy-Item -LiteralPath (Join-Path $runtime 'libmpv-2.dll'), (Join-Path $runtime 'Copyright') -Destination $playback
        Copy-Item -Path (Join-Path $runtime 'LICENSE.*') -Destination $playback
        [ordered]@{
            root = $root
            tag = if ($verification) { $Ref } else { $Tag }
            commit = $shortCommit
            built = [DateTime]::UtcNow.ToString('o')
        } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $bundle 'live-build.json') -Encoding utf8NoBOM
    } finally {
        if (Test-Path -LiteralPath $source) {
            Get-BuildDirectory $source $buildRoot | Out-Null
            git worktree remove $source
            if ($LASTEXITCODE -ne 0) { throw "Could not remove the temporary build worktree at $source." }
        }
    }

    Publish-Build $bundle $destination
    if (-not $verification) {
        . (Join-Path $PSScriptRoot 'shortcut.ps1')
        $shortcutPath = Join-Path ([Environment]::GetFolderPath('Programs')) 'DFSuite\DFSorter.lnk'
        $executable = Join-Path $destination 'DFSorter.exe'
        Write-DFSorterShortcut -Path $shortcutPath -TargetPath $executable -WorkingDirectory $destination `
            -IconPath $executable -AppId 'DFSorter.Desktop'
        Remove-OldBuilds $installRoot $destination
    }
    Write-Output "Live build: $destination"
} finally {
    if ($locked) { $buildLock.ReleaseMutex() }
    $buildLock.Dispose()
    Pop-Location
}
