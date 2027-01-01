"""WebDAV endpoint so zzoDrive can be mounted as a network drive.

Mount URL: http://127.0.0.1:<port>/dav/

The endpoint is intentionally small: it exposes the same virtual folder tree
that the dashboard and Telegram bot use, and delegates all Telegram work to
``telegram_client``. Finder-friendly extras (fake LOCK/UNLOCK, RFC 4918
PROPFIND, .DS_Store filtering) are included.
"""
import mimetypes
import os
import shutil
import tempfile
import threading
import time
import uuid
from datetime import datetime, timezone
from email.utils import formatdate
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit
from xml.sax.saxutils import escape as xml_escape

from flask import Blueprint, Response, request, send_file

from . import config, folders, index, telegram_client

DAV_PREFIX = "/dav"
TEMP_PREFIX = "zzodrive-dav-"

DAV_METHODS = [
    "OPTIONS", "GET", "HEAD", "PUT", "DELETE", "PROPFIND", "PROPPATCH",
    "MKCOL", "COPY", "MOVE", "LOCK", "UNLOCK",
]

# Files macOS creates automatically when browsing a network volume. They are
# hidden and never uploaded to Telegram.
_IGNORED_NAMES = {
    ".DS_Store", ".Trashes", ".Spotlight-V100", ".fseventsd", ".TemporaryItems",
    ".VolumeIcon.icns", "Icon\r", "desktop.ini", "Thumbs.db",
}

webdav_bp = Blueprint("webdav", __name__)


# ---------------------------------------------------------------------------
# Helpers (pure, easy to test)
# ---------------------------------------------------------------------------

def clean_path(raw, already_decoded=True):
    """Normalise a WebDAV path. Returns None for path traversal attempts."""
    if raw is None:
        raw = ""
    if not already_decoded:
        raw = unquote(raw)
    parts = []
    for part in raw.replace("\\", "/").split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            return None
        parts.append(part)
    return "/".join(parts)


def is_hidden(path):
    """True for macOS/Windows metadata files that should not live in the drive."""
    for part in (path or "").split("/"):
        if not part:
            continue
        if part in _IGNORED_NAMES:
            return True
        if part.startswith(".") or part.startswith("._"):
            return True
    return False


def resource_href(path, is_dir=False):
    if not path:
        return DAV_PREFIX + "/"
    encoded = "/".join(quote(part, safe="") for part in path.split("/"))
    return f"{DAV_PREFIX}/{encoded}" + ("/" if is_dir else "")


def _file_path(entry):
    return folders.normalize(entry.get("remote_path") or entry.get("name") or "")


def _all_files_visible():
    return [
        f for f in index.all_files()
        if not is_hidden(_file_path(f))
    ]


def _folder_set(files):
    paths = [_file_path(f) for f in files]
    all_folders = {f for f in folders.all_folders(paths) if not is_hidden(f)}
    for ef in folders.empty_folders():
        norm = folders.normalize(ef)
        if norm and not is_hidden(norm):
            all_folders.add(norm)
    return all_folders


def _child_folders(path, files):
    """Direct child folder names of ``path``, without hidden folders."""
    paths = [_file_path(f) for f in files]
    out = []
    for child in folders.children_of(path, paths):
        full = f"{path}/{child}" if path else child
        if not is_hidden(full):
            out.append(child)
    return out


def _is_folder(path, files):
    if not path:
        return True
    return path in _folder_set(files)


def _find_file(path, files):
    for f in files:
        if _file_path(f) == path:
            return f
    return None


def _find_files(path, files):
    return [f for f in files if _file_path(f) == path]


def _etag(entry):
    raw = entry.get("md5") or f"{entry.get('msg_id')}-{entry.get('size')}"
    return f'"{raw}"'


def _last_modified(entry):
    try:
        return int(entry.get("uploaded_at") or 0)
    except (TypeError, ValueError):
        return 0


def _folder_modified(path, files):
    latest = 0
    prefix = path + "/" if path else ""
    for f in files:
        if not prefix or _file_path(f).startswith(prefix):
            latest = max(latest, _last_modified(f))
    return latest or int(time.time())


def _http_date(ts):
    if ts <= 0:
        ts = int(time.time())
    return formatdate(ts, usegmt=True)


