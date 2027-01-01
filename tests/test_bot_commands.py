"""Tests for the Telegram bot folder browser helpers."""
from zzodrive import bot_commands, folders, index


def _seed(tmp_config):
    index.add(msg_id=1, name="a.txt", size=100, remote_path="docs/a.txt")
    index.add(msg_id=2, name="b.txt", size=200, remote_path="docs/sub/b.txt")
    index.add(msg_id=3, name="c.bin", size=300, remote_path="media/c.bin")
    folders.add_empty("empty/folder")


def test_folder_token_roundtrip(tmp_config):
    files = index.all_files()
    for path in folders.all_folders([f["remote_path"] for f in files]):
        token = bot_commands._folder_token(path)
        assert len(token) <= 12
        assert bot_commands._resolve_folder(token, files) == path
    assert bot_commands._folder_token("") == "root"
    assert bot_commands._resolve_folder("root", files) == ""
    assert bot_commands._resolve_folder("doesnotexist", files) is None


def test_root_view_has_top_level_folders_and_files(tmp_config):
    _seed(tmp_config)
    text, rows = bot_commands._browser_view("", index.all_files())
    assert "zzoDrive" in text
    assert "docs" in text and "media" in text and "empty" in text
    labels = [label for row in rows for label, _ in row]
    assert any("docs" in l for l in labels)
    assert any("media" in l for l in labels)
    # Callback data must fit Telegram's 64-byte limit.
    for row in rows:
        for _, data in row:
            assert len(data.encode("utf-8")) <= 64


def test_folder_view_lists_children_and_navigation(tmp_config):
    _seed(tmp_config)
    text, rows = bot_commands._browser_view("docs", index.all_files())
    assert "docs" in text
    labels = [label for row in rows for label, _ in row]
    assert any("sub" in l for l in labels)  # child folder
    assert any("a.txt" in l for l in labels)  # direct file
    assert not any("b.txt" in l for l in labels)  # nested file not direct
    assert any("ریشه" in l for l in labels)
    assert any("بالا" in l for l in labels)


def test_empty_folder_view(tmp_config):
    _seed(tmp_config)
    text, rows = bot_commands._browser_view("docs/sub", index.all_files())
    labels = [label for row in rows for label, _ in row]
    assert any("b.txt" in l for l in labels)
    text2, _ = bot_commands._browser_view("empty/folder", index.all_files())
    assert "خالی" in text2


def test_file_button_uses_msg_id(tmp_config):
    _seed(tmp_config)
    _, rows = bot_commands._browser_view("media", index.all_files())
    file_buttons = [data for row in rows for _, data in row if data.startswith("zz:f:")]
    assert file_buttons == ["zz:f:3"]
