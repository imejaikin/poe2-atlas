# Atlas Desktop for Windows x64

Download **PoE2-Atlas-3.3.0-windows-x64.exe** and **SHA256SUMS.txt** from the [release](https://github.com/imejaikin/poe2-atlas/releases/tag/v3.3.0). Run `Get-FileHash .\PoE2-Atlas-3.3.0-windows-x64.exe` in PowerShell and compare the SHA-256 with the installer entry. This release is unsigned. Windows may show an unknown publisher warning.

Run the installer as your usual Windows user. It installs under `%LOCALAPPDATA%\PoE2 Atlas` by default and can fetch WebView2 if missing. The app includes Python and the built Lab interface. It does not install an MCP client or register a server.

1. Open **PoE2 Atlas** and select **Try the demo** to see a synthetic diagnosis. Close the Lab window to return to the launcher.
2. Select your saved Path of Building 2 XML (up to 8 MB) and **Check my build**. Save changes in PoB2 before reopening the check.
3. Expand the dependency list for local paths. For engine calculations, choose a trusted PoB2 directory and compatible graphics stub. PoB runs code from those paths. The engine, reference database and personal files are separate from the download. See [engine setup](../README.md#install-on-windows).
4. **RU** and **EN** switch the launcher and set the language for the next Lab session.

## Data and process lifecycle

The launcher remembers paths and language in `%APPDATA%\io.github.imejaikin.poe2atlas\desktop.json` after launch. Atlas data defaults to `%USERPROFILE%\.poe2-atlas`. You can override paths with `ATLAS_HOME`, `ATLAS_BUILD`, `ATLAS_POB` and `ATLAS_GRAPHICS`. Keep your data and XML outside the install directory.

Rust starts the embedded interpreter in isolated mode. The service binds an ephemeral IPv4 loopback port and exchanges a single-use startup ticket for an HttpOnly session cookie. The Lab window stays on that origin. Native commands are limited to the launcher. Closing the Lab stops its child process. A Windows Job Object also closes the process tree if the owner exits unexpectedly. No game client, clipboard listener or background service is required.

## Update or roll back

Close Atlas. Back up your XML, data folder and launcher settings before changing versions. Run the desired installer under the same Windows account. Check the build and journal before deleting the backup. To remove the app, use Windows **Installed apps**. Keep the data folder if you want to use it with the CLI.

3.3 is the first desktop release. The [Windows workflow](../.github/workflows/desktop.yml) packages a test-only 3.2.99 variant with a distinct backend version. On a fresh hosted runner it installs the release, installs that fixture, upgrades and rolls back. Each step checks the registered version, installed backend and a recommendation rendered by WebView2. It compares checksums for a synthetic XML, SQLite journal and settings after each transition. This exercises the installer with the same data schema. Future migrations need their own compatibility tests.

`desktop-timing.json` measures seconds from starting each silent installer through the first demo recommendation. It excludes download time and manual input. The limit is 120 seconds per step.

## Build from source

Use Windows x64, Python 3.13 x64, Node with npm, Rust MSVC with Windows build tools, WebView2 and Tauri CLI 2.10.0. From the repository root run

```powershell
npm --prefix web ci --ignore-scripts
npm --prefix web run build
python -B -X utf8 tools/desktop.py
Set-Location native/desktop
cargo build --release --locked
cargo test --release --locked
cargo tauri bundle --ci --bundles nsis
```

The runtime builder checks the embedded Python archive and pinned wheel hashes. The output is under `native/desktop/target/release/bundle/nsis`. For a quick local check run `target\release\atlas-desktop.exe --smoke-demo` from the crate directory and wait for exit code zero. The disposable installer test is restricted to GitHub-hosted Windows runners.
