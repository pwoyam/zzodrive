"""Configuration management for zzoDrive."""
import os
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

CONFIG_DIR = Path.home() / ".zzodrive"
CONFIG_FILE = CONFIG_DIR / "config.env"
SALT_FILE = CONFIG_DIR / "salt.bin"

DEFAULT_API_ID = 2040
DEFAULT_API_HASH = "b18441a1ff607e10a989891a5462e627"

# Secrets that should live in the macOS Keychain rather than config.env.
KEYCHAIN_SERVICE = "ir.m38d1.zzodrive.config"
KEYCHAIN_KEYS = {
    "ZZODRIVE_BOT_TOKEN",
    "ZZODRIVE_PASSWORD",
    "ZZODRIVE_API_HASH",
    "ZZODRIVE_PROXY",
    "ZZODRIVE_ACCESS_TOKEN",
}
KEYCHAIN_PREFIX = "keychain:"


def _keychain_enabled():
    """Use the macOS login Keychain for secrets in the real config dir only.

    Tests and temporary config dirs keep plain files so they never touch the
    user's real Keychain. Set ZZODRIVE_NO_KEYCHAIN=1 to disable explicitly.
    """
    if sys.platform != "darwin" or os.environ.get("ZZODRIVE_NO_KEYCHAIN"):
        return False
    if not shutil.which("security"):
        return False
    try:
        default_dir = (Path.home() / ".zzodrive").resolve()
        return CONFIG_FILE.parent.resolve() == default_dir
    except OSError:
        return False


def _keychain_run(args):
    return subprocess.run(
        ["security", *args],
        capture_output=True, text=True, timeout=10,
    )


def _keychain_get(key):
    try:
        proc = _keychain_run([
            "find-generic-password", "-a", key, "-s", KEYCHAIN_SERVICE, "-w",
        ])
    except Exception:
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout.rstrip("\n")


def _keychain_set(key, value):
    try:
        proc = _keychain_run([
            "add-generic-password", "-U", "-a", key, "-s", KEYCHAIN_SERVICE,
            "-w", str(value),
        ])
        return proc.returncode == 0
    except Exception:
        return False


def _keychain_delete(key):
    try:
        proc = _keychain_run([
            "delete-generic-password", "-a", key, "-s", KEYCHAIN_SERVICE,
        ])
        return proc.returncode == 0
    except Exception:
        return False


def ensure_dir():
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    try:
        CONFIG_DIR.chmod(0o700)
    except OSError:
        pass


def _read_raw_config():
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


def _write_raw_config(cfg):
    ensure_dir()
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        for k, v in cfg.items():
            f.write(f"{k}='{v}'\n")
    try:
        CONFIG_FILE.chmod(0o600)
    except OSError:
        pass


def load():
    """Load config as dict, resolving Keychain references."""
    ensure_dir()
    cfg = _read_raw_config()
    use_kc = _keychain_enabled()
    migrated_keys = set()
    if use_kc:
        for key, value in list(cfg.items()):
            if key not in KEYCHAIN_KEYS:
                continue
            if value.startswith(KEYCHAIN_PREFIX):
                secret = _keychain_get(key)
                if secret is not None:
                    cfg[key] = secret
            elif value:
                # First load after upgrading: move the plaintext secret into
                # the Keychain and replace it with a reference in config.env.
                if _keychain_set(key, value):
                    migrated_keys.add(key)
                    cfg[key] = KEYCHAIN_PREFIX + key
                    secret = _keychain_get(key)
                    if secret is not None:
                        cfg[key] = secret
                    else:
                        # Keychain write succeeded but read failed; keep value.
                        cfg[key] = value
                        migrated_keys.discard(key)
    if migrated_keys:
        raw = _read_raw_config()
        for key in migrated_keys:
            raw[key] = KEYCHAIN_PREFIX + key
        try:
            _write_raw_config(raw)
        except OSError:
            pass
    return cfg

def save(cfg):
    """Save config dict, storing secret values in the Keychain on macOS."""
    ensure_dir()
    out = {}
    use_kc = _keychain_enabled()
    for k, v in cfg.items():
        if use_kc and k in KEYCHAIN_KEYS:
            if v:
                if _keychain_set(k, v):
                    out[k] = KEYCHAIN_PREFIX + k
                else:
                    out[k] = v
            else:
                _keychain_delete(k)
                out[k] = ""
        else:
            out[k] = v
    _write_raw_config(out)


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
    if key in KEYCHAIN_KEYS and _keychain_enabled():
        _keychain_delete(key)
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
