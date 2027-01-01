# Build the Windows tray + server bundle for zzoDrive.
#
# Run from the repository root in PowerShell (Windows 10/11):
#   .venv\Scripts\python.exe -m PyInstaller --clean --noconfirm zzodrive.spec
#   powershell -ExecutionPolicy Bypass -File packaging\windows\build_windows.ps1
#
# Output: dist\zzodrive\zzodrive.exe + dist\zzodrive\zzoDriveTray.exe
param(
    [string]$Python = ".venv\Scripts\python.exe"
)
$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
Set-Location $root

if (-not (Test-Path $Python)) { throw "Python not found: $Python" }
& $Python -m PyInstaller --clean --noconfirm zzodrive.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }

$csc = Join-Path $env:WINDIR "Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if (-not (Test-Path $csc)) { $csc = Join-Path $env:WINDIR "Microsoft.NET\Framework\v4.0.30319\csc.exe" }
if (-not (Test-Path $csc)) { throw "csc.exe (built-in .NET Framework compiler) not found" }

$out = Join-Path $root "dist\zzodrive\zzoDriveTray.exe"
& $csc /nologo /target:winexe /out:$out `
    /reference:System.Windows.Forms.dll /reference:System.Drawing.dll `
    (Join-Path $PSScriptRoot "ZZoDriveTray.cs")
if ($LASTEXITCODE -ne 0) { throw "csc failed" }
Write-Host "Built $out"
