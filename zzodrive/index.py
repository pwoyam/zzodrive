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
            chunks        TEXT
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_name   ON files(name)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_rpath  ON files(remote_path)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_up_at  ON files(uploaded_at)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_enc    ON files(encrypted)")
    conn.commit()


def _row_to_dict(row):
    if row is None:
        return None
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
             encrypted, uploaded_at, chunks)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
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


def load():
    with _LOCK:
        conn = _get_conn()
        try:
            rows = conn.execute(
                "SELECT * FROM files ORDER BY uploaded_at ASC"
            ).fetchall()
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
                     encrypted, uploaded_at, chunks)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    e["msg_id"], e["name"], e["size"], e["original_size"],
                    e["remote_path"], e["md5"], 1 if e["encrypted"] else 0,
                    e["uploaded_at"],
                    json.dumps(e["chunks"]) if e["chunks"] else None,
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
                     encrypted, uploaded_at, chunks)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    f["msg_id"], f["name"], f["size"],
                    f.get("original_size", f["size"]),
                    f.get("remote_path", f["name"]),
                    f.get("md5"),
                    1 if f.get("encrypted") else 0,
                    f.get("uploaded_at", int(time.time())),
                    chunks_json,
                ))
            conn.commit()
        finally:
            conn.close()


def add(msg_id, name, size, remote_path=None, md5=None,
        encrypted=False, original_size=None, chunks=None):
    with _LOCK:
        conn = _get_conn()
        try:
            chunks_json = None
            if chunks:
                chunks_json = json.dumps(chunks)
            conn.execute("""
                INSERT OR REPLACE INTO files
                (msg_id, name, size, original_size, remote_path, md5,
                 encrypted, uploaded_at, chunks)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                msg_id, name, size,
                original_size if original_size is not None else size,
                remote_path or name,
                md5,
                1 if encrypted else 0,
                int(time.time()),
                chunks_json,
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


def all_files():
    with _LOCK:
        return load()["files"]


def stats():
    with _LOCK:
        conn = _get_conn()
        try:
            row = conn.execute("""
                SELECT COUNT(*) AS n,
                       COALESCE(SUM(size), 0) AS total,
                       COALESCE(SUM(encrypted), 0) AS enc
                FROM files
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
                WHERE name LIKE ? OR remote_path LIKE ?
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
                WHERE remote_path LIKE ?
                ORDER BY remote_path ASC
            """, (pat,)).fetchall()
            return [_row_to_dict(r) for r in rows]
        finally:
            conn.close()
