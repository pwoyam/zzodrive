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


# ---------- caption edit sync ----------

def test_apply_caption_edit_updates_path(tmp_config):
    from zzodrive import index
    from types import SimpleNamespace

    index.add(msg_id=5, name="a.txt", size=10, remote_path="old/a.txt")
    msg = SimpleNamespace(id=5, document=object(), message="zzodrive:new/a.txt")
    assert sync_watcher._apply_caption_edit(msg) is True
    assert index.find(5)["remote_path"] == "new/a.txt"


def test_apply_caption_edit_ignores_unrelated(tmp_config):
    from zzodrive import index
    from types import SimpleNamespace

    index.add(msg_id=5, name="a.txt", size=10, remote_path="old/a.txt")
    # No zzodrive prefix
    msg = SimpleNamespace(id=5, document=object(), message="just a caption")
    assert sync_watcher._apply_caption_edit(msg) is False
    # Unknown message id
    assert sync_watcher._apply_caption_edit(
        SimpleNamespace(id=999, document=object(), message="zzodrive:x")
    ) is False
    # No document
    assert sync_watcher._apply_caption_edit(
        SimpleNamespace(id=5, document=None, message="zzodrive:x")
    ) is False
    assert index.find(5)["remote_path"] == "old/a.txt"


def test_apply_caption_edit_skips_chunked_entries(tmp_config):
    from zzodrive import index
    from types import SimpleNamespace

    index.add(
        msg_id=10, name="big.bin", size=100, remote_path="big.bin",
        chunks=[10, 11],
    )
    msg = SimpleNamespace(id=10, document=object(), message="zzodrive:big.bin.part001")
    assert sync_watcher._apply_caption_edit(msg) is False
    assert index.find(10)["remote_path"] == "big.bin"
