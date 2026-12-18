# Windows release process

The [README](../README.md#install) covers installation. This file covers release preparation.

## Build

The Windows release workflow runs `packaging/build-release.ps1` with `uv`, the pinned Inno Setup compiler and the pinned Simplified Chinese installer messages. The script installs Python 3.13 and locked build dependencies, verifies the pinned libmpv and FFmpeg archives, and builds the application and updater. It writes `build/DFSorter-Windows-x64.zip` and packages the same payload into `build/DFSorter-Windows-x64-Setup.exe`. See the [packaging README](../packaging/README.md) for the build arguments.

The release build includes `configs/shipped/*.yaml` as game defaults and always includes `configs/tips/*.yaml` as tip defaults. The shipped game files are maintained separately from editable preferences in `configs/games/`. Copy selected changes to `configs/shipped/` when they are ready for release. The payload bundles `runtime/mpv/`, FFmpeg and ffprobe, Qt plugins, icons, and third-party license files. The bundle's `release.json` lists hashes for the files verified by the updater. The updater replaces packaged files after DFSorter exits. `data/`, `configs/`, `cache/`, and `backups/` stay in the application folder through updates and uninstall.

## Inspect a build

Run `gh workflow run release-windows.yml --ref main` with the `tag` input blank to build the selected ref. The workflow silently installs and uninstalls DFSorter, verifying the executable, release manifest, Apps & Features version, Start menu shortcut and retention of a file in `data/`. The `dfsorter-windows-x64` Actions artifact contains the ZIP and Setup.exe for inspection. A blank input produces the artifact without creating a GitHub Release.

## Publish

1. Finish and commit all features, fixes, tests, specifications, documentation, and release workflow changes separately from the version preparation commit.
2. Inspect the packages from an untagged run. Launch `DFSorter.exe`, inspect media, play a clip, and exercise Share using the bundled tools. Then update the version in `pyproject.toml` and run `uv lock`.
3. Commit only `pyproject.toml` and `uv.lock` as `Prepare vX.Y.Z release`. Verify that the commit changes only those two files, then push a matching `vX.Y.Z` tag pointing at that commit. The Windows release workflow builds and verifies the packages from the tagged commit and attaches `DFSorter-vX.Y.Z-Windows-x64.zip` and `DFSorter-vX.Y.Z-Windows-x64-Setup.exe` to a draft GitHub Release. The in-app update check uses the ZIP from the latest stable published release.

If the tagged workflow fails, fix the build and create a new version tag.

## Update behavior

Both installed and portable copies check GitHub once after startup and when **Settings → Check for updates…** is chosen. The download dialog shows percentage and downloaded/total MB when the size is available, or downloaded MB with an animated bar otherwise. It verifies the release asset's SHA-256 digest during download and again in the updater. The updater verifies the package manifest, waits for the app process to exit, copies `data/` and `configs/` to `backups/updates/`, and replaces packaged files. If the Apps & Features entry points to the updated folder, the updater refreshes its displayed version before launching the new EXE. Failed replacement rolls back the packaged files. Locally edited game definitions stay active; changed defaults are copied to `configs/default-updates/` for review.

**Settings → General → Updates → Download source** selects **gh-proxy.org** (default) or **GitHub (direct)**. The selection is saved in `data/settings.yaml` and applies to subsequent downloads. The mirror URL is `https://gh-proxy.org/` followed by the complete GitHub asset URL, for example `https://gh-proxy.org/https://github.com/DysonFabienSun/dfsorter/releases/download/v1.1.2/DFSorter-v1.1.2-Windows-x64.zip`. Version checks still use GitHub directly, and all downloaded ZIPs must match GitHub's SHA-256 digest. The dropdown has no custom URL field.

If downloading fails, the dialog provides a manual download link and the installation folder. Save the ZIP directly beside `DFSorter.exe`, keeping the exact release filename (`DFSorter-vX.Y.Z-Windows-x64.zip`), then run **Check for updates…** again. After a successful version check, both manual and startup checks detect that ZIP and offer verification and installation without downloading again. The local ZIP remains in place. Offline checks and renamed ZIPs are not supported; a failed checksum blocks installation.
