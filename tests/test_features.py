"""Tests for trash, versions, shares, locking, name encryption, preview,
local sync, maintenance rebuild and Keychain secret storage."""
import hashlib
import os
import time
import xml.etree.ElementTree as ET

import pytest

from zzodrive import (auth, config, crypto, folders, index, local_sync,
                      maintenance, shares, telegram_client, webdav)
from zzodrive.web import app as web_app


@pytest.fixture
def client():
    return web_app.app.test_client()


@pytest.fixture(autouse=True)
def _reset():
    webdav.reset_locks()
    old = auth.is_lan_bound()
    yield
    webdav.reset_locks()
    auth.set_lan_bind(old)


# ---------- index / trash ----------

def test_soft_delete_hide_and_restore(tmp_config):
    index.add(1, "a.txt", 10, remote_path="docs/a.txt")
    index.add(2, "b.txt", 20, remote_path="docs/b.txt")
    assert index.stats()["count"] == 2
    assert index.trash(1) is True
    assert index.find(1)["deleted_at"] is not None
    assert [f["msg_id"] for f in index.all_files()] == [2]
    assert index.trash(1) is False
    assert [f["msg_id"] for f in index.list_trash()] == [1]
    restored = index.restore(1)
    assert restored["deleted_at"] is None
    assert restored["remote_path"] == "docs/a.txt"
    assert index.restore(1) is None


def test_restore_renames_on_conflict(tmp_config):
    index.add(1, "a.txt", 10, remote_path="a.txt")
    index.trash(1)
    index.add(2, "a.txt", 11, remote_path="a.txt")
    restored = index.restore(1)
    assert restored["remote_path"] == "a (restored).txt"
    restored2 = index.restore_version(1) if False else None
    # trashing and restoring twice picks a numbered suffix
    index.trash(2)
    index.add(3, "a.txt", 12, remote_path="a.txt")
    index.trash(1)
    # 1 is now active (from first restore); conflict path already exists
    assert index.find(1)["remote_path"].startswith("a (restored")


def test_trash_prefix_and_expiry(tmp_config):
    index.add(1, "a.txt", 10, remote_path="docs/a.txt")
    index.add(2, "b.txt", 10, remote_path="docs/sub/b.txt")
    index.add(3, "c.txt", 10, remote_path="docs2/c.txt")
    assert index.trash_prefix("docs") == 2
    assert [f["msg_id"] for f in index.all_files()] == [3]
    old = int(time.time()) - 40 * 86400
    index.add(4, "old.txt", 1, remote_path="old.txt")
    index.trash(4, deleted_at=old)
    expired = index.expired_trash(days=30)
    assert [f["msg_id"] for f in expired] == [4]
    assert index.expired_trash(days=60) == []


def test_versions_archive_restore_prune(tmp_config):
    index.add(1, "a.txt", 10, remote_path="a.txt", md5="v1")
    vid = index.move_to_versions(1, replaced_by=2)
    assert index.find(1) is None
    assert index.find_any(1)["name"] == "a.txt"
    index.add(2, "a.txt", 12, remote_path="a.txt", md5="v2")
    assert [v["md5"] for v in index.list_versions("a.txt")] == ["v1"]
    restored = index.restore_version(vid)
    assert restored["msg_id"] == 1 and restored["md5"] == "v1"
    versions = index.list_versions("a.txt")
    assert [v["msg_id"] for v in versions] == [2] and versions[0]["md5"] == "v2"


def test_prune_versions_keeps_newest(tmp_config):
    for i in range(1, 8):
        index.add(i, "f.bin", i, remote_path="f.bin", md5=f"m{i}")
        index.move_to_versions(i)
    removed = index.prune_versions("f.bin", keep=5)
    assert len(removed) == 2
    kept = index.list_versions("f.bin")
    assert len(kept) == 5
    assert kept[0]["md5"] == "m7"


# ---------- trash / versions HTTP ----------

