"""Tests for the WebDAV endpoint (mount as a network drive)."""
import time
import xml.etree.ElementTree as ET

import pytest

from zzodrive import auth, folders, index, telegram_client, webdav
from zzodrive.web import app as web_app

NS = {"D": "DAV:"}


@pytest.fixture
def client():
    return web_app.app.test_client()


@pytest.fixture(autouse=True)
def _restore_lan_bind():
    old = auth.is_lan_bound()
    webdav.reset_locks()
    yield
    webdav.reset_locks()
    auth.set_lan_bind(old)


def _seed():
    index.add(msg_id=1, name="a.txt", size=10, remote_path="docs/a.txt", md5="aaa")
    index.add(msg_id=2, name="b.bin", size=500, remote_path="docs/sub/b.bin")
    index.add(msg_id=3, name="c.png", size=70, remote_path="media/c.png")
    folders.add_empty("empty/folder")


def _xml(resp):
    return ET.fromstring(resp.data)


def _rows(root):
    out = []
    for r in root.findall("D:response", NS):
        href = r.findtext("D:href", namespaces=NS)
        kind = "dir" if r.find(".//D:resourcetype/D:collection", NS) is not None else "file"
        out.append((href, kind))
    return out


def test_clean_path_and_hidden():
    assert webdav.clean_path("/docs/a.txt") == "docs/a.txt"
    assert webdav.clean_path("docs//a") == "docs/a"
    assert webdav.clean_path("../etc/passwd") is None
    assert webdav.clean_path("a/../b") is None
    assert webdav.is_hidden(".DS_Store") is True
    assert webdav.is_hidden("docs/._a.txt") is True
    assert webdav.is_hidden("docs/a.txt") is False


def test_options(client):
    res = client.open("/dav/", method="OPTIONS")
    assert res.status_code == 200
    assert "1" in res.headers["DAV"] and "2" in res.headers["DAV"]
    assert "PROPFIND" in res.headers["Allow"]
    assert res.headers["MS-Author-Via"] == "DAV"


def test_propfind_root_lists_folders_and_files(tmp_config, client):
    _seed()
    res = client.open("/dav/", method="PROPFIND", headers={"Depth": "1"})
    assert res.status_code == 207
    root = _xml(res)
    rows = _rows(root)
    kinds = dict(rows)
    assert ("/dav/", "dir") in rows
    assert kinds["/dav/docs/"] == "dir"
    assert kinds["/dav/media/"] == "dir"
    assert kinds["/dav/empty/"] == "dir"
    # Root only lists direct files, not nested docs/a.txt
    assert ("/dav/a.txt" in kinds) is False
    hrefs = [h for h, _ in rows]
    assert "/dav/docs/" in hrefs and "/dav/media/" in hrefs


def test_propfind_depth_zero(client, tmp_config):
    _seed()
    res = client.open("/dav/docs", method="PROPFIND", headers={"Depth": "0"})
    assert res.status_code == 207
    rows = _rows(_xml(res))
    assert rows == [("/dav/docs/", "dir")]


def test_propfind_folder_lists_children_and_props(client, tmp_config):
    _seed()
    res = client.open("/dav/docs/", method="PROPFIND", headers={"Depth": "1"})
    assert res.status_code == 207
    rows = _rows(_xml(res))
    assert ("/dav/docs/", "dir") in rows
    assert ("/dav/docs/sub/", "dir") in rows
    assert ("/dav/docs/a.txt", "file") in rows
    assert ("/dav/docs/sub/b.bin", "file") not in rows  # not direct child
    root = _xml(res)
    txt = root.find(".//D:response[D:href='/dav/docs/a.txt']/D:propstat/D:prop", NS)
    assert txt.findtext("D:getcontentlength", namespaces=NS) == "10"
    assert txt.findtext("D:getetag", namespaces=NS) == '"aaa"'


def test_propfind_url_encodes_names(client, tmp_config):
    index.add(msg_id=9, name="سلام ۱.txt", size=3, remote_path="پوشه/سلام ۱.txt")
    res = client.open("/dav/", method="PROPFIND", headers={"Depth": "1"})
    rows = _rows(_xml(res))
    hrefs = [h for h, _ in rows]
    assert "/dav/%D9%BE%D9%88%D8%B4%D9%87/" in hrefs
    res2 = client.open(
        "/dav/%D9%BE%D9%88%D8%B4%D9%87/", method="PROPFIND",
        headers={"Depth": "1"},
    )
    assert res2.status_code == 207
    hrefs2 = [h for h, _ in _rows(_xml(res2))]
    assert "/dav/%D9%BE%D9%88%D8%B4%D9%87/%D8%B3%D9%84%D8%A7%D9%85%20%DB%B1.txt" in hrefs2


def test_propfind_missing_is_404(client, tmp_config):
    assert client.open("/dav/nope", method="PROPFIND").status_code == 404


