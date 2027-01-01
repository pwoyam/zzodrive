"""Two-way synchronization between a local folder and a zzoDrive folder.

The sync is stateful (``sync_state.json``): local mtime/size/md5 and the
remote message id/size/md5 from the last successful sync are remembered so
changes on either side can be told apart from conflicts.
"""
import hashlib
import json
import os
import time
from pathlib import Path

from . import config, index, telegram_client

STATE_FILE_NAME = "sync_state.json"
IGNORED_NAMES = {".DS_Store", "Thumbs.db", "desktop.ini"}


def state_file():
    return config.CONFIG_DIR / STATE_FILE_NAME


def load_state():
    p = state_file()
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_state(state):
    p = state_file()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, p)


def _md5_file(path, chunk=1024 * 1024):
    h = hashlib.md5()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def _is_ignored(rel):
    for part in Path(rel).parts:
        if part in IGNORED_NAMES or part.startswith("."):
            return True
    return False


def _safe_rel(rel):
    rel = str(rel or "").replace("\\", "/").strip("/")
    parts = [p for p in rel.split("/") if p not in ("", ".")]
    if any(p == ".." for p in parts):
        return None
    return "/".join(parts)


def local_manifest(folder, compute_md5=True):
    """Return {rel_path: {size, mtime, md5}} for files under ``folder``."""
    root = Path(folder)
    out = {}
    if not root.is_dir():
        return out
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        if _is_ignored(rel):
            continue
        try:
            st = path.stat()
            out[rel] = {
                "size": st.st_size,
                "mtime": int(st.st_mtime),
                "md5": _md5_file(path) if compute_md5 else None,
            }
        except OSError:
            continue
    return out


def remote_manifest(remote_prefix="", entries=None):
    """Return {rel_path: entry} for active files under ``remote_prefix``."""
    prefix = (remote_prefix or "").strip("/")
    if entries is None:
        entries = index.all_files()
    out = {}
    for e in entries:
        path = (e.get("remote_path") or e.get("name") or "").strip("/")
        if prefix:
            if path == prefix:
                rel = path.rsplit("/", 1)[-1]
            elif path.startswith(prefix + "/"):
                rel = path[len(prefix) + 1:]
            else:
                continue
        else:
            rel = path
        rel = _safe_rel(rel)
        if not rel or _is_ignored(rel):
            continue
        out[rel] = {
            "msg_id": e["msg_id"],
            "size": e.get("size", 0),
            "md5": e.get("md5"),
            "uploaded_at": e.get("uploaded_at", 0),
            "encrypted": bool(e.get("encrypted")),
            "remote_path": path,
        }
    return out


def _same_content(local, remote):
    if local["size"] != remote["size"]:
        return False
    if local.get("md5") and remote.get("md5"):
        return local["md5"] == remote["md5"]
    # Missing hash: fall back to size equality.
    return True