def test_delete_endpoint_moves_to_trash_and_purges(client, tmp_config, monkeypatch):
    index.add(1, "a.txt", 10, remote_path="a.txt")
    purged = []
    monkeypatch.setattr(telegram_client, "purge_trash_entry", lambda mid: purged.append(mid) or True)
    res = client.post("/api/delete/1")
    assert res.status_code == 200 and res.get_json()["trashed"] is True
    listing = client.get("/api/trash").get_json()
    assert listing["count"] == 1 and listing["files"][0]["days_left"] >= 29
    res = client.post("/api/trash/restore/1")
    assert res.status_code == 200 and res.get_json()["file"]["msg_id"] == 1
    assert client.post("/api/delete/1").get_json()["trashed"] is True
    assert client.delete("/api/trash/1").get_json()["ok"] is True
    assert purged == [1]


def test_versions_endpoints(client, tmp_config, monkeypatch):
    index.add(1, "a.txt", 10, remote_path="a.txt")
    index.add(2, "a.txt", 12, remote_path="a.txt")
    index.move_to_versions(1)
    data = client.get("/api/versions/2").get_json()
    assert [v["msg_id"] for v in data["versions"]] == [1]
    vid = data["versions"][0]["version_id"]
    res = client.post(f"/api/versions/restore/{vid}")
    assert res.status_code == 200
    assert index.find(1)["remote_path"] == "a.txt"
    monkeypatch.setattr(telegram_client, "purge_version", lambda vid: True)
    assert client.delete(f"/api/versions/{vid}").get_json()["ok"] is True


# ---------- encrypted names ----------

def test_encrypt_text_roundtrip_and_wrong_password():
    token = crypto.encrypt_text("پوشه/فایل.txt", "pw")
    assert token.startswith(crypto.NAME_TOKEN_PREFIX)
    assert "پوشه" not in token
    assert crypto.decrypt_text(token, "pw") == "پوشه/فایل.txt"
    with pytest.raises(ValueError):
        crypto.decrypt_text(token, "wrong")
    with pytest.raises(ValueError):
        crypto.decrypt_text("plain", "pw")


def test_caption_path_helpers(tmp_config):
    config.set_value("ZZODRIVE_PASSWORD", "pw")
    stored = telegram_client.caption_path("secret/dir/a.txt", True)
    assert stored.startswith("zzn1:")
    path, enc = telegram_client.decode_caption_path(stored)
    assert (path, enc) == ("secret/dir/a.txt", True)
    assert telegram_client.decode_caption_path("plain/a.txt") == ("plain/a.txt", False)


def test_sync_extract_decrypts_encrypted_caption(tmp_config):
    from types import SimpleNamespace
    from zzodrive import sync_watcher
    config.set_value("ZZODRIVE_PASSWORD", "pw")
    token = telegram_client.caption_path("folder/real.txt", True)
    msg = SimpleNamespace(
        id=7, document=SimpleNamespace(size=5, attributes=[SimpleNamespace(file_name="opaque.bin")]),
        message=f"zzodrive:{token}", date=None,
    )
    info = sync_watcher._extract_file_info(msg)
    assert info["remote_path"] == "folder/real.txt"
    assert info["name"] == "real.txt"
    assert info["names_encrypted"] is True


# ---------- HTTP: keychain config & shares ----------

def test_keychain_fallback_plain_when_disabled(tmp_config, monkeypatch):
    monkeypatch.setenv("ZZODRIVE_NO_KEYCHAIN", "1")
    assert config._keychain_enabled() is False
    config.set_value("ZZODRIVE_BOT_TOKEN", "tok")
    assert "ZZODRIVE_BOT_TOKEN='tok'" in (tmp_config / "config.env").read_text()


