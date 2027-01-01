"""Pytest fixtures for zzoDrive tests."""
import pytest


@pytest.fixture
def tmp_config(tmp_path, monkeypatch):
    """Redirect config.CONFIG_DIR and index.* to a tmp directory.

    Isolates every test from the user's real ~/.zzodrive state.
    """
    from zzodrive import config, index

    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.env")
    monkeypatch.setattr(config, "SALT_FILE", tmp_path / "salt.bin")

    monkeypatch.setattr(index, "INDEX_DB", tmp_path / "index.db")
    monkeypatch.setattr(index, "INDEX_JSON", tmp_path / "index.json")
    monkeypatch.setattr(index, "_initialized", False)
    monkeypatch.setattr(index, "_last_backup_at", 0.0)
    yield tmp_path


@pytest.fixture
def fast_crypto(monkeypatch):
    """Lower PBKDF2 iterations for tests (default 600_000 is too slow)."""
    from zzodrive import crypto

    monkeypatch.setattr(crypto, "PBKDF2_ITER_V2", 1000)
    monkeypatch.setattr(crypto, "PBKDF2_ITER_V1", 1000)
    yield
