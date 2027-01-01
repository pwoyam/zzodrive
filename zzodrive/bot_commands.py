"""Telegram bot commands for remote control."""
import asyncio
import functools
import hashlib

from telethon import Button, events

from . import config, folders, index, sync_watcher, maintenance


def _human_size(n):
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if n < 1024:
            return f"{n:.2f} {unit}"
        n /= 1024
    return f"{n:.2f} PB"


def _short(text, limit=36):
    text = str(text)
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _folder_token(path):
    """Short stable token used in Telegram callback data (max 64 bytes)."""
    path = folders.normalize(path)
    if not path:
        return "root"
    return hashlib.md5(path.encode("utf-8")).hexdigest()[:12]


def _resolve_folder(token, files):
    """Map a callback token back to a folder path, or None if it vanished."""
    if token == "root":
        return ""
    paths = [f.get("remote_path", f["name"]) for f in files]
    for folder in folders.all_folders(paths):
        if _folder_token(folder) == token:
            return folder
    return None


def _browser_view(path, files):
    """Build the text + inline-button rows for the folder browser.

    Returns (text, rows) where rows is a list of rows of (label, callback_data).
    Pure helper (no Telegram calls) so it is easy to test.
    """
    path = folders.normalize(path)
    paths = [f.get("remote_path", f["name"]) for f in files]
    child_dirs = folders.children_of(path, paths)
    direct_files = sorted(
        folders.files_in(path, files),
        key=lambda x: str(x.get("name", "")).lower(),
    )

    lines = [f"📂 **zzoDrive** — `/{path}`" if path else "📂 **zzoDrive** — ریشه"]
    if child_dirs:
        lines.append(f"\n**پوشه‌ها ({len(child_dirs)}):**")
        lines.extend(f"📁 {d}" for d in child_dirs[:20])
        if len(child_dirs) > 20:
            lines.append(f"_… و {len(child_dirs) - 20} پوشهٔ دیگر_")
    if direct_files:
        lines.append(f"\n**فایل‌ها ({len(direct_files)}):**")
        for f in direct_files[:25]:
            enc = "🔐" if f.get("encrypted") else "📄"
            lines.append(f"{enc} {f.get('name', '?')} — {_human_size(f.get('size', 0))}")
        if len(direct_files) > 25:
            lines.append(f"_… و {len(direct_files) - 25} فایل دیگر_")
    if not child_dirs and not direct_files:
        lines.append("\n_این پوشه خالی است._")

    rows = []
    folder_buttons = []
    for d in child_dirs[:20]:
        child_path = f"{path}/{d}" if path else d
        folder_buttons.append((f"📁 {_short(d)}", f"zz:d:{_folder_token(child_path)}"))
    for i in range(0, len(folder_buttons), 2):
        rows.append(folder_buttons[i : i + 2])

    for f in direct_files[:25]:
        enc = "🔐" if f.get("encrypted") else "📄"
        label = f"{enc} {_short(f.get('name', '?'), 26)} · {_human_size(f.get('size', 0))}"
        rows.append([(label, f"zz:f:{f['msg_id']}")])

    nav = []
    if path:
        parent = path.rsplit("/", 1)[0] if "/" in path else ""
        nav.append(("⬆️ پوشهٔ بالا", f"zz:d:{_folder_token(parent)}"))
    nav.append(("🏠 ریشه", "zz:d:root"))
    nav.append(("🔄 تازه‌سازی", f"zz:d:{_folder_token(path)}"))
    rows.append(nav)

    return "\n".join(lines), rows


def _buttons(rows):
    return [
        [Button.inline(label, data.encode("utf-8")) for label, data in row]
        for row in rows
    ]


def _owner_only(handler):
    """Only execute handler if sender is the configured owner.

    - Owner not configured  -> reply with a helpful message (one-time, explains how to fix).
    - Sender is not owner   -> silent ignore (do not reveal the bot exists).
    - Sender is owner       -> run handler.
    """
    @functools.wraps(handler)
    async def wrapper(event):
        owner_id = config.get_owner_id()
        if owner_id is None:
            await event.reply(
                "⚠️ Owner not configured.\n"
                "Open zzoDrive → Settings → Bot Owner ID "
                "and set your Telegram numeric user ID (get it from @userinfobot)."
            )
            return
        if event.sender_id != owner_id:
            return
        await handler(event)
    return wrapper


