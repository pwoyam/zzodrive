"""Local file index using SQLite with WAL mode.

Keeps the same API as the old JSON-based index:
    load, save, add, remove, find, all_files, stats
"""
import json
import os
import re
import shutil
import sqlite3
import threading
import time
from pathlib import Path

from . import config

INDEX_DB = config.CONFIG_DIR / "index.db"
INDEX_JSON = config.CONFIG_DIR / "index.json"
_LOCK = threading.RLock()

# Automatic snapshots of the index live next to the database. They contain
# only Telegram message ids and metadata (never file contents or secrets).
BACKUP_DIR_NAME = "backups"
BACKUP_KEEP = 20
BACKUP_INTERVAL = 600  # seconds between automatic backups triggered by changes
_last_backup_at = 0.0


def _ensure_dir():
    config.CONFIG_DIR.mkdir(parents=True, exist_ok=True)


def _connect():
    conn = sqlite3.connect(str(INDEX_DB), check_same_thread=False, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA cache_size=-64000")
    conn.execute("PRAGMA busy_timeout=10000")
    conn.execute("PRAGMA temp_store=MEMORY")
    return conn


def _init_schema(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS files (
            msg_id        INTEGER PRIMARY KEY,
            name          TEXT    NOT NULL,
            size          INTEGER NOT NULL,
            original_size INTEGER,
            remote_path   TEXT,
            md5           TEXT,
            encrypted     INTEGER NOT NULL DEFAULT 0,
            uploaded_at   INTEGER NOT NULL,
            chunks        TEXT,
            names_encrypted INTEGER NOT NULL DEFAULT 0,
            deleted_at    INTEGER
        )
    """)
    # Migrate databases created before trash/version/name-encryption support.
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(files)").fetchall()}
    if "names_encrypted" not in cols:
        conn.execute("ALTER TABLE files ADD COLUMN names_encrypted INTEGER NOT NULL DEFAULT 0")
    if "deleted_at" not in cols:
        conn.execute("ALTER TABLE files ADD COLUMN deleted_at INTEGER")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_name   ON files(name)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_rpath  ON files(remote_path)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_up_at  ON files(uploaded_at)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_enc    ON files(encrypted)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_del    ON files(deleted_at)")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS versions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            msg_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            size INTEGER NOT NULL,
            original_size INTEGER,
            remote_path TEXT,
            md5 TEXT,
            encrypted INTEGER NOT NULL DEFAULT 0,
            names_encrypted INTEGER NOT NULL DEFAULT 0,
            uploaded_at INTEGER NOT NULL,
            chunks TEXT,
            replaced_at INTEGER NOT NULL,
            replaced_by INTEGER
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_ver_path ON versions(remote_path)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_ver_msg  ON versions(msg_id)")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS shares (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            token TEXT NOT NULL UNIQUE,
            msg_id INTEGER NOT NULL,
            created_at INTEGER NOT NULL,
            expires_at INTEGER,
            code_hash TEXT,
            downloads INTEGER NOT NULL DEFAULT 0,
            max_downloads INTEGER
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_share_msg ON shares(msg_id)")
    conn.commit()


def _row_to_dict(row):
    if row is None:
        return None
    keys = row.keys()
    d = {
        "msg_id": row["msg_id"],
        "name": row["name"],
        "size": row["size"],
        "original_size": row["original_size"] if row["original_size"] is not None else row["size"],
        "remote_path": row["remote_path"] or row["name"],
        "md5": row["md5"],
        "encrypted": bool(row["encrypted"]),
        "uploaded_at": row["uploaded_at"],
    }
    if "names_encrypted" in keys:
        d["names_encrypted"] = bool(row["names_encrypted"])
    if "deleted_at" in keys:
        d["deleted_at"] = row["deleted_at"]
    if "id" in keys:
        d["version_id"] = row["id"]
    if "replaced_at" in keys:
        d["replaced_at"] = row["replaced_at"]
    if "replaced_by" in keys:
        d["replaced_by"] = row["replaced_by"]
    if row["chunks"]:
        try:
            d["chunks"] = json.loads(row["chunks"])
        except (json.JSONDecodeError, TypeError):
            pass
    return d


def _migrate_from_json(conn):
    if not INDEX_JSON.exists():
        return
    cur = conn.execute("SELECT COUNT(*) AS n FROM files")
    if cur.fetchone()["n"] > 0:
        return
    try:
        with open(INDEX_JSON, encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, IOError):
        return
    files = data.get("files", [])
    if not files:
        return
    for f in files:
        chunks_json = None
        if f.get("chunks"):
            chunks_json = json.dumps(f["chunks"])
        conn.execute("""
            INSERT OR REPLACE INTO files
            (msg_id, name, size, original_size, remote_path, md5,
             encrypted, uploaded_at, chunks, names_encrypted, deleted_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)
        """, (
            f["msg_id"],
            f["name"],
            f["size"],
            f.get("original_size", f["size"]),
            f.get("remote_path", f["name"]),
            f.get("md5"),
            1 if f.get("encrypted") else 0,
            f.get("uploaded_at", int(time.time())),
            chunks_json,
            1 if f.get("names_encrypted") else 0,
        ))
    conn.commit()
    try:
        bak = INDEX_JSON.with_suffix(".json.migrated")
        INDEX_JSON.rename(bak)
    except OSError:
        pass
    print("[index] migrated " + str(len(files)) + " files from index.json to SQLite")


_initialized = False


def _get_conn():
    global _initialized
    _ensure_dir()
    conn = _connect()
    if not _initialized:
        _init_schema(conn)
        _migrate_from_json(conn)
        _initialized = True
    else:
        _init_schema(conn)
    return conn


def load(include_deleted=False):
    with _LOCK:
        conn = _get_conn()
        try:
            sql = "SELECT * FROM files"
            if not include_deleted:
                sql += " WHERE deleted_at IS NULL"
            sql += " ORDER BY uploaded_at ASC"
            rows = conn.execute(sql).fetchall()
            return {"files": [_row_to_dict(r) for r in rows]}
        finally:
            conn.close()


def backup_dir():
    return config.CONFIG_DIR / BACKUP_DIR_NAME


def _prune_backups(keep=BACKUP_KEEP):
    """Keep only the newest `keep` index-*.db snapshots (and their folders.json copies)."""
    bdir = backup_dir()
    if not bdir.is_dir():
        return
    snaps = sorted(bdir.glob("index-*.db"), key=lambda p: (p.stat().st_mtime, p.name))
    for old in snaps[:-keep] if keep > 0 else snaps:
        try:
            old.unlink()
        except OSError:
            pass
        sibling = old.with_suffix(".folders.json")
        try:
            if sibling.exists():
                sibling.unlink()
        except OSError:
            pass


def backup(reason="manual", keep=BACKUP_KEEP):
    """Write a consistent snapshot of index.db (+ folders.json) into backups/.

    Uses SQLite's online backup API so it is safe while other requests are
    writing. Returns the path of the snapshot.
    """
    global _last_backup_at
    with _LOCK:
        _ensure_dir()
        bdir = backup_dir()
        bdir.mkdir(parents=True, exist_ok=True)
        safe_reason = re.sub(r"[^A-Za-z0-9_-]", "", reason or "auto")[:24] or "auto"
        stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime())
        dest = bdir / f"index-{stamp}-{safe_reason}.db"
        n = 1
        while dest.exists():
            n += 1
            dest = bdir / f"index-{stamp}-{safe_reason}-{n}.db"

        conn = _get_conn()
        try:
            bconn = sqlite3.connect(str(dest))
            try:
                conn.backup(bconn)
            finally:
                bconn.close()
        finally:
            conn.close()

        try:
            dest.chmod(0o600)
        except OSError:
            pass

        folders_file = config.CONFIG_DIR / "folders.json"
        if folders_file.exists():
            try:
                sibling = dest.with_suffix(".folders.json")
                shutil.copy2(folders_file, sibling)
                sibling.chmod(0o600)
            except OSError:
                pass

        _prune_backups(keep)
        _last_backup_at = time.time()
        return dest


def _maybe_auto_backup():
    """Create an automatic snapshot at most every BACKUP_INTERVAL seconds."""
    if time.time() - _last_backup_at < BACKUP_INTERVAL:
        return None
    try:
        return backup("auto")
    except Exception as e:  # never let a backup failure break a file operation
        print(f"[index] auto backup failed: {e}")
        return None


def list_backups():
    """List snapshots newest first: name, size, created_at (epoch seconds)."""
    bdir = backup_dir()
    if not bdir.is_dir():
        return []
    out = []
    for p in bdir.glob("index-*.db"):
        try:
            st = p.stat()
        except OSError:
            continue
        out.append({"name": p.name, "size": st.st_size, "created_at": int(st.st_mtime)})
    out.sort(key=lambda b: (b["created_at"], b["name"]), reverse=True)
    return out


def export_data():
    """Return a portable JSON-serialisable snapshot of the whole index."""
    with _LOCK:
        files = all_files()
        empty_folders = []
        folders_file = config.CONFIG_DIR / "folders.json"
        if folders_file.exists():
            try:
                raw = json.loads(folders_file.read_text(encoding="utf-8"))
                empty_folders = [
                    str(f).strip("/") for f in raw.get("empty_folders", [])
                    if isinstance(f, str) and f.strip("/")
                ]
            except (OSError, ValueError, AttributeError):
                empty_folders = []
        return {
            "format": "zzodrive-index",
            "version": 1,
            "exported_at": int(time.time()),
            "files": files,
            "empty_folders": empty_folders,
        }


def _validate_import_entry(raw):
    """Validate and normalise one file entry from an exported index."""
    if not isinstance(raw, dict):
        raise ValueError("Each file entry must be a JSON object")
    try:
        msg_id = int(raw["msg_id"])
        size = int(raw["size"])
    except (KeyError, TypeError, ValueError):
        raise ValueError("Each file entry needs a numeric msg_id and size")
    name = str(raw.get("name") or "").strip()
    if msg_id <= 0 or size < 0 or not name:
        raise ValueError("Invalid file entry (msg_id, name or size)")

    remote_path = str(raw.get("remote_path") or name).strip("/") or name
    original_size = raw.get("original_size")
    try:
        original_size = int(original_size) if original_size is not None else size
    except (TypeError, ValueError):
        original_size = size

    uploaded_at = raw.get("uploaded_at")
    try:
        uploaded_at = int(uploaded_at) if uploaded_at is not None else int(time.time())
    except (TypeError, ValueError):
        uploaded_at = int(time.time())

    chunks = raw.get("chunks")
    if chunks is not None:
        if not isinstance(chunks, list) or not all(
            isinstance(c, int) and not isinstance(c, bool) and c > 0 for c in chunks
        ):
            raise ValueError("Invalid chunks list in file entry")
        if not chunks:
            chunks = None

    md5 = raw.get("md5")
    if md5 is not None and not isinstance(md5, str):
        md5 = str(md5)

    return {
        "msg_id": msg_id,
        "name": name,
        "size": size,
        "original_size": original_size,
        "remote_path": remote_path,
        "md5": md5,
        "encrypted": bool(raw.get("encrypted")),
        "names_encrypted": bool(raw.get("names_encrypted")),
        "uploaded_at": max(0, uploaded_at),
        "chunks": chunks,
    }


def import_data(data, mode="merge"):
    """Import a JSON snapshot produced by export_data().

    mode="merge"   -> upsert entries, union empty folders (safe).
    mode="replace" -> snapshot current state first, then replace everything.
    Returns {"mode", "imported", "replaced", "backup"}.
    """
    if mode not in ("merge", "replace"):
        raise ValueError("mode must be 'merge' or 'replace'")
    if not isinstance(data, dict) or not isinstance(data.get("files"), list):
        raise ValueError("Not a zzoDrive index file (missing 'files' list)")

    entries = [_validate_import_entry(f) for f in data["files"]]

    raw_folders = data.get("empty_folders") or []
    if not isinstance(raw_folders, list):
        raise ValueError("empty_folders must be a list")
    incoming_folders = []
    for f in raw_folders:
        if isinstance(f, str):
            norm = "/".join(part for part in f.split("/") if part)
            if norm and norm not in incoming_folders:
                incoming_folders.append(norm)

    backup_path = None
    with _LOCK:
        if mode == "replace":
            backup_path = backup("before-import")
        conn = _get_conn()
        try:
            if mode == "replace":
                conn.execute("DELETE FROM files")
            for e in entries:
                conn.execute("""
                    INSERT OR REPLACE INTO files
                    (msg_id, name, size, original_size, remote_path, md5,
                     encrypted, uploaded_at, chunks, names_encrypted, deleted_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)
                """, (
                    e["msg_id"], e["name"], e["size"], e["original_size"],
                    e["remote_path"], e["md5"], 1 if e["encrypted"] else 0,
                    e["uploaded_at"],
                    json.dumps(e["chunks"]) if e["chunks"] else None,
                    1 if e.get("names_encrypted") else 0,
                ))
            conn.commit()
        finally:
            conn.close()

        # Empty folders are stored in folders.json next to the database.
        folders_path = config.CONFIG_DIR / "folders.json"
        existing = []
        if mode == "merge" and folders_path.exists():
            try:
                existing = json.loads(folders_path.read_text(encoding="utf-8")).get("empty_folders", [])
            except (OSError, ValueError, AttributeError):
                existing = []
        if mode == "replace":
            merged = incoming_folders
        else:
            merged = list(existing)
            for f in incoming_folders:
                if f not in merged:
                    merged.append(f)
        if merged or folders_path.exists():
            config.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            folders_path.write_text(
                json.dumps({"empty_folders": merged}, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
        _maybe_auto_backup()

    return {
        "mode": mode,
        "imported": len(entries),
        "replaced": mode == "replace",
        "backup": backup_path.name if backup_path else None,
    }


def clear():
    """Remove all entries. Safe and explicit replacement for save({"files": []})."""
    with _LOCK:
        conn = _get_conn()
        try:
            conn.execute("DELETE FROM files")
            conn.commit()
        finally:
            conn.close()


def save(idx):
    """DEPRECATED — replace entire table state.

    Only intended for reset/migration. For adding/removing a single file,
    use add() / remove() / clear() instead. Calling save() concurrently with
    add() can drop the newly-added row if the caller built `idx` from an
    older load() snapshot (audit bug #3).
    """
    with _LOCK:
        conn = _get_conn()
        try:
            conn.execute("BEGIN")
            conn.execute("DELETE FROM files")
            for f in idx.get("files", []):
                chunks_json = None
                if f.get("chunks"):
                    chunks_json = json.dumps(f["chunks"])
                conn.execute("""
                    INSERT OR REPLACE INTO files
                    (msg_id, name, size, original_size, remote_path, md5,
                     encrypted, uploaded_at, chunks, names_encrypted, deleted_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)
                """, (
                    f["msg_id"], f["name"], f["size"],
                    f.get("original_size", f["size"]),
                    f.get("remote_path", f["name"]),
                    f.get("md5"),
                    1 if f.get("encrypted") else 0,
                    f.get("uploaded_at", int(time.time())),
                    chunks_json,
                    1 if f.get("names_encrypted") else 0,
                ))
            conn.commit()
        finally:
            conn.close()


def add(msg_id, name, size, remote_path=None, md5=None,
        encrypted=False, original_size=None, chunks=None,
        names_encrypted=False, uploaded_at=None):
    with _LOCK:
        conn = _get_conn()
        try:
            chunks_json = None
            if chunks:
                chunks_json = json.dumps(chunks)
            conn.execute("""
                INSERT OR REPLACE INTO files
                (msg_id, name, size, original_size, remote_path, md5,
                 encrypted, uploaded_at, chunks, names_encrypted, deleted_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)
            """, (
                msg_id, name, size,
                original_size if original_size is not None else size,
                remote_path or name,
                md5,
                1 if encrypted else 0,
                int(uploaded_at if uploaded_at is not None else time.time()),
                chunks_json,
                1 if names_encrypted else 0,
            ))
            conn.commit()
        finally:
            conn.close()
        _maybe_auto_backup()


def remove(msg_id):
    with _LOCK:
        conn = _get_conn()
        try:
            conn.execute("DELETE FROM files WHERE msg_id = ?", (msg_id,))
            conn.commit()
        finally:
            conn.close()
        _maybe_auto_backup()


def update_remote_path(msg_id, new_path):
    """Atomically update remote_path of a single row (no full-table rewrite)."""
    with _LOCK:
        conn = _get_conn()
        try:
            conn.execute(
                "UPDATE files SET remote_path = ? WHERE msg_id = ?",
                (new_path, msg_id),
            )
            conn.commit()
        finally:
            conn.close()
        _maybe_auto_backup()


def update_location(msg_id, name, new_path):
    """Atomically rename a file: update both its display name and remote_path."""
    with _LOCK:
        conn = _get_conn()
        try:
            conn.execute(
                "UPDATE files SET name = ?, remote_path = ? WHERE msg_id = ?",
                (name, new_path, msg_id),
            )
            conn.commit()
        finally:
            conn.close()
        _maybe_auto_backup()


def find(msg_id):
    with _LOCK:
        conn = _get_conn()
        try:
            row = conn.execute(
                "SELECT * FROM files WHERE msg_id = ?", (msg_id,)
            ).fetchone()
            return _row_to_dict(row)
        finally:
            conn.close()


def find_any(msg_id):
    """Find an entry in the active index, trash, or version history."""
    entry = find(msg_id)
    if entry:
        return entry
    with _LOCK:
        conn = _get_conn()
        try:
            row = conn.execute(
                "SELECT * FROM versions WHERE msg_id = ? ORDER BY id DESC LIMIT 1",
                (msg_id,),
            ).fetchone()
            return _row_to_dict(row)
        finally:
            conn.close()


def all_files(include_deleted=False):
    with _LOCK:
        return load(include_deleted=include_deleted)["files"]


def trash_count():
    with _LOCK:
        conn = _get_conn()
        try:
            row = conn.execute(
                "SELECT COUNT(*) AS n FROM files WHERE deleted_at IS NOT NULL"
            ).fetchone()
            return row["n"]
        finally:
            conn.close()


def list_trash():
    with _LOCK:
        conn = _get_conn()
        try:
            rows = conn.execute(
                "SELECT * FROM files WHERE deleted_at IS NOT NULL "
                "ORDER BY deleted_at DESC"
            ).fetchall()
            return [_row_to_dict(r) for r in rows]
        finally:
            conn.close()


def trash(msg_id, deleted_at=None):
    """Soft-delete a file (move it to Trash). Returns True if it was active."""
    ts = int(deleted_at if deleted_at is not None else time.time())
    with _LOCK:
        conn = _get_conn()
        try:
            cur = conn.execute(
                "UPDATE files SET deleted_at = ? WHERE msg_id = ? AND deleted_at IS NULL",
                (ts, msg_id),
            )
            conn.commit()
            changed = cur.rowcount > 0
        finally:
            conn.close()
        if changed:
            _maybe_auto_backup()
        return changed


def trash_prefix(prefix):
    """Soft-delete all active files under a folder path. Returns count."""
    prefix = (prefix or "").strip("/")
    ts = int(time.time())
    if prefix:
        pat = prefix + "/%"
        where = "remote_path LIKE ? AND deleted_at IS NULL"
        arg = pat
    else:
        where = "deleted_at IS NULL"
        arg = None
    with _LOCK:
        conn = _get_conn()
        try:
            sql = f"UPDATE files SET deleted_at = ? WHERE {where}"
            params = (ts,) if arg is None else (ts, arg)
            cur = conn.execute(sql, params)
            conn.commit()
            changed = cur.rowcount
        finally:
            conn.close()
        if changed:
            _maybe_auto_backup()
        return changed


def restore(msg_id):
    """Restore a trashed file. If its path is now taken, adds a suffix.

    Returns the restored entry (with possibly updated path) or None.
    """
    with _LOCK:
        conn = _get_conn()
        try:
            row = conn.execute(
                "SELECT * FROM files WHERE msg_id = ? AND deleted_at IS NOT NULL",
                (msg_id,),
            ).fetchone()
            if row is None:
                return None
            entry = _row_to_dict(row)
            path = entry.get("remote_path") or entry.get("name") or f"file_{msg_id}"
            taken = conn.execute(
                "SELECT 1 FROM files WHERE remote_path = ? AND msg_id != ? "
                "AND deleted_at IS NULL",
                (path, msg_id),
            ).fetchone()
            if taken:
                parent = path.rsplit("/", 1)[0] if "/" in path else ""
                base = path.rsplit("/", 1)[-1]
                stem, dot, ext = base.rpartition(".")
                if not dot:
                    stem, ext = base, ""
                n = 1
                while True:
                    suffix = f" (restored{'' if n == 1 else ' ' + str(n)})"
                    candidate_name = stem + suffix + (("." + ext) if dot else "")
                    candidate = (parent + "/" + candidate_name) if parent else candidate_name
                    exists = conn.execute(
                        "SELECT 1 FROM files WHERE remote_path = ? AND msg_id != ? "
                        "AND deleted_at IS NULL",
                        (candidate, msg_id),
                    ).fetchone()
                    if not exists:
                        break
                    n += 1
                path = candidate
                name = candidate_name
            else:
                name = entry.get("name") or path.rsplit("/", 1)[-1]
            conn.execute(
                "UPDATE files SET deleted_at = NULL, remote_path = ?, name = ? WHERE msg_id = ?",
                (path, name, msg_id),
            )
            conn.commit()
            restored = _row_to_dict(
                conn.execute("SELECT * FROM files WHERE msg_id = ?", (msg_id,)).fetchone()
            )
        finally:
            conn.close()
        _maybe_auto_backup()
        return restored


def expired_trash(days=30, now=None):
    cutoff = int((now if now is not None else time.time()) - days * 86400)
    with _LOCK:
        conn = _get_conn()
        try:
            rows = conn.execute(
                "SELECT * FROM files WHERE deleted_at IS NOT NULL AND deleted_at <= ? "
                "ORDER BY deleted_at ASC",
                (cutoff,),
            ).fetchall()
            return [_row_to_dict(r) for r in rows]
        finally:
            conn.close()


# ---------- File versions ----------

def move_to_versions(msg_id, replaced_by=None):
    """Move an active index row into version history (Telegram messages stay)."""
    with _LOCK:
        conn = _get_conn()
        try:
            row = conn.execute(
                "SELECT * FROM files WHERE msg_id = ?", (msg_id,)
            ).fetchone()
            if row is None:
                return None
            cur = conn.execute("""
                INSERT INTO versions
                (msg_id, name, size, original_size, remote_path, md5,
                 encrypted, names_encrypted, uploaded_at, chunks, replaced_at, replaced_by)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                row["msg_id"], row["name"], row["size"], row["original_size"],
                row["remote_path"], row["md5"], row["encrypted"],
                row["names_encrypted"], row["uploaded_at"], row["chunks"],
                int(time.time()), replaced_by,
            ))
            vid = cur.lastrowid
            conn.execute("DELETE FROM files WHERE msg_id = ?", (msg_id,))
            conn.commit()
            return vid
        finally:
            conn.close()


def list_versions(remote_path):
    path = (remote_path or "").strip("/")
    with _LOCK:
        conn = _get_conn()
        try:
            rows = conn.execute(
                "SELECT * FROM versions WHERE remote_path = ? ORDER BY id DESC",
                (path,),
            ).fetchall()
            return [_row_to_dict(r) for r in rows]
        finally:
            conn.close()


def get_version(version_id):
    with _LOCK:
        conn = _get_conn()
        try:
            row = conn.execute(
                "SELECT * FROM versions WHERE id = ?", (version_id,)
            ).fetchone()
            return _row_to_dict(row)
        finally:
            conn.close()


def restore_version(version_id):
    """Swap a historical version back into the active index.

    The current active file at that path (if any) is moved into versions.
    Returns the restored active entry, or None if the version is missing.
    """
    with _LOCK:
        conn = _get_conn()
        try:
            vrow = conn.execute(
                "SELECT * FROM versions WHERE id = ?", (version_id,)
            ).fetchone()
            if vrow is None:
                return None
            v = _row_to_dict(vrow)
            path = v.get("remote_path") or v.get("name")
            cur = conn.execute(
                "SELECT * FROM files WHERE remote_path = ? AND deleted_at IS NULL "
                "AND msg_id != ?",
                (path, v["msg_id"]),
            ).fetchone()
            if cur is not None:
                cur_d = _row_to_dict(cur)
                conn.execute("""
                    INSERT INTO versions
                    (msg_id, name, size, original_size, remote_path, md5,
                     encrypted, names_encrypted, uploaded_at, chunks, replaced_at, replaced_by)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    cur_d["msg_id"], cur_d["name"], cur_d["size"], cur_d["original_size"],
                    cur_d["remote_path"], cur_d["md5"], 1 if cur_d.get("encrypted") else 0,
                    1 if cur_d.get("names_encrypted") else 0, cur_d["uploaded_at"],
                    json.dumps(cur_d["chunks"]) if cur_d.get("chunks") else None,
                    int(time.time()), v["msg_id"],
                ))
                conn.execute("DELETE FROM files WHERE msg_id = ?", (cur_d["msg_id"],))
            # Remove any active/trashed duplicate with the same msg_id.
            conn.execute("DELETE FROM files WHERE msg_id = ?", (v["msg_id"],))
            conn.execute("""
                INSERT INTO files
                (msg_id, name, size, original_size, remote_path, md5,
                 encrypted, uploaded_at, chunks, names_encrypted, deleted_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)
            """, (
                v["msg_id"], v["name"], v["size"], v["original_size"],
                v["remote_path"], v["md5"], 1 if v.get("encrypted") else 0,
                v["uploaded_at"],
                json.dumps(v["chunks"]) if v.get("chunks") else None,
                1 if v.get("names_encrypted") else 0,
            ))
            conn.execute("DELETE FROM versions WHERE id = ?", (version_id,))
            conn.commit()
            restored = _row_to_dict(
                conn.execute("SELECT * FROM files WHERE msg_id = ?", (v["msg_id"],)).fetchone()
            )
        finally:
            conn.close()
        _maybe_auto_backup()
        return restored


def delete_version(version_id):
    with _LOCK:
        conn = _get_conn()
        try:
            row = conn.execute(
                "SELECT * FROM versions WHERE id = ?", (version_id,)
            ).fetchone()
            if row is None:
                return None
            entry = _row_to_dict(row)
            conn.execute("DELETE FROM versions WHERE id = ?", (version_id,))
            conn.commit()
            return entry
        finally:
            conn.close()


def prune_versions(remote_path, keep=5):
    """Keep newest `keep` versions for a path; return removed entries to purge."""
    path = (remote_path or "").strip("/")
    removed = []
    with _LOCK:
        conn = _get_conn()
        try:
            rows = conn.execute(
                "SELECT * FROM versions WHERE remote_path = ? ORDER BY id DESC",
                (path,),
            ).fetchall()
            for row in rows[keep:]:
                removed.append(_row_to_dict(row))
                conn.execute("DELETE FROM versions WHERE id = ?", (row["id"],))
            conn.commit()
        finally:
            conn.close()
    return removed


def stats():
    with _LOCK:
        conn = _get_conn()
        try:
            row = conn.execute("""
                SELECT COUNT(*) AS n,
                       COALESCE(SUM(size), 0) AS total,
                       COALESCE(SUM(encrypted), 0) AS enc
                FROM files
                WHERE deleted_at IS NULL
            """).fetchone()
            return {
                "count": row["n"],
                "total_size": row["total"],
                "encrypted": row["enc"],
            }
        finally:
            conn.close()


def search(q):
    if not q:
        return all_files()
    like = "%" + q + "%"
    with _LOCK:
        conn = _get_conn()
        try:
            rows = conn.execute("""
                SELECT * FROM files
                WHERE deleted_at IS NULL AND (name LIKE ? OR remote_path LIKE ?)
                ORDER BY uploaded_at DESC
            """, (like, like)).fetchall()
            return [_row_to_dict(r) for r in rows]
        finally:
            conn.close()


def files_in_prefix(prefix):
    if prefix:
        pat = prefix.rstrip("/") + "/%"
    else:
        pat = "%"
    with _LOCK:
        conn = _get_conn()
        try:
            rows = conn.execute("""
                SELECT * FROM files
                WHERE deleted_at IS NULL AND remote_path LIKE ?
                ORDER BY remote_path ASC
            """, (pat,)).fetchall()
            return [_row_to_dict(r) for r in rows]
        finally:
            conn.close()


def update_names_encrypted(msg_id, value=True):
    with _LOCK:
        conn = _get_conn()
        try:
            conn.execute(
                "UPDATE files SET names_encrypted = ? WHERE msg_id = ?",
                (1 if value else 0, msg_id),
            )
            conn.commit()
        finally:
            conn.close()
