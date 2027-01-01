"""Expiring / code-protected public share links for zzoDrive files."""
import hashlib
import hmac
import secrets
import time

from . import index


def _hash_code(code, salt=None, iterations=120_000):
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", str(code).encode("utf-8"), salt, iterations)
    return f"pbkdf2${iterations}${salt.hex()}${digest.hex()}"


def _verify_code(code, stored):
    if not stored:
        return True
    try:
        scheme, iters, salt_hex, digest_hex = stored.split("$")
        if scheme != "pbkdf2":
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except (ValueError, AttributeError):
        return False
    actual = hashlib.pbkdf2_hmac(
        "sha256", str(code or "").encode("utf-8"), salt, int(iters)
    )
    return hmac.compare_digest(actual, expected)


def _row_to_dict(row):
    if row is None:
        return None
    d = dict(row)
    d["has_code"] = bool(d.get("code_hash"))
    d.pop("code_hash", None)
    now = int(time.time())
    exp = d.get("expires_at")
    d["expired"] = bool(exp and exp <= now)
    d["exhausted"] = bool(
        d.get("max_downloads") is not None
        and d.get("downloads", 0) >= d.get("max_downloads")
    )
    return d


def create(msg_id, expires_days=None, code=None, max_downloads=None, now=None):
    """Create a share link for an indexed file."""
    ts = int(now if now is not None else time.time())
    expires_at = None
    if expires_days not in (None, "", 0, "0"):
        try:
            days = float(expires_days)
        except (TypeError, ValueError):
            raise ValueError("expires_days must be a number")
        if days <= 0:
            raise ValueError("expires_days must be positive")
        expires_at = ts + int(days * 86400)
    max_dl = None
    if max_downloads not in (None, "", 0, "0"):
        try:
            max_dl = int(max_downloads)
        except (TypeError, ValueError):
            raise ValueError("max_downloads must be an integer")
        if max_dl <= 0:
            raise ValueError("max_downloads must be positive")
    token = secrets.token_urlsafe(12)
    code_hash = _hash_code(code) if code else None
    conn = index._get_conn()
    try:
        conn.execute(
            "INSERT INTO shares (token, msg_id, created_at, expires_at, code_hash, "
            "downloads, max_downloads) VALUES (?, ?, ?, ?, ?, 0, ?)",
            (token, int(msg_id), ts, expires_at, code_hash, max_dl),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM shares WHERE token = ?", (token,)).fetchone()
        return _row_to_dict(row)
    finally:
        conn.close()


def get(token):
    if not token:
        return None
    conn = index._get_conn()
    try:
        row = conn.execute("SELECT * FROM shares WHERE token = ?", (token,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_public(token):
    return _row_to_dict(get(token))


def list_all(msg_id=None):
    conn = index._get_conn()
    try:
        if msg_id is not None:
            rows = conn.execute(
                "SELECT * FROM shares WHERE msg_id = ? ORDER BY created_at DESC",
                (int(msg_id),),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM shares ORDER BY created_at DESC"
            ).fetchall()
        return [_row_to_dict(r) for r in rows]
    finally:
        conn.close()


def delete(token):
    conn = index._get_conn()
    try:
        cur = conn.execute("DELETE FROM shares WHERE token = ?", (token,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def delete_for_message(msg_id):
    conn = index._get_conn()
    try:
        conn.execute("DELETE FROM shares WHERE msg_id = ?", (int(msg_id),))
        conn.commit()
    finally:
        conn.close()


def verify_code(share, code):
    """Return True when the code is valid (or the share has no code)."""
    if not share:
        return False
    if not share.get("code_hash"):
        return True
    return _verify_code(code, share.get("code_hash"))


def status(share, now=None):
    """Return None if usable, else an error status string."""
    if not share:
        return "missing"
    ts = int(now if now is not None else time.time())
    if share.get("expires_at") and share["expires_at"] <= ts:
        return "expired"
    if share.get("max_downloads") is not None and share.get("downloads", 0) >= share["max_downloads"]:
        return "exhausted"
    return None


def record_download(token):
    conn = index._get_conn()
    try:
        conn.execute("UPDATE shares SET downloads = downloads + 1 WHERE token = ?", (token,))
        conn.commit()
    finally:
        conn.close()
