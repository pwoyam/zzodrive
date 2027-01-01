"""Channel index maintenance: scan Telegram and repair the local index.

Bots cannot read channel history in real time forever; if the local
``index.db`` is lost or drifts, this module rebuilds it from the channel
captions (``zzodrive:<path>``) and reports orphaned index rows.
"""
import asyncio

from . import client_manager, config, index, sync_watcher


def analyze(scan_entries, index_entries, message_ids=None):
    """Compare a channel scan against the active local index (pure helper).

    ``scan_entries`` are dicts returned by ``sync_watcher._extract_file_info``.
    ``message_ids`` is the set of every document message id in the channel
    (including upload chunks) so broken chunked entries can be detected.
    """
    scan_by_id = {e["msg_id"]: e for e in scan_entries}
    idx_by_id = {e["msg_id"]: e for e in index_entries}
    ids = set(message_ids) if message_ids is not None else set(scan_by_id)

    missing = [e for mid, e in scan_by_id.items() if mid not in idx_by_id]

    orphans = []
    broken_chunks = []
    for mid, entry in idx_by_id.items():
        chunks = entry.get("chunks") or []
        if chunks:
            gone = [cid for cid in chunks if cid not in ids]
            if gone:
                broken_chunks.append({
                    "msg_id": mid,
                    "name": entry.get("name"),
                    "remote_path": entry.get("remote_path"),
                    "missing_chunks": gone,
                })
        elif mid not in ids:
            orphans.append(entry)

    # Duplicate active paths: keep the newest row, older ones are conflicts.
    by_path = {}
    for entry in index_entries:
        p = entry.get("remote_path") or entry.get("name")
        by_path.setdefault(p, []).append(entry)
    duplicates = []
    for p, entries in by_path.items():
        if len(entries) > 1:
            entries = sorted(entries, key=lambda e: e.get("uploaded_at", 0), reverse=True)
            keep = entries[0]["msg_id"]
            duplicates.append({
                "remote_path": p,
                "keep_msg_id": keep,
                "extra_msg_ids": [e["msg_id"] for e in entries[1:]],
            })

    return {
        "scanned_files": len(scan_by_id),
        "scanned_messages": len(ids),
        "index_count": len(index_entries),
        "missing": missing,
        "orphans": orphans,
        "broken_chunks": broken_chunks,
        "duplicates": duplicates,
        "ok": not (missing or orphans or broken_chunks or duplicates),
    }


async def _fetch_messages_async(limit=None):
    channel_id = int(config.get("ZZODRIVE_CHANNEL_ID"))
    client = await client_manager._get_client()
    messages = []
    async for msg in client.iter_messages(channel_id, limit=limit):
        if msg is None or not getattr(msg, "document", None):
            continue
        messages.append(msg)
    return messages


def fetch_channel_messages(limit=None):
    return client_manager.run(_fetch_messages_async(limit=limit))


def extract_scan(messages):
    """Turn raw Telethon messages into scan entries + all document message ids."""
    entries = []
    ids = set()
    for msg in messages:
        if msg is None or not getattr(msg, "document", None):
            continue
        ids.add(msg.id)
        info = sync_watcher._extract_file_info(msg)
        if info:
            entries.append(info)
    return entries, ids


def scan(limit=None):
    """Scan the channel and return (scan_entries, message_ids)."""
    messages = fetch_channel_messages(limit=limit)
    return extract_scan(messages)


def get_report(scan_entries, message_ids, index_entries=None):
    if index_entries is None:
        index_entries = index.all_files()
    return analyze(scan_entries, index_entries, message_ids=message_ids)


def apply_repair(report, mode="merge"):
    """Apply a scan report to the index.

    mode:
      - "merge": add missing files found in the channel (never removes rows)
      - "repair": add missing files, remove orphaned rows (message gone) and
        drop duplicate active paths (newest row kept). Broken chunked entries
        are removed too because they cannot be downloaded.
    Returns counts.
    """
    added = 0
    removed = 0
    for e in report.get("missing", []):
        if index.find(e["msg_id"]) is None:
            index.add(
                msg_id=e["msg_id"],
                name=e["name"],
                size=e["size"],
                remote_path=e.get("remote_path"),
                md5=e.get("md5"),
                encrypted=bool(e.get("encrypted")),
                names_encrypted=bool(e.get("names_encrypted")),
                uploaded_at=e.get("uploaded_at"),
            )
            added += 1
    if mode == "repair":
        for e in report.get("orphans", []):
            if index.find(e["msg_id"]) is not None:
                index.remove(e["msg_id"])
                removed += 1
        for b in report.get("broken_chunks", []):
            if index.find(b["msg_id"]) is not None:
                index.remove(b["msg_id"])
                removed += 1
        for d in report.get("duplicates", []):
            for mid in d.get("extra_msg_ids", []):
                if index.find(mid) is not None:
                    index.remove(mid)
                    removed += 1
    return {"added": added, "removed": removed}


def rebuild(apply=False, repair=False, limit=None):
    """Scan channel and optionally update the index."""
    entries, ids = scan(limit=limit)
    report = get_report(entries, ids)
    result = {"applied": False, "added": 0, "removed": 0}
    if apply or repair:
        mode = "repair" if repair else "merge"
        result.update(apply_repair(report, mode=mode))
        result["applied"] = True
        # Missing list is resolved now; keep a copy in the result for UI.
        report = dict(report)
        report["applied"] = True
        report["added"] = result["added"]
        report["removed"] = result["removed"]
    return report
