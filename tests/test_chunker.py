"""Tests for zzodrive.chunker — split/merge/naming."""
from zzodrive import chunker


def test_is_chunk_name():
    assert chunker.is_chunk_name("file.mp4.part001") is True
    assert chunker.is_chunk_name("file.mp4.part999") is True
    assert chunker.is_chunk_name("file.mp4.part") is False
    assert chunker.is_chunk_name("file.mp4") is False
    assert chunker.is_chunk_name("file.part001.txt") is False
    assert chunker.is_chunk_name("part001") is False


def test_original_name():
    assert chunker.original_name("file.mp4.part001") == "file.mp4"
    assert chunker.original_name("a.b.c.part007") == "a.b.c"


def test_small_file_no_split(tmp_path, monkeypatch):
    monkeypatch.setattr(chunker, "CHUNK_SIZE", 1024)
    f = tmp_path / "small.bin"
    f.write_bytes(b"x" * 500)
    result = chunker.split_file(f)
    assert result == [f]


def test_large_file_splits(tmp_path, monkeypatch):
    monkeypatch.setattr(chunker, "CHUNK_SIZE", 10)
    f = tmp_path / "big.bin"
    f.write_bytes(b"0123456789ABCDEFGHIJ")
    out_dir = tmp_path / "chunks"
    chunks = chunker.split_file(f, output_dir=out_dir)
    assert len(chunks) == 2
    assert chunks[0].name == "big.bin.part001"
    assert chunks[1].name == "big.bin.part002"
    assert chunks[0].read_bytes() == b"0123456789"
    assert chunks[1].read_bytes() == b"ABCDEFGHIJ"


def test_merge_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(chunker, "CHUNK_SIZE", 10)
    original = b"0123456789" * 5
    src = tmp_path / "src.bin"
    src.write_bytes(original)
    out_dir = tmp_path / "chunks"
    chunks = chunker.split_file(src, output_dir=out_dir)
    merged = tmp_path / "merged.bin"
    chunker.merge_files(chunks, merged)
    assert merged.read_bytes() == original


def test_split_creates_tmpdir_when_omitted(tmp_path, monkeypatch):
    import shutil
    monkeypatch.setattr(chunker, "CHUNK_SIZE", 10)
    f = tmp_path / "big.bin"
    f.write_bytes(b"x" * 30)
    chunks = chunker.split_file(f)
    try:
        assert len(chunks) == 3
        parent = chunks[0].parent
        assert parent.exists()
        assert parent.name.startswith("zzodrive-chunks-")
    finally:
        shutil.rmtree(chunks[0].parent, ignore_errors=True)
