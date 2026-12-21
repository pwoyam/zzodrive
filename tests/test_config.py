"""Tests for zzodrive.config — quote strip, secret, owner_id."""
from zzodrive import config


def test_quote_strip_roundtrip(tmp_config):
    tests = ["abc", "'abc'", "abc'", "'abc", "a'b'c", "''", "'"]
    for t in tests:
        config.set_value("TEST_KEY", t)
        assert config.get("TEST_KEY") == t, f"roundtrip failed for {t!r}"


def test_get_or_create_secret(tmp_config):
    s1 = config.get_or_create_secret()
    s2 = config.get_or_create_secret()
    assert s1 == s2
    assert len(s1) >= 32


def test_owner_id(tmp_config):
    assert config.get_owner_id() is None
    config.set_value("ZZODRIVE_OWNER_ID", "123456789")
    assert config.get_owner_id() == 123456789
    assert config.is_owner(123456789) is True
    assert config.is_owner(999) is False


def test_owner_id_non_numeric(tmp_config):
    config.set_value("ZZODRIVE_OWNER_ID", "not-a-number")
    assert config.get_owner_id() is None
    assert config.is_owner(123) is False


def test_owner_id_clear(tmp_config):
    config.set_value("ZZODRIVE_OWNER_ID", "123")
    config.delete("ZZODRIVE_OWNER_ID")
    assert config.get_owner_id() is None
