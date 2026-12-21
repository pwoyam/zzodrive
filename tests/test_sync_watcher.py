"""Tests for zzodrive.sync_watcher._extract_file_info."""
from types import SimpleNamespace

from zzodrive import sync_watcher


def _make_msg(msg_id, file_name, caption=None, size=100):
    attr = SimpleNamespace(file_name=file_name)
    doc = SimpleNamespace(size=size, attributes=[attr])
    return SimpleNamespace(
        id=msg_id,
        document=doc,
        message=caption or "",
        date=None,
    )


def test_extract_regular():
    msg = _make_msg(1, "photo.jpg")
    info = sync_watcher._extract_file_info(msg)
    assert info is not None
    assert info["name"] == "photo.jpg"
    assert info["remote_path"] == "photo.jpg"
    assert info["msg_id"] == 1


def test_extract_chunk_skipped():
    msg = _make_msg(1, "movie.mp4.part001")
    info = sync_watcher._extract_file_info(msg)
    assert info is None


def test_extract_chunk_skipped_high_part():
    msg = _make_msg(1, "movie.mp4.part999")
    info = sync_watcher._extract_file_info(msg)
    assert info is None


def test_extract_caption_remote_path():
    msg = _make_msg(1, "photo.jpg", caption="zzodrive:folder/sub/photo.jpg")
    info = sync_watcher._extract_file_info(msg)
    assert info is not None
    assert info["remote_path"] == "folder/sub/photo.jpg"


def test_extract_not_part():
    msg = _make_msg(1, "notes.part.txt")
    info = sync_watcher._extract_file_info(msg)
    assert info is not None
    assert info["name"] == "notes.part.txt"


def test_extract_not_part_with_digits_and_ext():
    """A real file named `file.part001.txt` must NOT be treated as a chunk."""
    msg = _make_msg(1, "report.part001.txt")
    info = sync_watcher._extract_file_info(msg)
    assert info is not None
    assert info["name"] == "report.part001.txt"