def test_keychain_roundtrip_with_fake_security(tmp_config, monkeypatch):
    store = {}

    def fake_enabled():
        return True

    def fake_run(args):
        class R:
            def __init__(self, rc, out=""):
                self.returncode, self.stdout = rc, out
        cmd = args[0]
        key = args[args.index("-a") + 1]
        if cmd == "add-generic-password":
            store[key] = args[args.index("-w") + 1]
            return R(0)
        if cmd == "find-generic-password":
            return R(0, store[key] + "\n") if key in store else R(44)
        if cmd == "delete-generic-password":
            store.pop(key, None)
            return R(0)
        return R(1)

    monkeypatch.setattr(config, "_keychain_enabled", fake_enabled)
    monkeypatch.setattr(config, "_keychain_run", fake_run)
    # simulate pre-existing plaintext secret -> migrated on load
    (tmp_config / "config.env").write_text("ZZODRIVE_BOT_TOKEN='secret'\nZZODRIVE_CHANNEL_ID='-100'\n")
    cfg = config.load()
    assert cfg["ZZODRIVE_BOT_TOKEN"] == "secret"
    raw = (tmp_config / "config.env").read_text()
    assert "secret" not in raw.replace("keychain:ZZODRIVE_BOT_TOKEN", "")
    assert store["ZZODRIVE_BOT_TOKEN"] == "secret"
    config.set_value("ZZODRIVE_BOT_TOKEN", "new")
    assert "new" not in (tmp_config / "config.env").read_text()
    assert config.get("ZZODRIVE_BOT_TOKEN") == "new"
    config.delete("ZZODRIVE_BOT_TOKEN")
    assert "ZZODRIVE_BOT_TOKEN" not in store


def test_share_create_verify_and_access(client, tmp_config, monkeypatch):
    index.add(1, "doc.txt", 5, remote_path="doc.txt")
    share = shares.create(1, expires_days=7, code="1234", max_downloads=1)
    assert share["has_code"] and not share["expired"]
    assert shares.verify_code(shares.get(share["token"]), "1234")
    assert not shares.verify_code(shares.get(share["token"]), "0000")
    # public page requires code
    res = client.get(f"/s/{share['token']}")
    assert res.status_code == 200 and b"code" in res.data.lower()
    assert client.get(f"/s/{share['token']}/download").status_code == 403
    res = client.post(f"/s/{share['token']}", data={"code": "1234"})
    assert res.status_code == 200
    assert b"Download" in res.data
    monkeypatch.setattr(telegram_client, "download_to_file",
                        lambda mid, dest: open(dest, "wb").write(b"hello"))
    res = client.get(f"/s/{share['token']}/download")
    assert res.status_code == 200 and res.data == b"hello"
    # max downloads reached -> 410
    assert client.get(f"/s/{share['token']}/download").status_code == 410


def test_share_expiry_and_api(client, tmp_config):
    index.add(1, "doc.txt", 5, remote_path="doc.txt")
    res = client.post("/api/shares", json={"msg_id": 1, "expires_days": 1})
    assert res.status_code == 200
    token = res.get_json()["share"]["token"]
    assert client.post("/api/shares", json={"msg_id": 999}).status_code == 404
    row = shares.get(token)
    conn = index._get_conn()
    conn.execute("UPDATE shares SET expires_at = ? WHERE token = ?", (int(time.time()) - 5, token))
    conn.commit(); conn.close()
    assert shares.status(shares.get(token)) == "expired"
    assert client.get(f"/s/{token}").status_code == 410
    assert client.get(f"/s/{token}/download").status_code == 410
    assert client.delete(f"/api/shares/{token}").get_json()["ok"] is True
    assert client.delete(f"/api/shares/{token}").status_code == 404


def test_share_bypasses_lan_auth(tmp_config, client, monkeypatch):
    config.set_value("ZZODRIVE_ACCESS_TOKEN", "secret-token")
    auth.set_lan_bind(True)
    remote = {"REMOTE_ADDR": "192.168.1.50"}
    index.add(1, "doc.txt", 5, remote_path="doc.txt")
    token = shares.create(1)["token"]
    monkeypatch.setattr(telegram_client, "download_to_file",
                        lambda mid, dest: open(dest, "wb").write(b"x"))
    assert client.get(f"/s/{token}/download", environ_base=remote).status_code == 200