def _iso_date(ts):
    if ts <= 0:
        ts = int(time.time())
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _prop_xml(href, is_dir, name, *, size=0, modified=0, etag=None,
              content_type=None, quota=None):
    props = []
    props.append(
        "<D:resourcetype><D:collection/></D:resourcetype>" if is_dir
        else "<D:resourcetype/>"
    )
    props.append(f"<D:displayname>{xml_escape(name)}</D:displayname>")
    props.append(f"<D:getlastmodified>{xml_escape(_http_date(modified))}</D:getlastmodified>")
    props.append(f"<D:creationdate>{xml_escape(_iso_date(modified))}</D:creationdate>")
    if is_dir:
        props.append("<D:getcontentlength>0</D:getcontentlength>")
        props.append("<D:getcontenttype>httpd/unix-directory</D:getcontenttype>")
    else:
        props.append(f"<D:getcontentlength>{int(size)}</D:getcontentlength>")
        props.append(
            f"<D:getcontenttype>{xml_escape(content_type or 'application/octet-stream')}</D:getcontenttype>"
        )
    if etag:
        props.append(f"<D:getetag>{xml_escape(etag)}</D:getetag>")
    props.append(
        "<D:supportedlock><D:lockentry><D:lockscope><D:exclusive/></D:lockscope>"
        "<D:locktype><D:write/></D:locktype></D:lockentry></D:supportedlock>"
    )
    if is_dir and quota is not None:
        used, available = quota
        props.append(f"<D:quota-used-bytes>{int(used)}</D:quota-used-bytes>")
        props.append(f"<D:quota-available-bytes>{int(available)}</D:quota-available-bytes>")
    return (
        "<D:response>"
        f"<D:href>{xml_escape(href)}</D:href>"
        "<D:propstat><D:prop>"
        + "".join(props)
        + "</D:prop><D:status>HTTP/1.1 200 OK</D:status></D:propstat>"
        "</D:response>"
    )


def _quota(files):
    used = sum(int(f.get("size") or 0) for f in files)
    try:
        available = shutil.disk_usage(str(config.CONFIG_DIR)).free
    except OSError:
        available = 0
    return used, available


def build_propfind(path, depth, files=None):
    """Return (status_code, xml_body) for a PROPFIND request."""
    files = _all_files_visible() if files is None else files
    path = folders.normalize(path)
    if is_hidden(path):
        return 404, None

    quota = _quota(files)
    responses = []

    if path == "":
        responses.append(_prop_xml(
            resource_href("", True), True, "zzoDrive",
            modified=_folder_modified("", files), quota=quota,
        ))
        if depth != "0":
            for child in _child_folders("", files):
                child_path = child
                responses.append(_prop_xml(
                    resource_href(child_path, True), True, child,
                    modified=_folder_modified(child_path, files), quota=quota,
                ))
            for f in sorted(folders.files_in("", files), key=lambda x: _file_path(x).lower()):
                fp = _file_path(f)
                name = fp.rsplit("/", 1)[-1]
                responses.append(_prop_xml(
                    resource_href(fp, False), False, name,
                    size=f.get("size", 0), modified=_last_modified(f),
                    etag=_etag(f),
                    content_type=mimetypes.guess_type(name)[0] or "application/octet-stream",
                ))
    else:
        folder_set = _folder_set(files)
        file_match = _find_file(path, files)
        if path in folder_set:
            name = path.rsplit("/", 1)[-1]
            responses.append(_prop_xml(
                resource_href(path, True), True, name,
                modified=_folder_modified(path, files), quota=quota,
            ))
            if depth != "0":
                for child in _child_folders(path, files):
                    child_path = f"{path}/{child}"
                    responses.append(_prop_xml(
                        resource_href(child_path, True), True, child,
                        modified=_folder_modified(child_path, files), quota=quota,
                    ))
                for f in sorted(folders.files_in(path, files), key=lambda x: _file_path(x).lower()):
                    fp = _file_path(f)
                    fname = fp.rsplit("/", 1)[-1]
                    responses.append(_prop_xml(
                        resource_href(fp, False), False, fname,
                        size=f.get("size", 0), modified=_last_modified(f),
                        etag=_etag(f),
                        content_type=mimetypes.guess_type(fname)[0] or "application/octet-stream",
                    ))
        elif file_match:
            name = path.rsplit("/", 1)[-1]
            responses.append(_prop_xml(
                resource_href(path, False), False, name,
                size=file_match.get("size", 0), modified=_last_modified(file_match),
                etag=_etag(file_match),
                content_type=mimetypes.guess_type(name)[0] or "application/octet-stream",
            ))
        else:
            return 404, None

    xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<D:multistatus xmlns:D="DAV:">' + "".join(responses) + "</D:multistatus>"
    )
    return 207, xml


