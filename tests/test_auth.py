"""Tests for LAN auth hardening and host-header validation."""
import pytest

from zzodrive import auth, config
from zzodrive.web import app as web_app


@pytest.fixture
def client():
    return web_app.app.test_client()


@pytest.fixture(autouse=True)
def _restore_lan_bind():
    old = auth.is_lan_bound()
    yield
    auth.set_lan_bind(old)


REMOTE = {"REMOTE_ADDR": "192.168.1.50"}
LOCAL = {"REMOTE_ADDR": "127.0.0.1"}


def test_token_ok_helpers():
    assert auth._token_ok("abc", "abc") is True
    assert auth._token_ok("abc", "abd") is False
    assert auth._token_ok(None, "abc") is False
    assert auth._token_ok("abc", "") is False


def test_fail_closed_when_lan_bound_without_token(tmp_config, client):
    auth.set_lan_bind(True)
    assert auth.is_lan_mode() is False

    # Remote clients are rejected when the token has been disabled
    res = client.get("/api/stats", environ_base=REMOTE)
    assert res.status_code == 403
    assert "error" in res.get_json()

    # Localhost still works
    res = client.get("/api/stats", environ_base=LOCAL)
    assert res.status_code == 200


def test_normal_mode_without_token_allows_remote_false_positive(tmp_config, client):
    # When not LAN-bound, the server binds to 127.0.0.1 only, so auth is a no-op
    auth.set_lan_bind(False)
    res = client.get("/api/stats", environ_base=REMOTE)
    assert res.status_code == 200


def test_remote_requires_token(tmp_config, client):
    config.set_value("ZZODRIVE_ACCESS_TOKEN", "secret-token")
    auth.set_lan_bind(True)

    assert client.get("/api/stats", environ_base=REMOTE).status_code == 401
    assert client.get("/api/stats?token=wrong", environ_base=REMOTE).status_code == 401
    assert client.get("/api/stats?token=secret-token", environ_base=REMOTE).status_code == 200
    assert client.get(
        "/api/stats", environ_base=REMOTE,
        headers={"Authorization": "Bearer secret-token"},
    ).status_code == 200
    assert client.get(
        "/api/stats", environ_base=REMOTE,
        headers={"Cookie": "zzodrive_token=secret-token"},
    ).status_code == 200
    # Localhost bypasses the token
    assert client.get("/api/stats", environ_base=LOCAL).status_code == 200


def test_host_header_validation(tmp_config, client):
    auth.set_lan_bind(False)
    assert client.get("/api/stats", base_url="http://evil.com").status_code == 403
    assert client.get("/api/stats", base_url="http://192.168.1.5:8765").status_code == 200
    assert client.get("/api/stats", base_url="http://mymac.local:8765").status_code == 200
    assert client.get("/api/stats", base_url="http://app.localhost:8765").status_code == 200
    assert client.get("/api/stats", base_url="http://[::1]:8765").status_code == 200


def test_is_local_host_direct():
    from zzodrive.web.app import _is_local_host
    assert _is_local_host("127.0.0.1:8765")
    assert _is_local_host("localhost")
    assert _is_local_host("192.168.1.20:8765")
    assert _is_local_host("10.0.0.5")
    assert _is_local_host("my-mac.local:8765")
    assert not _is_local_host("example.com")
    assert not _is_local_host("8.8.8.8")
    assert not _is_local_host("")
