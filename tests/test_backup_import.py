"""Tests for index backups, export/import and the backup HTTP endpoints."""
import json
import sqlite3

import pytest

from zzodrive import index
from zzodrive.web import app as web_app


@pytest.fixture
def client():
    return web_app.app.test_client()


def _seed():
    index.add(msg_id=1, name="a.txt", size=10, remote_path="docs/a.txt")
    index.add(msg_id=2, name="b.bin", size=500, remote_path="videos/b.bin")
    index.add(
        msg_id=3, name="big.zip", size=900, remote_path="arch/big.zip",
        md5="abc", encrypted=True, original_size=900, chunks=[3, 4, 5],
    )


def test_manual_backup_is_readable_sqlite(tmp_config):
    _seed()
    path = index.backup("manual")
    assert path.exists()
    assert path.parent == tmp_config / "backups"

    conn = sqlite3.connect(str(path))
    try:
        rows = conn.execute("SELECT msg_id, name FROM files ORDER BY msg_id").fetchall()
    finally:
        conn.close()
    assert rows == [(1, "a.txt"), (2, "b.bin"), (3, "big.zip")]

    items = index.list_backups()
    assert items and items[0]["name"] == path.name


def test_backup_copies_folders_json(tmp_config):
    from zzodrive import folders
    folders.add_empty("empty/dir")
    path = index.backup("manual")
    sibling = path.with_suffix(".folders.json")
    assert sibling.exists()
    data = json.loads(sibling.read_text(encoding="utf-8"))
    assert "empty/dir" in data["empty_folders"]


def test_auto_backup_on_mutation(tmp_config):
    assert index.list_backups() == []
    index.add(msg_id=1, name="a.txt", size=10)
    assert len(index.list_backups()) >= 1


def test_backup_prune_keeps_newest(tmp_config):
    _seed()
    for i in range(5):
        index._last_backup_at = 0.0
        backup = index.backup(f"manual{i}", keep=3)
        backup.touch()
    # Same-second backups still get unique names; prune to 3 newest
    remaining = index.list_backups()
    assert len(remaining) == 3


def test_export_import_merge_roundtrip(tmp_config):
    _seed()
    from zzodrive import folders
    folders.add_empty("empty/dir")

    snapshot = index.export_data()
    assert snapshot["format"] == "zzodrive-index"
    assert len(snapshot["files"]) == 3
    assert "empty/dir" in snapshot["empty_folders"]

    index.clear()
    assert index.stats()["count"] == 0

    result = index.import_data(snapshot, mode="merge")
    assert result["imported"] == 3
    assert result["replaced"] is False
    assert index.stats()["count"] == 3
    row = index.find(3)
    assert row["chunks"] == [3, 4, 5]
    assert row["encrypted"] is True
    assert row["remote_path"] == "arch/big.zip"
    assert row["original_size"] == 900
    assert "empty/dir" in folders.empty_folders()


def test_import_replace_snapshots_first(tmp_config):
    _seed()
    snapshot = index.export_data()
    before = len(index.list_backups())

    new_snapshot = {
        "format": "zzodrive-index",
        "version": 1,
        "files": [{"msg_id": 99, "name": "new.txt", "size": 5}],
        "empty_folders": [],
    }
    result = index.import_data(new_snapshot, mode="replace")
    assert result["replaced"] is True
    assert result["backup"].endswith(".db")
    assert index.find(1) is None
    assert index.find(99)["name"] == "new.txt"
    assert len(index.list_backups()) == before + 1

    # Original snapshot can still be merged back
    index.import_data(snapshot, mode="merge")
    assert index.stats()["count"] == 4


def test_import_validation_errors(tmp_config):
    with pytest.raises(ValueError):
        index.import_data({"files": "nope"})
    with pytest.raises(ValueError):
        index.import_data({"files": [{"msg_id": "x", "name": "a", "size": 1}]})
    with pytest.raises(ValueError):
        index.import_data({"files": [{"msg_id": 1, "name": "", "size": 1}]})
    with pytest.raises(ValueError):
        index.import_data({"files": [{"msg_id": 1, "name": "a", "size": 1, "chunks": ["bad"]}]})
    with pytest.raises(ValueError):
        index.import_data({"files": []}, mode="bogus")


def test_reset_endpoint_requires_confirm_and_backs_up(tmp_config, client):
    _seed()
    res = client.post("/api/reset", json={})
    assert res.status_code == 400
    assert index.stats()["count"] == 3

    res = client.post("/api/reset", json={"confirm": True})
    assert res.status_code == 200
    body = res.get_json()
    assert body["ok"] is True
    assert body["backup"].endswith(".db")
    assert index.stats()["count"] == 0
    assert any(b["name"] == body["backup"] for b in index.list_backups())


def test_backup_and_export_endpoints(tmp_config, client):
    _seed()

    res = client.post("/api/backups")
    assert res.status_code == 200
    assert res.get_json()["ok"] is True
    assert len(index.list_backups()) >= 1

    res = client.get("/api/backups")
    names = [b["name"] for b in res.get_json()["backups"]]
    assert names

    res = client.get("/api/index/export")
    assert res.status_code == 200
    payload = json.loads(res.data.decode("utf-8"))
    assert len(payload["files"]) == 3
    assert "attachment" in res.headers.get("Content-Disposition", "")


def test_import_endpoint_roundtrip(tmp_config, client):
    _seed()
    snapshot = index.export_data()
    index.clear()

    res = client.post("/api/index/import", json={"mode": "merge", "data": snapshot})
    assert res.status_code == 200
    assert res.get_json()["imported"] == 3
    assert index.stats()["count"] == 3

    # Replacing with garbage is rejected and leaves data untouched
    res = client.post("/api/index/import", json={"mode": "replace", "data": {"files": [{"msg_id": 1}]}})
    assert res.status_code == 400
    assert index.stats()["count"] == 3

    res = client.post("/api/index/import", json={"mode": "nope", "data": snapshot})
    assert res.status_code == 400


def test_dashboard_renders_backup_tab(tmp_config, client):
    from zzodrive import config
    config.set_value("ZZODRIVE_BOT_TOKEN", "123:fake")
    config.set_value("ZZODRIVE_CHANNEL_ID", "-1001234567890")
    res = client.get("/dashboard")
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    assert 'data-pane="backup"' in html
    assert "Create backup now" in html


def test_i18n_backup_keys_in_both_languages():
    from zzodrive import i18n
    en = i18n.TRANSLATIONS["en"]
    fa = i18n.TRANSLATIONS["fa"]
    for key in ("backup_title", "backup_desc", "backup_create", "backup_export",
                "backup_auto_note", "backup_list_title", "backup_none",
                "backup_created", "backup_import", "backup_import_desc",
                "backup_import_merge", "backup_import_replace",
                "backup_import_confirm", "backup_imported", "backup_pick_file",
                "backup_import_failed"):
        assert en.get(key), key
        assert fa.get(key), key
