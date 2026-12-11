$ErrorActionPreference = 'Stop'
if (-not $IsWindows) { throw 'Windows is required for the dev build.' }

function Assert-CleanCheckout {
    $changes = git status --porcelain
    if ($LASTEXITCODE -ne 0) { throw 'Could not read git status.' }
    if ($changes) { throw 'Dev builds require a clean checkout. Commit uncommitted changes before building.' }
}

function Test-BuildRunning([string]$directory) {
    $executable = Join-Path $directory 'DFSorter.exe'
    foreach ($process in Get-CimInstance Win32_Process -Filter "Name = 'DFSorter.exe'") {
        # An inaccessible executable path cannot be ruled out.
        if (-not $process.ExecutablePath -or $process.ExecutablePath -eq $executable) {
            return $true
        }
    }
    return $false
}

function Assert-BuildStopped([string]$directory) {
    if (Test-BuildRunning $directory) { throw "Close DFSorter before replacing $directory." }
}

function Remove-BuildDirectory([string]$directory) {
    $item = Get-Item -LiteralPath $directory -Force
    if (-not $item.PSIsContainer -or $item.LinkType -or $item.Parent.FullName -ne $installRoot) {
        throw "Refusing to remove a path outside the dev build directory: $directory"
    }
    Remove-Item -LiteralPath $item.FullName -Recurse -Force
}

$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$installRoot = 'D:\2. Library\.SYS\DFSorter'
Push-Location -LiteralPath $root
$buildLock = [Threading.Mutex]::new($false, 'Local\DFSorter.DevBuild')
$locked = $false
try {
    try {
        $locked = $buildLock.WaitOne(0)
    } catch [Threading.AbandonedMutexException] {
        $locked = $true
    }
    if (-not $locked) { throw 'A DFSorter dev build is already in progress.' }
    Assert-CleanCheckout
    $head = git rev-parse HEAD
    if ($LASTEXITCODE -ne 0) { throw 'Could not read the git commit.' }
    $commit = git rev-parse --short $head
    if ($LASTEXITCODE -ne 0 -or $commit -notmatch '^[0-9a-f]+$') { throw 'Could not read the short git commit.' }
    $versionMatch = Select-String -LiteralPath 'pyproject.toml' -Pattern '^version = "([0-9]+\.[0-9]+\.[0-9]+)"$' |
        Select-Object -First 1
    if (-not $versionMatch) { throw 'Project version not found.' }
    $version = $versionMatch.Matches[0].Groups[1].Value
    $destination = Join-Path $installRoot "$version+$commit"
    if (Test-Path -LiteralPath $destination) { Assert-BuildStopped $destination }

    $sitePackages = Join-Path $root '.venv/Lib/site-packages'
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

    $dist = Join-Path $root 'build/dev/dist'
    $work = Join-Path $root 'build/dev/work'
    $spec = Join-Path $root 'build/dev/spec'
    & uv run --no-sync pyinstaller --noconfirm --clean --onedir --windowed --name DFSorter --icon (Join-Path $root 'resources/mascot/dfsorter-dev.ico') --paths src --distpath $dist --workpath $work --specpath $spec packaging/app_entry.py
    if ($LASTEXITCODE -ne 0) { throw 'Dev app packaging failed.' }
    $bundle = Join-Path $dist 'DFSorter'
    $plugins = Join-Path $bundle '_internal/PySide6/plugins'
    New-Item -ItemType Directory -Force -Path $plugins | Out-Null
    Copy-Item -Path (Join-Path $sitePackages 'PySide6/plugins/*') -Destination $plugins -Recurse -Force
    [ordered]@{
        root = $root
        version = $version
        commit = $commit
        built = [DateTime]::UtcNow.ToString('o')
    } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $bundle 'dev-build.json') -Encoding utf8NoBOM

    Assert-CleanCheckout
    if ((git rev-parse HEAD) -ne $head) { throw 'The checkout commit changed during packaging.' }
    New-Item -ItemType Directory -Path $installRoot -Force | Out-Null
    $suffix = [Guid]::NewGuid().ToString('N')
    $stage = Join-Path $installRoot ".stage-$suffix"
    $backup = Join-Path $installRoot ".backup-$suffix"
    try {
        Copy-Item -LiteralPath $bundle -Destination $stage -Recurse
        if (Test-Path -LiteralPath $destination) {
            Assert-BuildStopped $destination
            $existing = Get-Item -LiteralPath $destination -Force
            if (-not $existing.PSIsContainer -or $existing.LinkType) {
                throw "The build destination is not a regular directory: $destination"
            }
            [IO.Directory]::Move($destination, $backup)
        }
        try {
            [IO.Directory]::Move($stage, $destination)
        } catch {
            if (Test-Path -LiteralPath $backup) { [IO.Directory]::Move($backup, $destination) }
            throw
        }
        if (Test-Path -LiteralPath $backup) { Remove-BuildDirectory $backup }
    } finally {
        if (Test-Path -LiteralPath $stage) { Remove-BuildDirectory $stage }
    }
    Write-Output "Dev build: $destination"
} finally {
    if ($locked) { $buildLock.ReleaseMutex() }
    $buildLock.Dispose()
    Pop-Location
}
