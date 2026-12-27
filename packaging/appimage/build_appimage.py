#!/usr/bin/env python3
"""Build a Linux x86_64 AppImage from the PyInstaller onedir bundle.

Usage:
    python packaging/appimage/build_appimage.py [bundle_dir] [output.AppImage]
        [--version VERSION] [--update-info UPDATE_INFO]

Defaults:
    bundle_dir = dist/zzodrive
    output     = zzodrive-linux-x64.AppImage

The script needs Python 3 and curl/urllib only. It downloads appimagetool on
first use, unpacks it without FUSE and creates the AppImage.

Update metadata:
    * The desktop entry is rendered from packaging/appimage/zzodrive.desktop.
      X-AppImage-Version comes from (in order) --version, $ZZODRIVE_VERSION,
      the git tag being built ($GITHUB_REF_TYPE=tag + $GITHUB_REF_NAME or
      $GITHUB_REF=refs/tags/...), or [project].version in pyproject.toml.
    * appimagetool receives -u with gh-releases-zsync update information,
      which embeds .upd_info and generates <output>.AppImage.zsync next to
      the AppImage (appimagetool bundles zsyncmake).
"""
import argparse
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APPIMAGE_NAME = "zzoDrive"
APPIMAGE_ARCH = "x86_64"
GITHUB_OWNER = "pwoyam"
GITHUB_REPO = "zzodrive"
APPIMAGETOOL_URL = (
    "https://github.com/AppImage/appimagetool/releases/download/continuous/"
    "appimagetool-x86_64.AppImage"
)
PLACEHOLDER_RE = re.compile(r"@[A-Z0-9_]+@")


def make_executable(path):
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def normalize_version(value):
    """Strip whitespace and a leading 'v' from a release tag such as v3.0.0."""
    value = (value or "").strip()
    if len(value) > 1 and value[0] in ("v", "V") and value[1].isdigit():
        value = value[1:]
    return value


def version_from_pyproject(path=ROOT / "pyproject.toml"):
    """Read [project].version from pyproject.toml."""
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    try:
        import tomllib
    except ModuleNotFoundError:  # Python < 3.11
        tomllib = None
    if tomllib is not None:
        data = tomllib.loads(text)
        version = str(data.get("project", {}).get("version", "")).strip()
        if version:
            return version
        raise ValueError(f"project.version not found in {path}")

    in_project = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("["):
            in_project = stripped == "[project]"
            continue
        if in_project:
            match = re.match(r'version\s*=\s*["\']([^"\']+)["\']', stripped)
            if match:
                return match.group(1).strip()
    raise ValueError(f"project.version not found in {path}")


def detect_version(env=None, repo_root=ROOT):
    """Resolve the version to embed in the AppImage metadata at build time.

    Precedence:
    1. ZZODRIVE_VERSION environment variable (explicit override)
    2. The git tag being built ($GITHUB_REF_TYPE=tag + $GITHUB_REF_NAME, or
       $GITHUB_REF=refs/tags/...)
    3. [project].version in pyproject.toml
    """
    env = os.environ if env is None else env
    override = normalize_version(env.get("ZZODRIVE_VERSION"))
    if override:
        return override

    tag = ""
    if env.get("GITHUB_REF_TYPE", "").lower() == "tag":
        tag = normalize_version(env.get("GITHUB_REF_NAME"))
    if not tag:
        ref = env.get("GITHUB_REF", "")
        if ref.startswith("refs/tags/"):
            tag = normalize_version(ref[len("refs/tags/"):])
    if tag:
        return tag

    return normalize_version(
        version_from_pyproject(Path(repo_root) / "pyproject.toml")
    )


def update_info_for(appimage_filename):
    """Build the gh-releases-zsync update information string for a filename."""
    return (
        f"gh-releases-zsync|{GITHUB_OWNER}|{GITHUB_REPO}|latest|"
        f"{appimage_filename}.zsync"
    )


def render_desktop(template, *, version, arch=APPIMAGE_ARCH, appimage_name=APPIMAGE_NAME):
    """Fill the AppImage metadata placeholders in the desktop entry template."""
    if not version:
        raise ValueError("version must not be empty")
    rendered = template
    values = {
        "@APPIMAGE_NAME@": appimage_name,
        "@APPIMAGE_VERSION@": version,
        "@APPIMAGE_ARCH@": arch,
    }
    for placeholder, value in values.items():
        rendered = rendered.replace(placeholder, value)
    leftover = sorted(set(PLACEHOLDER_RE.findall(rendered)))
    if leftover:
        raise ValueError(
            "Unresolved placeholder(s) in desktop entry template: "
            + ", ".join(leftover)
        )
    return rendered