def test_mkcol_creates_folder_and_validates(client, tmp_config):
    res = client.open("/dav/newdir", method="MKCOL")
    assert res.status_code == 201
    assert "newdir" in folders.empty_folders()
    assert client.open("/dav/newdir", method="MKCOL").status_code == 405
    assert client.open("/dav/missing/child", method="MKCOL").status_code == 409
    nested = client.open("/dav/newdir/deep", method="MKCOL")
    assert nested.status_code == 201


def test_put_uploads_file_and_overwrites(client, tmp_config, monkeypatch):
    calls = []
    folders.add_empty("docs")

    def fake_upload(path, remote_path=None, encrypted=False, task_id=None):
        calls.append((remote_path, open(path, "rb").read()))
        msg_id = 100 + len(calls)
        index.add(msg_id, remote_path.split("/")[-1], len(calls[-1][1]), remote_path=remote_path)
        return msg_id

    deleted = []
    monkeypatch.setattr(telegram_client, "upload_file", fake_upload)

    def fake_delete(mid):
        deleted.append(mid)
        index.remove(mid)

    monkeypatch.setattr(telegram_client, "delete_file", fake_delete)

    res = client.put("/dav/docs/note.txt", data=b"hello webdav")
    assert res.status_code == 201
    assert calls[-1] == ("docs/note.txt", b"hello webdav")
    files = [f for f in index.all_files() if f["remote_path"] == "docs/note.txt"]
    assert len(files) == 1
    assert files[0]["name"] == "note.txt"

    # second PUT archives the previous file as a restorable version
    res = client.put("/dav/docs/note.txt", data=b"v2")
    assert res.status_code == 201
    assert len([f for f in index.all_files() if f["remote_path"] == "docs/note.txt"]) == 1
    assert deleted == []
    versions = index.list_versions("docs/note.txt")
    assert [v["msg_id"] for v in versions] == [files[0]["msg_id"]]


def test_put_ignores_ds_store_and_missing_parent(client, tmp_config, monkeypatch):
    uploaded = []
    monkeypatch.setattr(telegram_client, "upload_file", lambda *a, **k: uploaded.append(a))
    assert client.put("/dav/.DS_Store", data=b"junk").status_code == 201
    assert client.put("/dav/docs/._a.txt", data=b"junk").status_code == 201
    assert uploaded == []
    assert client.put("/dav/missing/file.txt", data=b"x").status_code == 409


def test_get_downloads_file(client, tmp_config, monkeypatch):
    _seed()

    def fake_download(msg_id, dest):
        assert msg_id == 1
        open(dest, "wb").write(b"hello world")

    monkeypatch.setattr(telegram_client, "download_to_file", fake_download)
    res = client.get("/dav/docs/a.txt")
    assert res.status_code == 200
    assert res.data == b"hello world"
    assert res.headers["Accept-Ranges"] == "bytes"
    assert "text/plain" in res.headers["Content-Type"]


def test_head_does_not_download(client, tmp_config, monkeypatch):
    _seed()
    monkeypatch.setattr(
        telegram_client, "download_to_file",
        lambda *a: (_ for _ in ()).throw(AssertionError("should not download")),
    )
    res = client.head("/dav/docs/a.txt")
    assert res.status_code == 200
    assert res.headers["Content-Length"] == "10"


@pytest.mark.parametrize("path,status", [("/dav/nope.txt", 404), ("/dav/docs", 405)])
def test_get_errors(client, tmp_config, path, status):
    _seed()
    assert client.get(path).status_code == status


def test_delete_file_and_folder(client, tmp_config, monkeypatch):
    _seed()
    trashed = []

    def fake_trash(msg_id):
        trashed.append(msg_id)
        index.trash(msg_id)

    monkeypatch.setattr(telegram_client, "trash_file", fake_trash)

    assert client.delete("/dav/docs/a.txt").status_code == 204
    assert trashed == [1]
    assert index.find(1)["deleted_at"] is not None
    assert client.delete("/dav/docs").status_code == 204
    assert 2 in trashed
    assert client.delete("/dav/docs").status_code == 404
    # empty folder entry is removed too
    assert client.delete("/dav/empty").status_code == 204
    assert not any(ef.startswith("empty") for ef in folders.empty_folders())


def test_move_file_updates_index_and_captions(client, tmp_config, monkeypatch):
    _seed()
    seen = {}
    done = []

    def fake_captions(items):
        seen["items"] = items
        done.append(True)

    monkeypatch.setattr(telegram_client, "update_captions", fake_captions)
    monkeypatch.setattr(telegram_client, "delete_file", lambda mid: index.remove(mid))

    res = client.open(
        "/dav/docs/a.txt", method="MOVE",
        headers={"Destination": "http://127.0.0.1:8765/dav/media/renamed.txt"},
    )
    assert res.status_code == 201
    for _ in range(50):
        if done:
            break
        time.sleep(0.02)
    moved = index.find(1)
    assert moved["remote_path"] == "media/renamed.txt"
    assert moved["name"] == "renamed.txt"
    assert seen["items"] == [(1, "media/renamed.txt")]


