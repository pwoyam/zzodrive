"""Tests for zzodrive.index — SQLite index operations."""
from zzodrive import index


def test_add_and_find(tmp_config):
    index.add(msg_id=1, name="a.txt", size=100, remote_path="folder/a.txt")
    row = index.find(1)
    assert row is not None
    assert row["name"] == "a.txt"
    assert row["size"] == 100
    assert row["remote_path"] == "folder/a.txt"
    assert row["encrypted"] is False


def test_add_with_chunks(tmp_config):
    index.add(
        msg_id=42, name="big.bin", size=5000, remote_path="big.bin",
        chunks=[42, 43, 44], original_size=5000,
    )
    row = index.find(42)
    assert row["chunks"] == [42, 43, 44]


def test_update_remote_path(tmp_config):
    index.add(msg_id=1, name="a.txt", size=10, remote_path="old/a.txt")
    index.update_remote_path(1, "new/a.txt")
    row = index.find(1)
    assert row["remote_path"] == "new/a.txt"


def test_clear(tmp_config):
    index.add(msg_id=1, name="a.txt", size=10)
    index.add(msg_id=2, name="b.txt", size=20)
    assert index.stats()["count"] == 2
    index.clear()
    assert index.stats()["count"] == 0


def test_remove(tmp_config):
    index.add(msg_id=1, name="a.txt", size=10)
    index.remove(1)
    assert index.find(1) is None


def test_search(tmp_config):
    index.add(msg_id=1, name="report.pdf", size=100)
    index.add(msg_id=2, name="photo.jpg", size=200)
    index.add(msg_id=3, name="report2.pdf", size=300)
    hits = index.search("report")
    assert len(hits) == 2
    assert all("report" in h["name"] for h in hits)


def test_files_in_prefix(tmp_config):
    index.add(msg_id=1, name="a.txt", size=10, remote_path="work/a.txt")
    index.add(msg_id=2, name="b.txt", size=10, remote_path="work/b.txt")
    index.add(msg_id=3, name="c.txt", size=10, remote_path="home/c.txt")
    in_work = index.files_in_prefix("work")
    assert len(in_work) == 2
    assert {r["name"] for r in in_work} == {"a.txt", "b.txt"}


def test_stats_encrypted(tmp_config):
    index.add(msg_id=1, name="a.txt", size=10, encrypted=True)
    index.add(msg_id=2, name="b.txt", size=20, encrypted=False)
    s = index.stats()
    assert s["count"] == 2
    assert s["encrypted"] == 1
    assert s["total_size"] == 30