def register(client):
    """Register bot command handlers on the client."""

    @client.on(events.NewMessage(pattern=r"^/start$"))
    @_owner_only
    async def _start(event):
        await event.reply(
            "🚀 **zzoDrive Bot**\n\n"
            "**Commands:**\n"
            "`/stats` — Show statistics\n"
            "`/list` — List 15 latest files\n"
            "`/folders` — Browse folders (buttons)\n"
            "`/search <query>` — Search files\n"
            "`/get <msg_id>` — Fetch a file\n"
            "`/sync` — Force sync from Telegram\n"
            "`/trash` — List files in Trash\n"
            "`/restore <id>` — Restore a file from Trash\n"
            "`/rebuild` — Rebuild the index from the channel\n"
            "`/help` — Show this message"
        )

    @client.on(events.NewMessage(pattern=r"^/help$"))
    @_owner_only
    async def _help(event):
        await event.reply(
            "🚀 **zzoDrive Bot**\n\n"
            "`/stats` `/list` `/folders` `/search <q>` `/get <id>` `/sync` `/trash` `/restore <id>` `/rebuild`"
        )

    @client.on(events.NewMessage(pattern=r"^/stats$"))
    @_owner_only
    async def _stats(event):
        s = index.stats()
        files = index.all_files()
        chunked = sum(1 for f in files if f.get("chunks"))
        await event.reply(
            f"📊 **zzoDrive Stats**\n\n"
            f"📁 Files: **{s['count']}**\n"
            f"💾 Size: **{_human_size(s['total_size'])}**\n"
            f"🔐 Encrypted: **{s['encrypted']}**\n"
            f"📦 Chunked: **{chunked}**"
        )

    @client.on(events.NewMessage(pattern=r"^/list(?:\s+(\d+))?$"))
    @_owner_only
    async def _list(event):
        n = int(event.pattern_match.group(1) or 15)
        n = min(n, 50)
        files = sorted(index.all_files(), key=lambda x: x.get("uploaded_at", 0), reverse=True)[:n]
        if not files:
            await event.reply("📂 No files yet.")
            return
        lines = [f"📂 **Latest {len(files)} file(s):**\n"]
        for f in files:
            enc = "🔐" if f.get("encrypted") else "📄"
            path = f.get("remote_path", f["name"])
            lines.append(f"`{f['msg_id']}` {enc} {path} — {_human_size(f['size'])}")
        await event.reply("\n".join(lines))

    @client.on(events.NewMessage(pattern=r"^/(?:folders|browse)$"))
    @_owner_only
    async def _folders(event):
        files = index.all_files()
        if not files and not folders.empty_folders():
            await event.reply("📂 هنوز فایل یا پوشه‌ای نداری.")
            return
        text, rows = _browser_view("", files)
        await event.reply(text, buttons=_buttons(rows))

    @client.on(events.CallbackQuery(pattern=r"^zz:"))
    async def _browser_callback(event):
        owner_id = config.get_owner_id()
        if owner_id is None or event.sender_id != owner_id:
            await event.answer("⛔", alert=False)
            return

        try:
            data = event.data.decode("utf-8")
            parts = data.split(":")
            if len(parts) < 3:
                await event.answer("دکمهٔ نامعتبر", alert=False)
                return
            kind, value = parts[1], parts[2]
            files = index.all_files()

            if kind == "d":
                path = _resolve_folder(value, files)
                if path is None:
                    # Folder disappeared (e.g. moved/removed) — refresh root.
                    path = ""
                text, rows = _browser_view(path, files)
                await event.edit(text, buttons=_buttons(rows))
                await event.answer()
                return

            if kind == "f":
                try:
                    msg_id = int(value)
                except ValueError:
                    await event.answer("شناسهٔ نامعتبر", alert=True)
                    return
                entry = index.find(msg_id)
                if not entry:
                    await event.answer("این فایل دیگر در فهرست نیست", alert=True)
                    await event.edit("فایل پیدا نشد؛ /folders را دوباره بزن.", buttons=None)
                    return
                if entry.get("chunks"):
                    await event.answer("این فایل تکه‌تکه است؛ از داشبورد وب دانلود کن.", alert=True)
                    return
                if entry.get("encrypted"):
                    await event.answer("این فایل رمزنگاری شده؛ از داشبورد وب دانلود کن.", alert=True)
                    return
                await event.answer("در حال ارسال…")
                try:
                    channel_id = int(config.get("ZZODRIVE_CHANNEL_ID"))
                    msg = await event.client.get_messages(channel_id, ids=msg_id)
                    if not msg or not msg.document:
                        await event.respond("❌ فایل در کانال پیدا نشد.")
                        return
                    await event.client.send_file(
                        event.chat_id, msg.document, caption=entry["name"]
                    )
                except Exception as e:
                    await event.respond(f"❌ خطا در ارسال: {e}")
                return

        except Exception as e:
            print(f"[bot] callback error: {e}")
            try:
                await event.answer("خطا", alert=False)
            except Exception:
                pass
            return

    @client.on(events.NewMessage(pattern=r"^/search\s+(.+)$"))
    @_owner_only
    async def _search(event):
        q = event.pattern_match.group(1).strip()
        if not q:
            await event.reply("Usage: `/search <query>`")
            return
        files = index.search(q)
        if not files:
            await event.reply(f"🔍 No matches for `{q}`")
            return
        lines = [f"🔍 **{len(files)} match(es) for** `{q}`:\n"]
        for f in files[:25]:
            enc = "🔐" if f.get("encrypted") else "📄"
            path = f.get("remote_path", f["name"])
            lines.append(f"`{f['msg_id']}` {enc} {path} — {_human_size(f['size'])}")
        if len(files) > 25:
            lines.append(f"\n_... and {len(files) - 25} more_")
        await event.reply("\n".join(lines))

    @client.on(events.NewMessage(pattern=r"^/get\s+(\d+)$"))
    @_owner_only
    async def _get(event):
        msg_id = int(event.pattern_match.group(1))
        entry = index.find(msg_id)
        if not entry:
            await event.reply(f"❌ No file with ID `{msg_id}`")
            return

        if entry.get("chunks"):
            await event.reply(
                f"📦 **{entry['name']}** is chunked ({len(entry['chunks'])} parts).\n"
                f"Download it from the web dashboard to reassemble."
            )
            return

        await event.reply(f"📤 Sending **{entry['name']}**...")
        try:
            channel_id = int(config.get("ZZODRIVE_CHANNEL_ID"))
            msg = await event.client.get_messages(channel_id, ids=msg_id)
            if not msg or not msg.document:
                await event.reply("❌ File not found in channel.")
                return
            await event.client.send_file(event.chat_id, msg.document, caption=entry["name"])
        except Exception as e:
            await event.reply(f"❌ Error: {e}")

    @client.on(events.NewMessage(pattern=r"^/sync$"))
    @_owner_only
    async def _sync(event):
        await event.reply("🔄 Syncing...")
        loop = asyncio.get_running_loop()
        added = await loop.run_in_executor(None, sync_watcher.sync_now)
        await event.reply(f"✅ Sync complete. Added **{added}** new file(s).")

    @client.on(events.NewMessage(pattern=r"^/trash$"))
    @_owner_only
    async def _trash(event):
        items = index.list_trash()
        if not items:
            await event.reply("🗑️ Trash is empty.")
            return
        lines = [f"🗑️ **Trash** ({len(items)}):\n"]
        for f in items[:25]:
            lines.append(f"`{f['msg_id']}` {f.get('remote_path') or f['name']} — {_human_size(f['size'])}")
        lines.append("\nUse `/restore <id>` to bring a file back.")
        await event.reply("\n".join(lines))

    @client.on(events.NewMessage(pattern=r"^/restore\s+(\d+)$"))
    @_owner_only
    async def _restore(event):
        msg_id = int(event.pattern_match.group(1))
        restored = index.restore(msg_id)
        if not restored:
            await event.reply(f"❌ No trashed file with ID `{msg_id}`")
            return
        await event.reply(f"♻️ Restored **{restored['name']}** to `{restored['remote_path']}`")

    @client.on(events.NewMessage(pattern=r"^/rebuild$"))
    @_owner_only
    async def _rebuild(event):
        await event.reply("🔄 Scanning channel and rebuilding index...")
        loop = asyncio.get_running_loop()
        try:
            report = await loop.run_in_executor(
                None, lambda: maintenance.rebuild(apply=True, repair=False)
            )
        except Exception as e:
            await event.reply(f"❌ Rebuild failed: {e}")
            return
        await event.reply(
            f"✅ Index rebuilt.\n"
            f"📄 Scanned: **{report['scanned_files']}**\n"
            f"➕ Added: **{report.get('added', 0)}**\n"
            f"⚠️ Orphans not in channel (not removed): **{len(report.get('orphans', []))}**"
        )

    print("[bot] Command handlers registered (owner-only)")
