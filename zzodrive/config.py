"""Configuration management for zzoDrive."""
import os
import secrets
from pathlib import Path

CONFIG_DIR = Path.home() / ".zzodrive"
CONFIG_FILE = CONFIG_DIR / "config.env"
SALT_FILE = CONFIG_DIR / "salt.bin"

DEFAULT_API_ID = 2040
DEFAULT_API_HASH = "b18441a1ff607e10a989891a5462e627"


def ensure_dir():
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    try:
        CONFIG_DIR.chmod(0o700)
    except OSError:
        pass


def load():
    """Load config as dict."""
    ensure_dir()
    cfg = {}
    if CONFIG_FILE.exists():
        for line in CONFIG_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            v = v.strip()
            if len(v) >= 2 and v[0] == v[-1] and v[0] in ('"', "'"):
                v = v[1:-1]
            cfg[k.strip()] = v
    return cfg


def save(cfg):
    """Save config dict to file."""
    ensure_dir()
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        for k, v in cfg.items():
            f.write(f"{k}='{v}'\n")
    try:
        CONFIG_FILE.chmod(0o600)
    except OSError:
        pass


def get(key, default=None):
    return load().get(key) or os.environ.get(key) or default


def set_value(key, value):
    cfg = load()
    cfg[key] = value
    save(cfg)


def set_many(pairs):
    """Set multiple key/value pairs atomically (single file write)."""
    cfg = load()
    for k, v in pairs.items():
        cfg[k] = v
    save(cfg)


def delete(key):
    cfg = load()
    cfg.pop(key, None)
    save(cfg)


def get_salt():
    ensure_dir()
    if not SALT_FILE.exists():
        SALT_FILE.write_bytes(secrets.token_bytes(16))
        try:
            SALT_FILE.chmod(0o600)
        except OSError:
            pass
    return SALT_FILE.read_bytes()


def get_or_create_secret():
    """Get or create a persistent Flask secret key (32 bytes, stored 0600)."""
    ensure_dir()
    secret_file = CONFIG_DIR / "secret.key"
    if secret_file.exists():
        val = secret_file.read_text(encoding="utf-8").strip()
        if val:
            return val
    secret = secrets.token_urlsafe(32)
    secret_file.write_text(secret, encoding="utf-8")
    try:
        secret_file.chmod(0o600)
    except OSError:
        pass
    return secret


def get_api_id():
    """Return user-configured API_ID or the Telegram Desktop default."""
    val = get("ZZODRIVE_API_ID")
    if not val:
        return DEFAULT_API_ID
    try:
        return int(val)
    except (TypeError, ValueError):
        return DEFAULT_API_ID


def get_api_hash():
    """Return user-configured API_HASH or the Telegram Desktop default."""
    return get("ZZODRIVE_API_HASH") or DEFAULT_API_HASH


def get_owner_id():
    """Return the configured owner Telegram user ID as int, or None."""
    val = get("ZZODRIVE_OWNER_ID")
    if not val:
        return None
    try:
        return int(val)
    except (TypeError, ValueError):
        return None


def is_owner(user_id):
    """Return True only if user_id matches the configured owner."""
    owner = get_owner_id()
    return owner is not None and int(user_id) == owner


def is_configured():
    cfg = load()
    return bool(cfg.get("ZZODRIVE_BOT_TOKEN")) and bool(cfg.get("ZZODRIVE_CHANNEL_ID"))