def _drain_request_body():
    try:
        while request.stream.read(1024 * 1024):
            pass
    except Exception:
        pass


def _body_to_temp():
    fd, tmp_name = tempfile.mkstemp(prefix=TEMP_PREFIX)
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as out:
            while True:
                chunk = request.stream.read(1024 * 1024)
                if not chunk:
                    break
                out.write(chunk)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
    return tmp


def _parse_destination(header):
    if not header:
        return None
    try:
        raw = urlsplit(header).path
    except ValueError:
        return None
    if not raw.startswith(DAV_PREFIX):
        return None
    rel = raw[len(DAV_PREFIX):]
    return clean_path(rel, already_decoded=False)


def _delete_target(path, files):
    """Delete a file or folder (recursively). Returns True if something was deleted."""
    folder_set = _folder_set(files)
    if path in folder_set:
        affected = index.files_in_prefix(path)
        for f in affected:
            telegram_client.delete_file(f["msg_id"])
        data = folders._load()
        data["empty_folders"] = [
            ef for ef in data["empty_folders"]
            if not (ef == path or ef.startswith(path + "/"))
        ]
        folders._save(data)
        return bool(affected) or True

    matches = _find_files(path, files)
    if not matches:
        return False
    for f in matches:
        telegram_client.delete_file(f["msg_id"])
    return True


