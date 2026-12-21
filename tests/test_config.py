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


def test_get_api_id_default(tmp_config):
    from zzodrive import config as cfg
    assert cfg.get_api_id() == cfg.DEFAULT_API_ID


def test_get_api_id_custom(tmp_config):
    from zzodrive import config as cfg
    cfg.set_value("ZZODRIVE_API_ID", "12345")
    assert cfg.get_api_id() == 12345


def test_get_api_id_invalid(tmp_config):
    from zzodrive import config as cfg
    cfg.set_value("ZZODRIVE_API_ID", "not-a-number")
    assert cfg.get_api_id() == cfg.DEFAULT_API_ID


def test_get_api_id_after_delete(tmp_config):
    from zzodrive import config as cfg
    cfg.set_value("ZZODRIVE_API_ID", "12345")
    cfg.delete("ZZODRIVE_API_ID")
    assert cfg.get_api_id() == cfg.DEFAULT_API_ID


def test_get_api_hash_default(tmp_config):
    from zzodrive import config as cfg
    assert cfg.get_api_hash() == cfg.DEFAULT_API_HASH


def test_get_api_hash_custom(tmp_config):
    from zzodrive import config as cfg
    custom = "0" * 32
    cfg.set_value("ZZODRIVE_API_HASH", custom)
    assert cfg.get_api_hash() == custom


def test_get_api_hash_after_delete(tmp_config):
    from zzodrive import config as cfg
    cfg.set_value("ZZODRIVE_API_HASH", "0" * 32)
    cfg.delete("ZZODRIVE_API_HASH")
    assert cfg.get_api_hash() == cfg.DEFAULT_API_HASH