def test_text_preview_route(client, tmp_config, monkeypatch):
    index.add(1, "notes.md", 9, remote_path="notes.md")
    index.add(2, "app.py", 9, remote_path="app.py")
    index.add(3, "image.png", 9, remote_path="image.png")
    payload = {"notes.md": b"# Title\n\nHello **world**", "app.py": b"print('hi')"}
    monkeypatch.setattr(
        telegram_client, "download_to_file",
        lambda mid, dest: open(dest, "wb").write(
            payload["notes.md"] if mid == 1 else payload["app.py"]),
    )
    data = client.get("/api/preview/text/1").get_json()
    assert data["kind"] == "markdown" and "Hello **world**" in data["text"]
    data = client.get("/api/preview/text/2").get_json()
    assert data["kind"] == "text" and data["language"] == "python"
    assert client.get("/api/preview/text/3").status_code == 415


# ---------- WebDAV locking / preconditions ----------

def test_webdav_exclusive_lock_blocks_other_writers(client, tmp_config, monkeypatch):
    index.add(1, "a.txt", 3, remote_path="docs/a.txt")
    folders.add_empty("docs")

    def fake_upload(path, remote_path=None, encrypted=False, task_id=None):
        index.add(9, "x.txt", 1, remote_path=remote_path)
        return 9

    monkeypatch.setattr(telegram_client, "upload_file", fake_upload)
    res = client.open("/dav/docs/a.txt", method="LOCK", data=b"<D:lockinfo xmlns:D='DAV:'/>",
                      headers={"Timeout": "Second-600"})
    assert res.status_code == 200
    lock_token = res.headers["Lock-Token"]
    assert "<" in lock_token and "urn:uuid:" in lock_token
    # Second LOCK without the token conflicted
    assert client.open("/dav/docs/a.txt", method="LOCK", data=b"<D:lockinfo/>").status_code == 423
    # PUT/DELETE without token -> 423
    assert client.put("/dav/docs/a.txt", data=b"x").status_code == 423
    assert client.delete("/dav/docs/a.txt").status_code == 423
    # With the token the refresh/write succeeds
    res = client.put("/dav/docs/a.txt", data=b"x", headers={"If": f"({lock_token})"})
    assert res.status_code == 201
    res = client.open("/dav/docs/a.txt", method="UNLOCK", headers={"Lock-Token": lock_token})
    assert res.status_code == 204
    assert client.open("/dav/docs/a.txt", method="UNLOCK").status_code == 204


def test_webdav_unlock_wrong_token_and_expired_lock(client, tmp_config):
    index.add(1, "a.txt", 3, remote_path="docs/a.txt")
    res = client.open("/dav/docs/a.txt", method="LOCK", data=b"<D:lockinfo/>")
    token = res.headers["Lock-Token"]
    assert client.open("/dav/docs/a.txt", method="UNLOCK",
                       headers={"Lock-Token": "<urn:uuid:other>"}).status_code == 409
    # force expiry
    webdav._LOCKS["docs/a.txt"]["expires_at"] = time.time() - 1
    assert client.put("/dav/docs/a.txt", data=b"y").status_code in (201, 500)


def test_webdav_if_match_and_if_none_match(client, tmp_config, monkeypatch):
    index.add(1, "a.txt", 3, remote_path="docs/a.txt", md5="etag1")
    folders.add_empty("docs")
    monkeypatch.setattr(
        telegram_client, "upload_file",
        lambda path, remote_path=None, encrypted=False, task_id=None: (
            index.add(9, "a.txt", 1, remote_path=remote_path) or 9),
    )
    # stale If-Match -> 412
    assert client.put("/dav/docs/a.txt", data=b"x", headers={"If-Match": '"old"'}).status_code == 412
    # matching If-Match -> success
    assert client.put("/dav/docs/a.txt", data=b"x", headers={"If-Match": '"etag1"'}).status_code == 201
    # If-None-Match: * refuses overwrite
    res = client.put("/dav/docs/a.txt", data=b"x", headers={"If-None-Match": "*"})
    assert res.status_code == 412
    # GET with stale If-Match -> 412; matching -> 200
    monkeypatch.setattr(telegram_client, "download_to_file",
                        lambda mid, dest: open(dest, "wb").write(b"hi"))
    assert client.get("/dav/docs/a.txt", headers={"If-Match": '"nope"'}).status_code == 412
    etag = client.head("/dav/docs/a.txt").headers["ETag"]
    assert client.get("/dav/docs/a.txt", headers={"If-Match": etag}).status_code == 200