def test_move_folder_and_overwrite_protection(client, tmp_config, monkeypatch):
    _seed()
    monkeypatch.setattr(telegram_client, "update_captions", lambda items: None)
    monkeypatch.setattr(telegram_client, "delete_file", lambda mid: index.remove(mid))

    res = client.open(
        "/dav/docs", method="MOVE",
        headers={"Destination": "http://127.0.0.1:8765/dav/moved"},
    )
    assert res.status_code == 201
    assert index.find(1)["remote_path"] == "moved/a.txt"
    assert index.find(2)["remote_path"] == "moved/sub/b.bin"

    # Overwrite: F refuses to overwrite an existing target
    res = client.open(
        "/dav/moved", method="MOVE",
        headers={
            "Destination": "http://127.0.0.1:8765/dav/media",
            "Overwrite": "F",
        },
    )
    assert res.status_code == 412
    assert index.find(3)["remote_path"] == "media/c.png"

    # Missing destination parent
    res = client.open(
        "/dav/moved", method="MOVE",
        headers={"Destination": "http://127.0.0.1:8765/dav/no/such/parent"},
    )
    assert res.status_code == 409


def test_copy_file(client, tmp_config, monkeypatch):
    _seed()
    monkeypatch.setattr(
        telegram_client, "download_to_file",
        lambda msg_id, dest: open(dest, "wb").write(b"copied"),
    )

    def fake_upload(path, remote_path=None, encrypted=False, task_id=None):
        index.add(50, remote_path.split("/")[-1], 6, remote_path=remote_path)
        return 50

    monkeypatch.setattr(telegram_client, "upload_file", fake_upload)
    res = client.open(
        "/dav/docs/a.txt", method="COPY",
        headers={"Destination": "http://127.0.0.1:8765/dav/docs/copy.txt"},
    )
    assert res.status_code == 201
    assert index.find(50)["remote_path"] == "docs/copy.txt"
    assert index.find(50)["name"] == "copy.txt"


def test_copy_folder_not_supported(client, tmp_config):
    _seed()
    res = client.open(
        "/dav/docs", method="COPY",
        headers={"Destination": "http://127.0.0.1:8765/dav/other"},
    )
    assert res.status_code == 501


def test_lock_and_unlock(client, tmp_config):
    res = client.open("/dav/docs/a.txt", method="LOCK", data=b"<D:lockinfo xmlns:D='DAV:'/>")
    assert res.status_code == 200
    assert "Lock-Token" in res.headers
    assert "urn:uuid:" in res.data.decode()
    assert client.open("/dav/docs/a.txt", method="UNLOCK").status_code == 204


def test_proppatch_is_accepted(client, tmp_config):
    res = client.open("/dav/docs", method="PROPPATCH", data=b"<D:propertyupdate/>")
    assert res.status_code == 207


def test_dav_remote_gets_basic_challenge(tmp_config, client):
    from zzodrive import config
    config.set_value("ZZODRIVE_ACCESS_TOKEN", "secret-token")
    auth.set_lan_bind(True)
    remote = {"REMOTE_ADDR": "192.168.1.50"}

    res = client.open("/dav/", method="PROPFIND", environ_base=remote)
    assert res.status_code == 401
    assert res.headers["WWW-Authenticate"].startswith("Basic")
    assert "token=" not in res.get_data(as_text=True)

    import base64
    token = base64.b64encode(b"zzodrive:secret-token").decode()
    res = client.open(
        "/dav/", method="PROPFIND", environ_base=remote,
        headers={"Authorization": f"Basic {token}"},
    )
    assert res.status_code == 207


def test_propfind_hides_hidden_folders(client, tmp_config):
    folders.add_empty(".secret")
    folders.add_empty("visible")
    res = client.open("/dav/", method="PROPFIND", headers={"Depth": "1"})
    hrefs = [h for h, _ in _rows(_xml(res))]
    assert "/dav/.secret/" not in hrefs
    assert "/dav/visible/" in hrefs


def test_put_into_folder_path_is_rejected(client, tmp_config):
    folders.add_empty("docs")
    res = client.put("/dav/docs", data=b"x")
    assert res.status_code == 405


def test_get_supports_range_requests(client, tmp_config, monkeypatch):
    _seed()
    monkeypatch.setattr(
        telegram_client, "download_to_file",
        lambda msg_id, dest: open(dest, "wb").write(b"0123456789abcdefghij"),
    )
    res = client.get("/dav/docs/a.txt", headers={"Range": "bytes=0-4"})
    assert res.status_code == 206
    assert res.data == b"01234"
    assert res.headers["Content-Range"].startswith("bytes 0-4/20")


def test_move_folder_into_itself_is_rejected(client, tmp_config):
    _seed()
    res = client.open(
        "/dav/docs", method="MOVE",
        headers={"Destination": "http://127.0.0.1:8765/dav/docs/sub/docs"},
    )
    assert res.status_code == 409
    assert index.find(1)["remote_path"] == "docs/a.txt"