def collect_zsync(output, build_dir):
    """Return the generated .zsync next to the AppImage.

    appimagetool runs zsyncmake in its working directory, so the .zsync file
    can appear either next to the destination or in the build directory.
    Move it next to the AppImage in the latter case.
    """
    target = output.with_name(output.name + ".zsync")
    candidates = [target, build_dir / target.name]
    for candidate in candidates:
        if candidate.is_file() and candidate.stat().st_size > 0:
            if candidate != target:
                if target.exists():
                    target.unlink()
                shutil.move(str(candidate), str(target))
            return target
    return None


def appimagetool_command(tool, appdir, output, update_info):
    """Build the appimagetool command line, embedding update information."""
    return [
        str(tool),
        "--no-appstream",
        "-u",
        update_info,
        str(appdir),
        str(output),
    ]


def build_parser():
    parser = argparse.ArgumentParser(
        description="Build a Linux x86_64 AppImage from the PyInstaller onedir bundle."
    )
    parser.add_argument(
        "bundle",
        nargs="?",
        default=str(ROOT / "dist" / "zzodrive"),
        help="PyInstaller onedir bundle directory (default: dist/zzodrive)",
    )
    parser.add_argument(
        "output",
        nargs="?",
        default=str(ROOT / "zzodrive-linux-x64.AppImage"),
        help="Output AppImage path (default: zzodrive-linux-x64.AppImage)",
    )
    parser.add_argument(
        "--version",
        default=None,
        help="Value for X-AppImage-Version (default: auto-detected from git tag or pyproject.toml)",
    )
    parser.add_argument(
        "--update-info",
        default=None,
        help="Update information passed to appimagetool -u (default: gh-releases-zsync for this output file)",
    )
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)

    arch = platform.machine().lower()
    if arch not in ("x86_64", "amd64"):
        print(f"Skipping AppImage build: unsupported architecture {arch}")
        return 0

    bundle = Path(args.bundle).resolve()
    output = Path(args.output).resolve()

    if not (bundle / "zzodrive").is_file():
        print(f"error: PyInstaller bundle not found in {bundle}", file=sys.stderr)
        return 1

    version = normalize_version(args.version) if args.version else detect_version()
    if not version:
        print("error: could not determine the application version", file=sys.stderr)
        return 1
    update_info = args.update_info or update_info_for(output.name)

    build_dir = ROOT / "build" / "appimage"
    tool_dir = build_dir / "appimagetool"
    appdir = build_dir / "zzodrive.AppDir"

    if appdir.exists():
        shutil.rmtree(appdir)
    bin_dir = appdir / "usr" / "bin"
    bin_dir.mkdir(parents=True)
    shutil.copytree(bundle, bin_dir, dirs_exist_ok=True)

    shutil.copy2(ROOT / "packaging" / "appimage" / "AppRun", appdir / "AppRun")
    template = (ROOT / "packaging" / "appimage" / "zzodrive.desktop").read_text(
        encoding="utf-8"
    )
    desktop = render_desktop(template, version=version, arch=APPIMAGE_ARCH)
    (appdir / "zzodrive.desktop").write_text(desktop, encoding="utf-8")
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
    zsync_name = output.name + ".zsync"
    for stale in (output, output.with_name(zsync_name), build_dir / zsync_name):
        if stale.exists():
            stale.unlink()
    env = dict(os.environ, ARCH=APPIMAGE_ARCH)
    subprocess.run(
        appimagetool_command(tool, appdir, output, update_info),
        cwd=build_dir,
        env=env,
        check=True,
    )
    make_executable(output)
    if not output.is_file() or output.stat().st_size == 0:
        print(f"error: appimagetool did not create {output}", file=sys.stderr)
        return 1
    zsync = collect_zsync(output, build_dir)
    if zsync is None:
        print(
            f"error: appimagetool did not generate {zsync_name}; "
            "zsyncmake is required for delta updates",
            file=sys.stderr,
        )
        return 1

    size_mib = output.stat().st_size / (1024 * 1024)
    print(f"AppImage created: {output} ({size_mib:.1f} MiB)")
    print(f"X-AppImage-Version: {version}")
    print(f"Update information: {update_info}")
    print(f"Zsync created: {zsync} ({zsync.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
