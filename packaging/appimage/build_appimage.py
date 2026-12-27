#!/usr/bin/env python3
"""Build a Linux x86_64 AppImage from the PyInstaller onedir bundle.

Usage:
    python packaging/appimage/build_appimage.py [bundle_dir] [output.AppImage]

Defaults:
    bundle_dir = dist/zzodrive
    output     = zzodrive-linux-x64.AppImage

The script needs Python 3 and curl/urllib only. It downloads appimagetool on
first use, unpacks it without FUSE and creates the AppImage.
"""
import os
import platform
import shutil
import stat
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APPIMAGETOOL_URL = (
    "https://github.com/AppImage/appimagetool/releases/download/continuous/"
    "appimagetool-x86_64.AppImage"
)


def make_executable(path):
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def main():
    arch = platform.machine().lower()
    if arch not in ("x86_64", "amd64"):
        print(f"Skipping AppImage build: unsupported architecture {arch}")
        return 0

    bundle = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist" / "zzodrive"
    bundle = bundle.resolve()
    output = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "zzodrive-linux-x64.AppImage"
    output = output.resolve()

    if not (bundle / "zzodrive").is_file():
        print(f"error: PyInstaller bundle not found in {bundle}", file=sys.stderr)
        return 1

    build_dir = ROOT / "build" / "appimage"
    tool_dir = build_dir / "appimagetool"
    appdir = build_dir / "zzodrive.AppDir"

    if appdir.exists():
        shutil.rmtree(appdir)
    bin_dir = appdir / "usr" / "bin"
    bin_dir.mkdir(parents=True)
    shutil.copytree(bundle, bin_dir, dirs_exist_ok=True)

    shutil.copy2(ROOT / "packaging" / "appimage" / "AppRun", appdir / "AppRun")
    shutil.copy2(ROOT / "packaging" / "appimage" / "zzodrive.desktop", appdir / "zzodrive.desktop")
    shutil.copy2(
        ROOT / "zzodrive" / "web" / "static" / "images" / "icon-512.png",
        appdir / "zzodrive.png",
    )
    (appdir / ".DirIcon").symlink_to("zzodrive.png")
    make_executable(appdir / "AppRun")
    make_executable(bin_dir / "zzodrive")

    tool_image = build_dir / "appimagetool-x86_64.AppImage"
    if not tool_image.is_file():
        build_dir.mkdir(parents=True, exist_ok=True)
        print(f"Downloading appimagetool from {APPIMAGETOOL_URL}")
        with urllib.request.urlopen(APPIMAGETOOL_URL) as response, open(tool_image, "wb") as fh:
            shutil.copyfileobj(response, fh)
    make_executable(tool_image)

    if tool_dir.exists():
        shutil.rmtree(tool_dir)
    tool_dir.mkdir(parents=True)
    subprocess.run([str(tool_image), "--appimage-extract"], cwd=tool_dir, check=True)
    tool = tool_dir / "squashfs-root" / "AppRun"

    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        output.unlink()
    env = dict(os.environ, ARCH="x86_64")
    subprocess.run(
        [str(tool), "--no-appstream", str(appdir), str(output)],
        cwd=build_dir,
        env=env,
        check=True,
    )
    make_executable(output)
    zsync = output.with_name(output.name + ".zsync")
    if zsync.exists():
        zsync.unlink()

    size_mib = output.stat().st_size / (1024 * 1024)
    print(f"AppImage created: {output} ({size_mib:.1f} MiB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
