"""Tests for the AppImage update metadata in packaging/appimage."""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DESKTOP_TEMPLATE = ROOT / "packaging" / "appimage" / "zzodrive.desktop"
BUILD_SCRIPT = ROOT / "packaging" / "appimage" / "build_appimage.py"


def _load_build_module():
    spec = importlib.util.spec_from_file_location("build_appimage", BUILD_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def build_module():
    return _load_build_module()


@pytest.fixture(scope="module")
def desktop_template():
    return DESKTOP_TEMPLATE.read_text(encoding="utf-8")


def _desktop_values(desktop):
    values = {}
    for line in desktop.splitlines():
        if "=" in line and not line.startswith("["):
            key, _, value = line.partition("=")
            values[key.strip()] = value.strip()
    return values


def test_desktop_template_has_required_update_metadata(desktop_template):
    values = _desktop_values(desktop_template)
    assert values["X-AppImage-Homepage"] == "https://github.com/pwoyam/zzodrive"
    assert values["X-AppImage-Name"] == "@APPIMAGE_NAME@"
    assert values["X-AppImage-Version"] == "@APPIMAGE_VERSION@"
    assert values["X-AppImage-Arch"] == "@APPIMAGE_ARCH@"
    assert values["X-AppImage-UpdateURL"] == "https://github.com/pwoyam/zzodrive"


def test_desktop_template_version_is_not_hardcoded(desktop_template):
    assert "@APPIMAGE_VERSION@" in desktop_template
    assert "2.0.0" not in desktop_template
    assert "3.0.0" not in desktop_template


def test_render_desktop_uses_dynamic_version(build_module, desktop_template):
    rendered = build_module.render_desktop(desktop_template, version="9.8.7")
    values = _desktop_values(rendered)
    assert values["X-AppImage-Version"] == "9.8.7"
    assert values["X-AppImage-Name"] == "zzoDrive"
    assert values["X-AppImage-Arch"] == "x86_64"
    assert "@" not in rendered

    rendered_again = build_module.render_desktop(desktop_template, version="3.0.0")
    assert _desktop_values(rendered_again)["X-AppImage-Version"] == "3.0.0"


def test_render_desktop_rejects_unknown_placeholder(build_module, desktop_template):
    broken = desktop_template + "X-AppImage-Test=@UNKNOWN_VALUE@\n"
    with pytest.raises(ValueError):
        build_module.render_desktop(broken, version="1.0.0")


def test_render_desktop_requires_version(build_module, desktop_template):
    with pytest.raises(ValueError):
        build_module.render_desktop(desktop_template, version="")


def test_update_info_matches_release_file(build_module):
    info = build_module.update_info_for("zzodrive-linux-x64.AppImage")
    assert info == (
        "gh-releases-zsync|pwoyam|zzodrive|latest|"
        "zzodrive-linux-x64.AppImage.zsync"
    )


def test_appimagetool_command_embeds_update_info(build_module, tmp_path):
    cmd = build_module.appimagetool_command(
        "/tmp/appimagetool",
        tmp_path / "AppDir",
        tmp_path / "zzodrive-linux-x64.AppImage",
        "gh-releases-zsync|pwoyam|zzodrive|latest|zzodrive-linux-x64.AppImage.zsync",
    )
    assert cmd[0] == "/tmp/appimagetool"
    assert "--no-appstream" in cmd
    assert "-u" in cmd
    index = cmd.index("-u")
    assert cmd[index + 1] == (
        "gh-releases-zsync|pwoyam|zzodrive|latest|"
        "zzodrive-linux-x64.AppImage.zsync"
    )
    assert cmd[-2].endswith("AppDir")
    assert cmd[-1].endswith("zzodrive-linux-x64.AppImage")


def test_detect_version_reads_pyproject(tmp_path, build_module):
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "zzodrive"\nversion = "4.2.1"\n', encoding="utf-8"
    )
    assert build_module.detect_version(env={}, repo_root=tmp_path) == "4.2.1"


def test_detect_version_prefers_tag_over_pyproject(tmp_path, build_module):
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "zzodrive"\nversion = "4.2.1"\n', encoding="utf-8"
    )
    env = {"GITHUB_REF_TYPE": "tag", "GITHUB_REF_NAME": "v5.0.0"}
    assert build_module.detect_version(env=env, repo_root=tmp_path) == "5.0.0"

    env = {"GITHUB_REF": "refs/tags/v5.1.0"}
    assert build_module.detect_version(env=env, repo_root=tmp_path) == "5.1.0"


def test_detect_version_ignores_branch_ref(tmp_path, build_module):
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "zzodrive"\nversion = "4.2.1"\n', encoding="utf-8"
    )
    env = {"GITHUB_REF_TYPE": "branch", "GITHUB_REF_NAME": "main",
           "GITHUB_REF": "refs/heads/main"}
    assert build_module.detect_version(env=env, repo_root=tmp_path) == "4.2.1"


def test_detect_version_env_override(tmp_path, build_module):
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "zzodrive"\nversion = "4.2.1"\n', encoding="utf-8"
    )
    env = {
        "ZZODRIVE_VERSION": "v6.0.0",
        "GITHUB_REF_TYPE": "tag",
        "GITHUB_REF_NAME": "v5.0.0",
    }
    assert build_module.detect_version(env=env, repo_root=tmp_path) == "6.0.0"


def test_repo_pyproject_version_is_detected(build_module):
    version = build_module.detect_version(env={}, repo_root=ROOT)
    assert version
    assert not version.startswith("v")


def test_collect_zsync_moves_file_next_to_appimage(build_module, tmp_path):
    out_dir = tmp_path / "out"
    build_dir = tmp_path / "build"
    out_dir.mkdir()
    build_dir.mkdir()
    output = out_dir / "zzodrive-linux-x64.AppImage"
    output.write_bytes(b"appimage")
    generated = build_dir / "zzodrive-linux-x64.AppImage.zsync"
    generated.write_text("zsync header", encoding="utf-8")

    zsync = build_module.collect_zsync(output, build_dir)
    assert zsync == out_dir / "zzodrive-linux-x64.AppImage.zsync"
    assert zsync.is_file()
    assert not generated.exists()


def test_collect_zsync_returns_none_when_missing(build_module, tmp_path):
    output = tmp_path / "zzodrive-linux-x64.AppImage"
    output.write_bytes(b"appimage")
    assert build_module.collect_zsync(output, tmp_path) is None