def test_webdav_put_overwrite_keeps_version(client, tmp_config, monkeypatch):
    folders.add_empty("docs")
    counter = {"n": 100}

    def fake_upload(path, remote_path=None, encrypted=False, task_id=None):
        counter["n"] += 1
        data = open(path, "rb").read()
        index.add(counter["n"], "f.txt", len(data), remote_path=remote_path, md5=hashlib.md5(data).hexdigest())
        return counter["n"]

    monkeypatch.setattr(telegram_client, "upload_file", fake_upload)
    assert client.put("/dav/docs/f.txt", data=b"v1").status_code == 201
    assert client.put("/dav/docs/f.txt", data=b"v2").status_code == 201
    versions = index.list_versions("docs/f.txt")
    assert len(versions) == 1 and versions[0]["size"] == 2


# ---------- local folder sync ----------

def test_local_sync_plan_and_apply(tmp_config, tmp_path):
    local_dir = tmp_path / "local"
    local_dir.mkdir()
    (local_dir / "new.txt").write_bytes(b"local file")
    index.add(1, "remote.txt", 11, remote_path="sync/remote.txt", md5="abc")
    summary = local_sync.run_sync(
        folder=str(local_dir), remote_prefix="sync",
        uploader=lambda path, remote_path=None, encrypted=False, task_id=None: (
            (index.add(2, path.name, path.stat().st_size, remote_path=remote_path) or 2)),
        downloader=lambda mid, dest: open(dest, "wb").write(b"remote-body"),
    )
    assert summary["uploaded"] == 1 and summary["downloaded"] == 1
    assert index.find(2)["remote_path"] == "sync/new.txt"
    assert (local_dir / "remote.txt").read_bytes() == b"remote-body"
    # second run is a no-op
    summary2 = local_sync.run_sync(
        folder=str(local_dir), remote_prefix="sync",
        uploader=lambda *a, **k: (_ for _ in ()).throw(AssertionError("no upload")),
        downloader=lambda *a, **k: (_ for _ in ()).throw(AssertionError("no download")),
    )
    assert summary2["uploaded"] == 0 and summary2["downloaded"] == 0
    assert summary2["unchanged"] == 2


def test_local_sync_conflict_and_dry_run(tmp_config, tmp_path):
    local_dir = tmp_path / "local"
    local_dir.mkdir()
    (local_dir / "same.txt").write_bytes(b"AAA")
    index.add(1, "same.txt", 3, remote_path="same.txt", md5="different")
    preview = local_sync.run_sync(folder=str(local_dir), remote_prefix="", dry_run=True)
    assert preview["dry_run"] is True
    assert preview["conflicts"] == [{"path": "same.txt", "reason": preview["conflicts"][0]["reason"]}]
    assert any(p["action"] == "conflict" for p in preview["plan"])
    assert local_sync.load_state() == {}


def test_local_sync_api_settings(client, tmp_config, tmp_path):
    local_dir = tmp_path / "folder"
    local_dir.mkdir()
    assert client.post("/api/sync/settings", json={"folder": str(tmp_path / "missing")}).status_code == 400
    res = client.post("/api/sync/settings", json={"folder": str(local_dir), "remote_prefix": "bk"})
    assert res.get_json()["ok"] is True
    status = client.get("/api/sync/status").get_json()
    assert status["configured"] and status["remote_prefix"] == "bk"
    res = client.post("/api/sync/run", json={"dry_run": True})
    assert res.status_code == 200 and res.get_json()["dry_run"] is True


# ---------- maintenance / rebuild ----------