def _notify_captions(items):
    if not items:
        return

    def _bg():
        try:
            telegram_client.update_captions(items)
        except Exception as e:
            print(f"[webdav captions] {e}")

    threading.Thread(target=_bg, daemon=True).start()


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@webdav_bp.route("/dav", defaults={"path": ""}, methods=DAV_METHODS)
@webdav_bp.route("/dav/", defaults={"path": ""}, methods=DAV_METHODS)
@webdav_bp.route("/dav/<path:path>", methods=DAV_METHODS)
def dav_endpoint(path):
    clean = clean_path(path)
    if clean is None:
        return Response("Invalid path", status=400, mimetype="text/plain")

    method = request.method

    if method == "OPTIONS":
        resp = Response(status=200)
        resp.headers["DAV"] = "1, 2"
        resp.headers["MS-Author-Via"] = "DAV"
        resp.headers["Allow"] = ", ".join(DAV_METHODS)
        resp.headers["Accept-Ranges"] = "bytes"
        return resp

    if method == "PROPFIND":
        depth = (request.headers.get("Depth") or "1").strip().lower()
        if depth not in ("0", "1"):
            depth = "1"
        status, xml = build_propfind(clean, depth)
        if status == 404:
            return Response("Not Found", status=404, mimetype="text/plain")
        resp = Response(xml, status=207, mimetype="application/xml")
        resp.headers["DAV"] = "1, 2"
        return resp

    if method == "PROPPATCH":
        if not clean:
            return Response("Cannot modify root properties", status=403, mimetype="text/plain")
        return Response(
            '<?xml version="1.0" encoding="utf-8"?><D:multistatus xmlns:D="DAV:"/>',
            status=207,
            mimetype="application/xml",
        )

    if method == "LOCK":
        token = f"urn:uuid:{uuid.uuid4()}"
        timeout = request.headers.get("Timeout", "Second-3600")
        body = (
            '<?xml version="1.0" encoding="utf-8"?>'
            '<D:prop xmlns:D="DAV:"><D:lockdiscovery><D:activelock>'
            "<D:locktype><D:write/></D:locktype>"
            "<D:lockscope><D:exclusive/></D:lockscope>"
            "<D:depth>infinity</D:depth>"
            f"<D:timeout>{xml_escape(timeout)}</D:timeout>"
            f"<D:locktoken><D:href>{xml_escape(token)}</D:href></D:locktoken>"
            f"<D:lockroot><D:href>{xml_escape(resource_href(clean, False))}</D:href></D:lockroot>"
            "</D:activelock></D:lockdiscovery></D:prop>"
        )
        resp = Response(body, status=200, mimetype="application/xml")
        resp.headers["Lock-Token"] = f"<{token}>"
        return resp

    if method == "UNLOCK":
        return Response(status=204)

    if method == "MKCOL":
        if not clean:
            return Response("Root already exists", status=405, mimetype="text/plain")
        if is_hidden(clean):
            return Response("Invalid name", status=403, mimetype="text/plain")
        files = _all_files_visible()
        if _is_folder(clean, files) or _find_file(clean, files):
            return Response("Already exists", status=405, mimetype="text/plain")
        parent = clean.rsplit("/", 1)[0] if "/" in clean else ""
        if not _is_folder(parent, files):
            return Response("Parent folder missing", status=409, mimetype="text/plain")
        folders.add_empty(clean)
        return Response(status=201)

    if method == "PUT":
        if not clean:
            return Response("Invalid path", status=405, mimetype="text/plain")
        if is_hidden(clean):
            _drain_request_body()
            return Response(status=201)
        files = _all_files_visible()
        parent = clean.rsplit("/", 1)[0] if "/" in clean else ""
        if not _is_folder(parent, files):
            return Response("Parent folder missing", status=409, mimetype="text/plain")
        if _is_folder(clean, files):
            return Response("A folder with that name exists", status=405, mimetype="text/plain")
        old_matches = _find_files(clean, files)

        tmp = None
        try:
            tmp = _body_to_temp()
            new_id = telegram_client.upload_file(
                tmp, remote_path=clean, encrypted=False
            )
        except Exception as e:
            if tmp is not None:
                tmp.unlink(missing_ok=True)
            return Response(f"Upload failed: {e}", status=500, mimetype="text/plain")

        # The index row created by upload_file() uses the temp filename; fix
        # its name to the real WebDAV filename.
        try:
            index.update_location(
                new_id, clean.rsplit("/", 1)[-1], clean
            )
        except Exception:
            pass

        # Overwrite: remove previous versions after the new upload succeeded.
        for old in old_matches:
            if old.get("msg_id") == new_id:
                continue
            try:
                telegram_client.delete_file(old["msg_id"])
            except Exception as e:
                print(f"[webdav overwrite] {e}")

        tmp.unlink(missing_ok=True)
        resp = Response(status=201)
        resp.headers["ETag"] = f'"{new_id}"'
        return resp

    if method in ("GET", "HEAD"):
        if not clean:
            return Response("Not a file", status=405, mimetype="text/plain")
        files = _all_files_visible()
        matches = _find_files(clean, files)
        if not matches:
            if _is_folder(clean, files):
                return Response("Is a folder", status=405, mimetype="text/plain")
            return Response("Not Found", status=404, mimetype="text/plain")
        entry = matches[0]
        name = clean.rsplit("/", 1)[-1]
        content_type = mimetypes.guess_type(name)[0] or "application/octet-stream"
        etag = _etag(entry)
        modified = _last_modified(entry)

        if method == "HEAD":
            length = entry.get("original_size") or entry.get("size") or 0
            resp = Response(status=200)
            resp.headers["Content-Length"] = str(int(length))
            resp.headers["Content-Type"] = content_type
            resp.headers["ETag"] = etag
            resp.headers["Last-Modified"] = _http_date(modified)
            resp.headers["Accept-Ranges"] = "bytes"
            return resp

        tmp = None
        try:
            fd, tmp_name = tempfile.mkstemp(prefix=TEMP_PREFIX, suffix=Path(name).suffix[:16])
            os.close(fd)
            tmp = Path(tmp_name)
            telegram_client.download_to_file(entry["msg_id"], tmp)
            resp = send_file(
                str(tmp), mimetype=content_type, conditional=True,
                etag=etag.replace('"', ""), last_modified=modified if modified > 0 else None,
            )
            resp.headers["ETag"] = etag
            resp.headers["Accept-Ranges"] = "bytes"
            resp.call_on_close(lambda p=tmp: Path(p).unlink(missing_ok=True))
            return resp
        except Exception as e:
            if tmp is not None:
                tmp.unlink(missing_ok=True)
            return Response(f"Download failed: {e}", status=500, mimetype="text/plain")

    if method == "DELETE":
        if not clean:
            return Response("Cannot delete root", status=403, mimetype="text/plain")
        files = _all_files_visible()
        if not _is_folder(clean, files) and not _find_file(clean, files):
            return Response("Not Found", status=404, mimetype="text/plain")
        try:
            _delete_target(clean, files)
        except Exception as e:
            return Response(f"Delete failed: {e}", status=500, mimetype="text/plain")
        return Response(status=204)

    if method == "MOVE":
        return _handle_move(clean)

    if method == "COPY":
        return _handle_copy(clean)

    return Response("Method not allowed", status=405, mimetype="text/plain")