def plan_sync(local, remote, state, mirror_deletes=False):
    """Build a sync plan.

    Returns a list of dicts: {"action": ..., "path": ..., ...}. Actions:
    upload, download, delete_local, delete_remote, adopt, conflict, unchanged.
    """
    state = state or {}
    actions = []
    paths = sorted(set(local) | set(remote) | set(state))
    for rel in paths:
        l = local.get(rel)
        r = remote.get(rel)
        s = state.get(rel) or {}
        if l and r:
            same = _same_content(l, r)
            local_changed = _local_changed(s, l, r)
            remote_changed = bool(
                s and (s.get("remote_msg_id") != r.get("msg_id") or s.get("remote_size") != r.get("size"))
            )
            if not s:
                if same:
                    actions.append({"action": "adopt", "path": rel, "local": l, "remote": r})
                else:
                    actions.append({"action": "conflict", "path": rel, "local": l, "remote": r,
                                    "reason": "exists on both sides with different content"})
            elif (
                s.get("remote_msg_id") == r.get("msg_id")
                and s.get("local_md5") == l.get("md5")
                and (not r.get("md5") or l.get("md5") == r.get("md5"))
            ):
                # Same pair as the last sync (remote md5 may be missing when
                # the entry was created by an uploader without a hash).
                actions.append({"action": "unchanged", "path": rel, "local": l, "remote": r})
            elif local_changed:
                actions.append({"action": "upload", "path": rel, "local": l, "remote": r})
            elif remote_changed:
                actions.append({"action": "download", "path": rel, "local": l, "remote": r})
            elif s.get("local_md5") == l.get("md5") and s.get("remote_msg_id") == r.get("msg_id"):
                # Neither side changed since the last sync; a missing/stale
                # hash on the remote index is not a conflict.
                actions.append({"action": "unchanged", "path": rel, "local": l, "remote": r})
            elif not same:
                actions.append({"action": "conflict", "path": rel, "local": l, "remote": r,
                                "reason": "content differs from last sync"})
            else:
                actions.append({"action": "unchanged", "path": rel, "local": l, "remote": r})
        elif l and not r:
            if s and s.get("remote_msg_id") is not None:
                if mirror_deletes:
                    actions.append({"action": "delete_local", "path": rel, "local": l})
                else:
                    actions.append({"action": "unchanged", "path": rel, "local": l,
                                    "note": "remote deleted; local kept (enable delete mirroring)"})
            else:
                actions.append({"action": "upload", "path": rel, "local": l})
        elif r and not l:
            if s and s.get("local_md5") is not None:
                if mirror_deletes:
                    actions.append({"action": "delete_remote", "path": rel, "remote": r})
                else:
                    actions.append({"action": "unchanged", "path": rel, "remote": r,
                                    "note": "local deleted; remote kept (enable delete mirroring)"})
            else:
                actions.append({"action": "download", "path": rel, "remote": r})
        else:
            # Only in state: both sides gone -> forget.
            actions.append({"action": "forget", "path": rel})
    return actions


def _state_entry(rel, local_info, remote_info):
    return {
        "local_mtime": local_info.get("mtime") if local_info else None,
        "local_size": local_info.get("size") if local_info else None,
        "local_md5": local_info.get("md5") if local_info else None,
        "remote_msg_id": remote_info.get("msg_id") if remote_info else None,
        "remote_size": remote_info.get("size") if remote_info else None,
        "remote_md5": remote_info.get("md5") if remote_info else None,
        "synced_at": int(time.time()),
    }


def _local_changed(state_entry, local, remote):
    """True when the local file differs from what was last synced."""
    if not state_entry:
        return False
    if state_entry.get("local_md5") is not None:
        return state_entry.get("local_md5") != local.get("md5")
    if state_entry.get("local_mtime") == local.get("mtime") and state_entry.get("local_size") == local.get("size"):
        return False
    # mtime-only state (e.g. adopted): content comparison falls back to remote md5.
    return not (remote.get("md5") and local.get("md5") and remote["md5"] == local["md5"]) and (
        state_entry.get("local_size") != local.get("size")
    )


