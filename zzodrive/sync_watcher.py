"""Auto-sync: listen for new channel messages and add them to the index.

Since bots can't read channel history, we use real-time event listeners
instead of polling.
"""
import asyncio
import time

from telethon import events

from . import config, index, client_manager, chunker, crypto, telegram_client


_event_handlers = []


def _extract_file_info(msg):
    """Extract file metadata from a Telethon message."""
    if not msg or not msg.document:
        return None

    name = None
    for attr in msg.document.attributes:
        if hasattr(attr, "file_name") and attr.file_name:
            name = attr.file_name
            break
    if not name:
        name = f"file_{msg.id}"

    # Skip chunk files — the upload path indexes them with proper `chunks`
    # metadata. Indexing a chunk here would create a fake "file" entry per
    # part (audit bug #7). Use chunker.is_chunk_name so the rule is defined
    # in exactly one place (DRY) and stays consistent with chunk creation.
    if chunker.is_chunk_name(name):
        print(f"[sync] skipping chunk file: {name}")
        return None

    remote_path = name
    names_encrypted = False
    if msg.message and msg.message.startswith("zzodrive:"):
        raw_path = msg.message[len("zzodrive:"):].strip()
        remote_path, names_encrypted = telegram_client.decode_caption_path(raw_path)
        if names_encrypted and not crypto.is_encrypted_name(remote_path):
            pass
        elif names_encrypted:
            # Could not decrypt yet (no password configured) — fall back to name.
            remote_path = name
    real_name = remote_path.rsplit("/", 1)[-1] if remote_path else name

    return {
        "msg_id": msg.id,
        "name": real_name,
        "size": msg.document.size,
        "remote_path": remote_path,
        "md5": None,
        "encrypted": False,
        "names_encrypted": names_encrypted,
        "uploaded_at": int(msg.date.timestamp()) if msg.date else int(time.time()),
    }


def _apply_caption_edit(msg):
    """Handle an edited channel caption: keep remote_path in sync.

    zzoDrive stores a file's virtual path in its caption as `zzodrive:<path>`.
    Only plain (non-chunked) indexed entries are updated; chunk captions end in
    `.partNNN` and describe storage parts, not the virtual path.
    Returns True when the index changed.
    """
    if not msg or not msg.document:
        return False
    try:
        entry = index.find(msg.id)
    except Exception:
        return False
    if not entry or entry.get("chunks"):
        return False
    text = (getattr(msg, "message", "") or "").strip()
    if not text.startswith("zzodrive:"):
        return False
    raw_path = text[len("zzodrive:"):].strip().strip("/")
    new_path, names_encrypted = telegram_client.decode_caption_path(raw_path)
    if not new_path or new_path == entry.get("remote_path"):
        return False
    index.update_remote_path(msg.id, new_path)
    if names_encrypted and not entry.get("names_encrypted"):
        index.update_names_encrypted(msg.id, True)
    return True


def _register_listener():
    """Register event handlers on the shared client."""
    if _event_handlers:
        print("[sync] Listener already registered")
        return

    channel_id = int(config.get("ZZODRIVE_CHANNEL_ID"))

    async def _on_new_message(event):
        try:
            msg = event.message
            if msg is None or not msg.document:
                return

            info = _extract_file_info(msg)
            if not info:
                return

            # Skip if already in index
            if index.find(info["msg_id"]):
                return

            index.add(
                msg_id=info["msg_id"],
                name=info["name"],
                size=info["size"],
                remote_path=info["remote_path"],
                md5=info["md5"],
                encrypted=info["encrypted"],
                names_encrypted=info.get("names_encrypted", False),
                uploaded_at=info.get("uploaded_at"),
            )
            print(f"[sync] ✅ Added new file: {info['name']} ({info['size']} bytes, id={info['msg_id']})")
        except Exception as e:
            print(f"[sync] handler error: {e}")

    async def _on_edited_message(event):
        try:
            if _apply_caption_edit(event.message):
                print(f"[sync] ✏️ Path updated from caption edit: id={event.message.id}")
        except Exception as e:
            print(f"[sync] edit handler error: {e}")

    client_manager._ensure_loop()

    async def _setup():
        client = await client_manager._get_client()
        client.add_event_handler(
            _on_new_message,
            events.NewMessage(chats=[channel_id]),
        )
        client.add_event_handler(
            _on_edited_message,
            events.MessageEdited(chats=[channel_id]),
        )
        print(f"[sync] Listening for new/edited files in channel {channel_id}")
        return True

    try:
        client_manager.run(_setup())
        _event_handlers.extend([_on_new_message, _on_edited_message])
        print("[sync] Event listeners registered")
    except Exception as e:
        print(f"[sync] Failed to register listener: {e}")


def start():
    """Start the event-based sync."""
    _register_listener()


def stop():
    """Remove event listeners."""
    if not _event_handlers:
        return
    try:
        handlers = list(_event_handlers)

        async def _teardown():
            client = await client_manager._get_client()
            for h in handlers:
                client.remove_event_handler(h)

        client_manager.run(_teardown())
        _event_handlers.clear()
        print("[sync] Listeners removed")
    except Exception as e:
        print(f"[sync] teardown error: {e}")


def sync_now():
    """No-op in event mode (files arrive automatically)."""
    print("[sync] Event mode is active. New files are auto-added.")
    return 0