def _handle_move(src):
    if not src:
        return Response("Cannot move root", status=403, mimetype="text/plain")
    dest = _parse_destination(request.headers.get("Destination", ""))
    if dest is None or not dest:
        return Response("Invalid Destination header", status=400, mimetype="text/plain")
    if is_hidden(dest):
        return Response("Invalid destination", status=403, mimetype="text/plain")
    if dest == src:
        return Response(status=204)

    files = _all_files_visible()
    folder_set = _folder_set(files)
    src_is_folder = src in folder_set
    src_file_matches = _find_files(src, files)
    if not src_is_folder and not src_file_matches:
        return Response("Not Found", status=404, mimetype="text/plain")

    if src_is_folder and dest.startswith(src + "/"):
        return Response("Cannot move a folder into itself", status=409, mimetype="text/plain")

    # Destination parent must exist.
    dest_parent = dest.rsplit("/", 1)[0] if "/" in dest else ""
    if not _is_folder(dest_parent, files):
        return Response("Destination parent missing", status=409, mimetype="text/plain")

    # Overwrite handling.
    dest_exists = dest in folder_set or bool(_find_files(dest, files))
    if dest_exists:
        if (request.headers.get("Overwrite") or "T").upper() == "F":
            return Response("Destination exists", status=412, mimetype="text/plain")
        try:
            _delete_target(dest, files)
        except Exception as e:
            return Response(f"Overwrite failed: {e}", status=500, mimetype="text/plain")
        files = _all_files_visible()

    affected = []
    try:
        if src_is_folder:
            prefix = src + "/"
            for f in files:
                fp = _file_path(f)
                if fp.startswith(prefix):
                    new_path = dest + fp[len(src):]
                    index.update_remote_path(f["msg_id"], new_path)
                    if f.get("chunks"):
                        for i, cid in enumerate(f["chunks"]):
                            affected.append((cid, f"{new_path}.part{i+1:03d}"))
                    else:
                        affected.append((f["msg_id"], new_path))
            folders.rename_empty(src, dest)
        else:
            new_name = dest.rsplit("/", 1)[-1]
            for f in src_file_matches:
                index.update_location(f["msg_id"], new_name, dest)
                if f.get("chunks"):
                    for i, cid in enumerate(f["chunks"]):
                        affected.append((cid, f"{dest}.part{i+1:03d}"))
                else:
                    affected.append((f["msg_id"], dest))
    except Exception as e:
        return Response(f"Move failed: {e}", status=500, mimetype="text/plain")

    _notify_captions(affected)
    return Response(status=201)


def _handle_copy(src):
    if not src:
        return Response("Cannot copy root", status=403, mimetype="text/plain")
    dest = _parse_destination(request.headers.get("Destination", ""))
    if dest is None or not dest:
        return Response("Invalid Destination header", status=400, mimetype="text/plain")
    if is_hidden(dest):
        return Response("Invalid destination", status=403, mimetype="text/plain")
    if dest == src:
        return Response(status=204)

    files = _all_files_visible()
    folder_set = _folder_set(files)
    if src in folder_set:
        return Response("Copying folders is not supported", status=501, mimetype="text/plain")
    matches = _find_files(src, files)
    if not matches:
        return Response("Not Found", status=404, mimetype="text/plain")

    dest_parent = dest.rsplit("/", 1)[0] if "/" in dest else ""
    if not _is_folder(dest_parent, files):
        return Response("Destination parent missing", status=409, mimetype="text/plain")

    dest_exists = dest in folder_set or bool(_find_files(dest, files))
    if dest_exists:
        if (request.headers.get("Overwrite") or "T").upper() == "F":
            return Response("Destination exists", status=412, mimetype="text/plain")
        try:
            _delete_target(dest, files)
        except Exception as e:
            return Response(f"Overwrite failed: {e}", status=500, mimetype="text/plain")

    entry = matches[0]
    dest_name = dest.rsplit("/", 1)[-1]
    temp_dir = None
    try:
        temp_dir = Path(tempfile.mkdtemp(prefix=TEMP_PREFIX))
        tmp_file = temp_dir / dest_name
        telegram_client.download_to_file(entry["msg_id"], tmp_file)
        new_id = telegram_client.upload_file(
            tmp_file, remote_path=dest, encrypted=False
        )
        try:
            index.update_location(new_id, dest_name, dest)
        except Exception:
            pass
        return Response(status=201)
    except Exception as e:
        return Response(f"Copy failed: {e}", status=500, mimetype="text/plain")
    finally:
        if temp_dir is not None:
            shutil.rmtree(temp_dir, ignore_errors=True)