def apply_plan(plan, folder, remote_prefix="", state=None, dry_run=False,
               uploader=None, downloader=None, trash=None, encrypted=False):
    """Execute a plan. Returns a summary dict."""
    uploader = uploader or telegram_client.upload_file
    downloader = downloader or telegram_client.download_to_file
    trash = trash or telegram_client.trash_file
    state = dict(state or {})
    root = Path(folder)
    prefix = (remote_prefix or "").strip("/")
    summary = {"uploaded": 0, "downloaded": 0, "deleted_local": 0,
               "deleted_remote": 0, "conflicts": [], "errors": [], "unchanged": 0}
    if not dry_run:
        root.mkdir(parents=True, exist_ok=True)

    for item in plan:
        action = item["action"]
        rel = item["path"]
        safe_rel = _safe_rel(rel)
        if not safe_rel:
            summary["errors"].append({"path": rel, "error": "unsafe path"})
            continue
        local_path = root / Path(*safe_rel.split("/"))
        remote_path = f"{prefix}/{safe_rel}" if prefix else safe_rel
        try:
            if action in ("unchanged",):
                summary["unchanged"] += 1
                if action == "unchanged" and item.get("local") and item.get("remote"):
                    if not dry_run:
                        state[rel] = _state_entry(rel, item["local"], item["remote"])
                continue
            if action == "conflict":
                summary["conflicts"].append({"path": rel, "reason": item.get("reason", "")})
                continue
            if action == "forget":
                if not dry_run:
                    state.pop(rel, None)
                continue
            if action == "adopt":
                if not dry_run:
                    state[rel] = _state_entry(rel, item["local"], item["remote"])
                summary["unchanged"] += 1
                continue
            if action == "upload":
                if dry_run:
                    summary["uploaded"] += 1
                    continue
                msg_id = uploader(local_path, remote_path=remote_path, encrypted=encrypted)
                entry = index.find(msg_id)
                l = item.get("local") or {}
                remote_info = {
                    "msg_id": msg_id,
                    "size": entry.get("size", l.get("size", 0)) if entry else l.get("size", 0),
                    "md5": entry.get("md5") if entry else l.get("md5"),
                }
                state[rel] = _state_entry(rel, l, remote_info)
                summary["uploaded"] += 1
                continue
            if action == "download":
                if dry_run:
                    summary["downloaded"] += 1
                    continue
                local_path.parent.mkdir(parents=True, exist_ok=True)
                downloader(item["remote"]["msg_id"], local_path)
                st = local_path.stat()
                l = {"size": st.st_size, "mtime": int(st.st_mtime), "md5": _md5_file(local_path)}
                state[rel] = _state_entry(rel, l, item["remote"])
                summary["downloaded"] += 1
                continue
            if action == "delete_local":
                if dry_run:
                    summary["deleted_local"] += 1
                    continue
                local_path.unlink(missing_ok=True)
                state.pop(rel, None)
                summary["deleted_local"] += 1
                continue
            if action == "delete_remote":
                if dry_run:
                    summary["deleted_remote"] += 1
                    continue
                trash(item["remote"]["msg_id"])
                state.pop(rel, None)
                summary["deleted_remote"] += 1
                continue
            summary["errors"].append({"path": rel, "error": f"unknown action {action}"})
        except Exception as e:
            summary["errors"].append({"path": rel, "error": str(e)})
    if not dry_run:
        save_state(state)
    return summary


def run_sync(folder=None, remote_prefix=None, dry_run=False, mirror_deletes=False,
             uploader=None, downloader=None, trash=None, encrypted=False):
    folder = folder or config.get("ZZODRIVE_SYNC_FOLDER") or ""
    if remote_prefix is None:
        remote_prefix = config.get("ZZODRIVE_SYNC_REMOTE") or ""
    if not folder:
        raise ValueError("Sync folder is not configured")
    root = Path(folder).expanduser()
    if not root.is_dir() and not dry_run:
        root.mkdir(parents=True, exist_ok=True)
    local = local_manifest(root)
    remote = remote_manifest(remote_prefix)
    state = load_state()
    plan = plan_sync(local, remote, state, mirror_deletes=mirror_deletes)
    summary = apply_plan(
        plan, root, remote_prefix=remote_prefix, state=state, dry_run=dry_run,
        uploader=uploader, downloader=downloader, trash=trash, encrypted=encrypted,
    )
    summary["folder"] = str(root)
    summary["remote_prefix"] = (remote_prefix or "").strip("/")
    summary["dry_run"] = bool(dry_run)
    summary["plan"] = [
        {"action": p["action"], "path": p["path"], **({"reason": p["reason"]} if p.get("reason") else {})}
        for p in plan
    ]
    return summary
