# zzoDrive for Windows (system tray + auto-mount)

`zzoDriveTray.exe` is a small native WinForms tray wrapper (built with the
`.NET Framework csc.exe` that ships with Windows — no extra toolchain).

## Build

```powershell
.venv\Scripts\python.exe -m pip install pyinstaller
powershell -ExecutionPolicy Bypass -File packaging\windows\build_windows.ps1
```

This produces `dist\zzodrive\zzodrive.exe` (PyInstaller server) and
`dist\zzodrive\zzoDriveTray.exe` next to it. Zip the `dist\zzodrive` folder and
run `zzoDriveTray.exe`.

## What the tray does

- Starts the bundled server (`zzodrive.exe --port 8765 --no-browser`) if none is
  already running on `127.0.0.1:8765`, or attaches to an existing one.
- **Auto-mount on start** (on by default, stored in `HKCU\Software\ZZoDrive`):
  mounts `http://127.0.0.1:8765/dav/` as `Z:` via `net use` / Explorer.
- Menu: Open dashboard, Copy URL, Copy WebDAV URL, Mount drive, Auto-mount
  toggle, Start with Windows (Startup-folder shortcut), Restart server, Quit.
- Closing the window/terminating the tray stops a server it started itself.

Fetch the `.exe` server binary from a build on Windows; the tray source is a
single file (`ZZoDriveTray.cs`) that is easy to audit.