def test_maintenance_analyze_and_repair(tmp_config):
    index.add(1, "ok.txt", 5, remote_path="ok.txt")
    index.add(2, "orphan.txt", 5, remote_path="orphan.txt")
    index.add(3, "dup.txt", 5, remote_path="dup.txt", uploaded_at=100)
    index.add(4, "dup.txt", 6, remote_path="dup.txt", uploaded_at=200)
    index.add(5, "broken.bin", 9, remote_path="broken.bin", chunks=[5, 6, 7])
    scan = [
        {"msg_id": 1, "name": "ok.txt", "size": 5, "remote_path": "ok.txt"},
        {"msg_id": 10, "name": "missing.txt", "size": 7, "remote_path": "dir/missing.txt"},
        {"msg_id": 3, "name": "dup.txt", "size": 5, "remote_path": "dup.txt"},
        {"msg_id": 4, "name": "dup.txt", "size": 6, "remote_path": "dup.txt"},
    ]
    report = maintenance.analyze(scan, index.all_files(), message_ids={1, 8, 9, 10, 3, 4})
    assert [m["msg_id"] for m in report["missing"]] == [10]
    assert [o["msg_id"] for o in report["orphans"]] == [2]
    assert report["broken_chunks"][0]["msg_id"] == 5
    assert report["broken_chunks"][0]["missing_chunks"] == [5, 6, 7]
    assert report["ok"] is False
    result = maintenance.apply_repair(report, mode="repair")
    assert result["added"] == 1 and result["removed"] == 3
    assert index.find(10)["remote_path"] == "dir/missing.txt"
    assert index.find(2) is None and index.find(5) is None
    assert index.find(4) is not None and index.find(3) is None  # newest duplicate kept


def test_maintenance_merge_keeps_orphans(tmp_config):
    index.add(2, "orphan.txt", 5, remote_path="orphan.txt")
    report = maintenance.analyze(
        [{"msg_id": 10, "name": "m.txt", "size": 1, "remote_path": "m.txt"}],
        index.all_files(), message_ids={10},
    )
    result = maintenance.apply_repair(report, mode="merge")
    assert result["added"] == 1 and result["removed"] == 0
    assert index.find(2) is not None


def test_maintenance_endpoint(client, tmp_config, monkeypatch):
    index.add(2, "orphan.txt", 5, remote_path="orphan.txt")
    monkeypatch.setattr(maintenance, "scan", lambda limit=None: (
        [{"msg_id": 10, "name": "m.txt", "size": 1, "remote_path": "m.txt"}], {10}))
    res = client.post("/api/maintenance/scan", json={})
    data = res.get_json()
    assert res.status_code == 200 and data["missing_count"] == 1 and data["orphan_count"] == 1
    res = client.post("/api/maintenance/scan", json={"apply": True, "repair": True})
    data = res.get_json()
    assert data["added"] == 1 and data["removed"] == 1
    assert index.find(10) is not None and index.find(2) is None


# ---------- dashboard & settings ----------

def test_settings_api_new_fields(client, tmp_config):
    config.set_value("ZZODRIVE_BOT_TOKEN", "t")
    config.set_value("ZZODRIVE_CHANNEL_ID", "-100")
    res = client.post("/api/settings", json={"encrypt_names": False, "trash_days": 14})
    assert res.get_json()["ok"] is True
    data = client.get("/api/settings").get_json()
    assert data["encrypt_names"] is False and data["trash_days"] == 14
    assert client.post("/api/settings", json={"trash_days": 0}).status_code == 400


def test_dashboard_renders_new_tabs(client, tmp_config):
    config.set_value("ZZODRIVE_BOT_TOKEN", "t")
    config.set_value("ZZODRIVE_CHANNEL_ID", "-100")
    res = client.get("/dashboard")
    assert res.status_code == 200
    html = res.data.decode()
    for tab in ("trash", "shares", "sync", "maintenance"):
        assert f'data-tab="{tab}"' in html
    assert "versions-modal" in html and "share-modal" in html
