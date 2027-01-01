<p align="center">
  <img src="docs/assets/banner.svg" alt="zzoDrive: your Telegram channel as a personal cloud drive" width="100%">
</p>

<p align="center">
  <a href="https://github.com/pwoyam/zzodrive/releases/latest"><img src="https://img.shields.io/github/v/release/pwoyam/zzodrive?style=flat-square&color=0a6fe0" alt="Latest release"></a>
  <a href="https://github.com/pwoyam/zzodrive/actions/workflows/tests.yml"><img src="https://img.shields.io/github/actions/workflow/status/pwoyam/zzodrive/tests.yml?branch=main&style=flat-square&label=tests" alt="Tests"></a>
  <img src="https://img.shields.io/badge/python-3.9%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.9+">
  <img src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-6c6c70?style=flat-square" alt="Windows, macOS, Linux">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-28c840?style=flat-square" alt="MIT license"></a>
</p>

<p align="center">
  <a href="#-download"><b>Download</b></a> &nbsp;|&nbsp;
  <a href="#-quick-start"><b>Quick start</b></a> &nbsp;|&nbsp;
  <a href="#-features"><b>Features</b></a> &nbsp;|&nbsp;
  <a href="#-security"><b>Security</b></a> &nbsp;|&nbsp;
  <a href="#-فارسی"><b>فارسی</b></a>
</p>

zzoDrive is an app that runs on your own computer and turns a Telegram channel into a file drive. You manage folders, uploads and previews in the browser, while a bot you own stores the files in your channel.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/drive-dark.png">
  <img src="docs/assets/drive-light.png" alt="The My Drive screen with folders and files" width="100%">
</picture>

## ✨ Features

<table>
<tr>
<td width="50%" valign="top">

### 📁 A drive that feels familiar
Grid and list views, folders, drag-to-move, multi-select, context menus, search and sorting. Quick views for documents, photos, videos, music, archives and encrypted files.

</td>
<td width="50%" valign="top">

### ⚡ Built for large files
Parallel uploads with retry and FloodWait handling. Files over 1.9 GB are split into parts and joined again on download.

</td>
</tr>
<tr>
<td valign="top">

### 🔐 Optional encryption
Encrypt a file on your computer before it is uploaded, using AES-256 with tamper detection.

</td>
<td valign="top">

### 👀 Preview and stream
Open images and PDFs up to 50 MB, and play video and audio in the browser. Encrypted files must be downloaded first.

</td>
</tr>
<tr>
<td valign="top">

### 🌍 Proxy manager
Save several proxies, test them and switch between them. MTProxy, SOCKS5, SOCKS4 and HTTP are supported.

</td>
<td valign="top">

### 🤖 Bot commands
Check stats, list, search and fetch files from a Telegram chat with your bot. Only the owner ID you set gets answers.

</td>
</tr>
</table>

Also included: light, dark and automatic themes, English and Persian, and a phone layout you can add to your home screen.

<p align="center">
  <img src="docs/assets/mobile-light.png" alt="Phone layout, English, light theme" width="31%">
  &nbsp;&nbsp;&nbsp;&nbsp;
  <img src="docs/assets/mobile-fa-dark.png" alt="Phone layout, Persian, dark theme" width="31%">
</p>

## 🧭 How it works

<p align="center">
  <img src="docs/assets/how-it-works.svg" alt="Browser talks to the local zzoDrive server, which stores files in your Telegram channel" width="100%">
</p>

> [!IMPORTANT]
> The list of files is kept in `~/.zzodrive/` on your computer. Telegram bots cannot stream a channel’s history in real time, but zzoDrive can **rebuild the index by scanning the channel** captions (`zzodrive:<path>`) — see **Settings → Maintenance**. Back up the folder anyway.

### 🛟 Automatic backups, portable export and index repair

- Whenever the index changes, a consistent snapshot of `index.db` (plus `folders.json`) is saved to `~/.zzodrive/backups/` (the newest 20 are kept). Resetting the index takes a fresh snapshot before clearing.
- **Settings → Backup & restore** can create a backup on demand, **export the index as JSON**, and import it again in *merge* or *replace* mode on another machine. File contents are never included — they stay in your Telegram channel.
- **Settings → Maintenance** scans the Telegram channel and reports missing files (add them to the index), orphaned rows whose messages no longer exist, broken chunk sets and duplicate paths; **Full repair** applies both additions and removals. The bot has `/rebuild` for the same scan.
- Resetting the index asks for explicit confirmation, and LAN-mode servers fail closed if the access token is disabled while they are still bound to the network.

### 🗑 Trash and file versions

- Deleting a file (dashboard, WebDAV or a folder delete) moves it to **Trash** instead of removing it immediately. Trashed files stay for 30 days (configurable in `ZZODRIVE_TRASH_DAYS`), can be restored from the sidebar **Trash** view (or `/trash`, `/restore <id>` in the bot), and are only removed from Telegram on **Delete forever** / **Empty trash** or after expiry.
- Overwriting a file (WebDAV PUT or repeated uploads at the same path) keeps the previous Telegram message as a **version** (5 newest per path). Right-click a file → **Versions** to download, restore or delete old versions.

### 🔗 Share links

- Right-click any file → **Share…** creates a public link `/s/<token>` that can expire after N days, be protected by an access code (PBKDF2-hashed) and limited to N downloads. The link is served without LAN login if you expose the server; manage all links in **Settings → Share links**.

### 🔒 Encrypted file names

- Encrypted uploads can also encrypt the path stored in the channel caption (`ZZODRIVE_ENCRYPT_NAMES`, on by default; toggle in Settings → Encryption). Names are AES-256-GCM encrypted strings (`zzn1:…`), decrypted locally when the index is built or the caption is read.

### 🔐 Keychain (macOS)

- On macOS, the bot token, encryption password, API hash, proxy URL and LAN access token are stored in the login **Keychain** (service `ir.m38d1.zzodrive.config`) instead of plain `config.env`; existing values are migrated on first load. Set `ZZODRIVE_NO_KEYCHAIN=1` to opt out.

### 📄 Text, code and Markdown preview

- `.txt`, `.md`, source code and config files up to 1 MB open in the preview modal: Markdown is rendered (safely) and code is shown in a monospace pane. Other media keeps using inline preview/streaming.

### 🔄 Two-way local folder sync

- **Settings → Local folder sync** connects a folder on your computer with a folder in zzoDrive. **Preview changes** shows the plan, **Sync now** uploads/downloads changed files, detects conflicts (changed on both sides) without overwriting, and can mirror deletions. Sync state is stored in `~/.zzodrive/sync_state.json`.

### 🖥 Windows tray app

- `packaging/windows/` contains a small native tray wrapper (`zzoDriveTray.exe`, built with the built-in .NET `csc.exe`): it starts the bundled server, auto-mounts the WebDAV drive as `Z:` (toggleable, on by default), can start with Windows and offers the same menu actions as the macOS menu-bar app. See `packaging/windows/README.md`.

### 🔒 Real WebDAV locks and conditional requests

- WebDAV `LOCK` now creates a real exclusive write lock (with timeout, owner and lock token; files/directories under a lock return `423 Locked` until unlocked or expired), `UNLOCK` requires the matching token, and `PUT`/`DELETE`/`MOVE`/`COPY` respect `If-Match` / `If-None-Match` (`412`/`304`). Writes are serialized so concurrent uploads cannot race the index.

There is no zzoDrive account or cloud subscription: the web interface is served locally, and Telegram is the transport and storage layer, with no third-party servers in between.

## ⬇ Download

Get the archive for your system, extract it and run `zzodrive` inside the folder. On Linux you can also download the AppImage, make it executable and run it directly.

| System | Archive |
| :-- | :-- |
| 🪟 Windows x64 | [zzodrive-windows-x64.zip](https://github.com/pwoyam/zzodrive/releases/latest/download/zzodrive-windows-x64.zip) |
| 🐧 Linux x64 | [zzodrive-linux-x64.zip](https://github.com/pwoyam/zzodrive/releases/latest/download/zzodrive-linux-x64.zip) |
| 🐧 Linux x64 (AppImage) | [zzodrive-linux-x64.AppImage](https://github.com/pwoyam/zzodrive/releases/latest/download/zzodrive-linux-x64.AppImage) |
| 🍎 macOS Apple Silicon | [zzodrive-macos-arm64.zip](https://github.com/pwoyam/zzodrive/releases/latest/download/zzodrive-macos-arm64.zip) |
| 🍎 macOS Intel | [zzodrive-macos-x64.zip](https://github.com/pwoyam/zzodrive/releases/latest/download/zzodrive-macos-x64.zip) |

The macOS builds are not signed or notarized, so macOS may warn you on first launch.

On Linux, run the AppImage from a terminal (it needs a terminal window to stay open while the app is running):

```bash
chmod +x zzodrive-linux-x64.AppImage
./zzodrive-linux-x64.AppImage
```

If your system does not have FUSE installed, run it with `./zzodrive-linux-x64.AppImage --appimage-extract-and-run`.

## 🚀 Quick start

### 1. Prepare Telegram

1. Create a bot with [@BotFather](https://t.me/BotFather) and copy its **token**.
2. Create a **private channel** and add the bot as an administrator that can post, edit and delete messages.
3. Get the **channel ID** (it looks like `-1001234567890`), for example by forwarding a channel message to [@username_to_id_bot](https://t.me/username_to_id_bot).

### 2. Start zzoDrive

Run a release build, or run from source (needs Python 3.9+ and Git):

```bash
git clone https://github.com/pwoyam/zzodrive.git
cd zzodrive
bash start.sh        # macOS / Linux, installs dependencies on first run
```

```bat
start.bat            :: Windows, installs dependencies on first run
```

### 3. Connect

Your browser opens automatically (port `8765`, or the next free one). Enter the token and channel ID. The password and proxy are optional. **Restart the app once after this first setup** so that live sync starts.

To use bot commands, add your numeric Telegram ID (from [@userinfobot](https://t.me/userinfobot)) under **Settings → Telegram Owner ID**.

## 📱 Use it from your phone

With the phone and computer on the same Wi-Fi, start in LAN mode:

```bash
bash start-mobile.sh     # macOS / Linux
start-mobile.bat         # Windows (run install.bat first)
python run.py --mobile   # or directly; ZZODRIVE_LAN=1 also works
```

The terminal prints a link containing an access token. Open it on your phone.

> [!WARNING]
> LAN mode uses plain HTTP, so use it only on a network you trust. Do not forward the port to the internet. Do not press **Disable LAN access** while running in LAN mode: it removes the token check while the server is still open to the network. Close the app and start it normally instead.

## 🗂 Mount as a network drive (WebDAV)

zzoDrive also exposes a WebDAV endpoint, so it can appear in Finder (macOS) or File Explorer (Windows) as a real network drive:

```text
http://127.0.0.1:8765/dav/
```

- **macOS Finder:** press `⌘K`, enter `http://127.0.0.1:8765/dav/` and connect. The drive then shows up in Finder and in the sidebar. The macOS menu-bar build mounts it automatically as soon as the server is ready (**مانت خودکار در Finder** is on by default and can be toggled from its menu; if macOS asks for permission to control Finder the first time, allow it).
- **Windows:** use the tray wrapper in `packaging/windows/` (auto-mounts as `Z:`) or Map network drive → `http://127.0.0.1:8765/dav/`.
- **Access token:** in LAN mode use Basic auth with any username and your access token as the password.
- **What works:** browsing folders, uploads (PUT), downloads (GET, including media/Range), new folders (MKCOL), rename/move (MOVE), copy of single files (COPY), and delete (DELETE). Finder's `.DS_Store`/AppleDouble files are ignored automatically.
- The drive works while the app is running; folders are virtual and backed by the same Telegram channel as the dashboard. The menu-bar app also has an optional **اجرا در شروع سیستم** toggle that installs a LaunchAgent so it starts (and auto-mounts) after logging in.
- **Locking & concurrency:** `LOCK` creates a real exclusive write lock for a file or folder (timeout, owner and token; writes under a locked path return `423 Locked`), `UNLOCK` needs the matching token, `If-Match` / `If-None-Match` preconditions return `412`/`304`, and server-side writes are serialized so concurrent uploads cannot corrupt the index.
- **Versions & Trash:** a PUT that overwrites a file keeps the previous message as a version; DELETE moves files to Trash (restorable for 30 days) instead of deleting them immediately.

## 🤖 Bot commands

| Command | What it does |
| :-- | :-- |
| `/stats` | File count, total size, encrypted and split files |
| `/list 20` | Latest files (15 by default, 50 at most) |
| `/folders` | Browse folders with inline buttons (drill down, download files) |
| `/search report` | Search by name or path |
| `/get 123` | Send a file by ID (split/encrypted files: use the web app) |
| `/sync` | Rescan the channel for files the app does not know yet |
| `/trash` | List files in Trash |
| `/restore 123` | Restore a file from Trash |
| `/rebuild` | Scan the channel and add missing files to the index |
| `/help` | Show the commands |

## 🌍 Proxy

```text
tg://proxy?server=HOST&port=443&secret=SECRET
mtproxy://HOST:443?secret=SECRET
socks5://user:pass@127.0.0.1:1080
socks4://127.0.0.1:1080
http://127.0.0.1:8080
```

FakeTLS MTProxy (secrets starting with `ee`) is not supported.

## 🔐 Security

| | |
| :-- | :-- |
| **Cipher** | AES-256-CTR with HMAC-SHA256, checked before decrypting |
| **Key derivation** | PBKDF2-HMAC-SHA256 (600,000 iterations), then HKDF-SHA256 for separate encryption and authentication keys |
| **Per file** | Random salt and IV |
| **Default access** | Server listens on `127.0.0.1` only |

Know the limits:

- Encryption is **off by default**; turn it on in the upload window.
- File **contents** are encrypted. With the default settings the **file names/paths are encrypted too** in channel captions; the local `index.db` still stores readable paths.
- On macOS, secrets (bot token, password, API hash, proxy, LAN token) are stored in the login **Keychain**. Elsewhere they live in `~/.zzodrive/config.env` (chmod 600) — protect your user account.
- If you lose or change the password, files encrypted with the old one cannot be opened.
- The app ships with the public Telegram Desktop API credentials. You can set your own from [my.telegram.org](https://my.telegram.org) in Settings.
- Files encrypted with the legacy v1 format (PBKDF2, 200,000 iterations) remain readable; newly encrypted files always use the v2 format above.

## 🛠 Development

```bash
pip install -r requirements.txt pytest
pytest                                   # run the tests

pip install "pyinstaller>=6.0.0"
pyinstaller --clean --noconfirm zzodrive.spec   # output in dist/
```

**macOS menu-bar app (optional):** `packaging/macos/build_macos_app.sh` wraps the PyInstaller bundle in a native menu-bar app (`LSUIElement`, no Dock icon) with quick actions for opening the dashboard, auto-mounting the WebDAV drive in Finder, starting with the system (`اجرا در شروع سیستم`), restarting the server and opening the data folder. The icon is generated by `packaging/macos/generate_icon.swift`.

<details>
<summary><b>Project layout</b></summary>

```text
zzodrive/
├── run.py                  # launcher
└── zzodrive/
    ├── telegram_client.py  # upload, download, delete, captions
    ├── client_manager.py   # one persistent Telegram connection
    ├── fast_upload.py      # parallel and resumable upload
    ├── chunker.py          # split and merge large files
    ├── crypto.py           # encryption format
    ├── index.py            # SQLite file index
    ├── folders.py          # virtual folders
    ├── webdav.py           # WebDAV mount endpoint (/dav/)
    ├── sync_watcher.py     # picks up new channel files
    ├── bot_commands.py     # owner-only bot commands
    ├── proxy.py, proxies.py
    ├── auth.py, config.py
    └── web/                # Flask app, templates, CSS, JavaScript
```

</details>

## ❔ Troubleshooting

<details>
<summary><b>Files posted to the channel do not appear</b></summary>
<br>

Restart the app, especially after first setup or a proxy change. Only files posted while zzoDrive is running are reliably picked up.
</details>

<details>
<summary><b>Telegram does not connect</b></summary>
<br>

Check the bot token, the channel ID and the bot’s admin rights. If Telegram is blocked on your network, add a proxy and test it.
</details>

<details>
<summary><b>A large upload fails</b></summary>
<br>

The computer needs free disk space for temporary copies, up to about three times the file size for large encrypted files. Retrying an unencrypted upload within 12 hours resumes the parts already sent.
</details>

## 🤝 Contributing

[Issues](https://github.com/pwoyam/zzodrive/issues) and pull requests are welcome. Fork the repository, make a focused change, run the tests and open a pull request.

## 🇮🇷 فارسی

<div dir="rtl">

**zzoDrive** برنامه‌ای است که روی کامپیوتر خودتان اجرا می‌شود و یک کانال تلگرام را به درایو شخصی تبدیل می‌کند.

**شروع سریع**

1. در <code>@BotFather</code> یک ربات بسازید و توکن آن را بردارید.
2. یک کانال خصوصی بسازید، ربات را ادمین کنید و آیدی کانال را بگیرید.
3. برنامه را از <a href="https://github.com/pwoyam/zzodrive/releases/latest">صفحهٔ انتشارها</a> دانلود و اجرا کنید (یا از سورس با <code>start.sh</code> / <code>start.bat</code>). کاربران لینوکس می‌توانند نسخهٔ <code dir="ltr">zzodrive-linux-x64.AppImage</code> را هم دانلود و مستقیم اجرا کنند.
4. توکن و آیدی کانال را وارد کنید و یک بار برنامه را ببندید و دوباره باز کنید.

**امکانات:** پوشه‌بندی، آپلود موازی، تقسیم فایل‌های بزرگ، رمزنگاری اختیاری (با رمزگذاری نام‌ها)، پیش‌نمایش متن/کد/Markdown، چند پروکسی، دستورهای ربات، اتصال به‌عنوان درایو شبکه با WebDAV (با قفل واقعی و درخواست‌های شرطی)، زباله‌دان ۳۰ روزه، نسخه‌های فایل، پیوندهای اشتراک زمان‌دار/کددار، همگام‌سازی دوطرفهٔ پوشهٔ محلی، بازسازی ایندکس از کانال، ذخیرهٔ رمزها در Keychain مک، اپ نوار منو در مک و اپ سینی در ویندوز، دسترسی با گوشی و رابط فارسی.

**حتماً بدانید**

- فهرست فایل‌ها در پوشهٔ <code dir="ltr">~/.zzodrive</code> روی کامپیوتر شماست؛ اگر از دست برود، با «تنظیمات ← تعمیر و بازسازی ← اسکن کانال» (یا دستور <code dir="ltr">/rebuild</code>) از روی کپشن‌های کانال قابل بازسازی است. با این حال از آن نسخهٔ پشتیبان بگیرید.
- رمزنگاری به‌صورت پیش‌فرض خاموش است؛ وقتی روشن باشد، نام فایل‌ها و مسیرشان در کپشن کانال هم به‌صورت پیش‌فرض رمزگذاری می‌شود.
- در مک، توکن ربات، رمز رمزنگاری، API hash، پروکسی و توکن دسترسی LAN در Keychain ذخیره می‌شوند (با <code dir="ltr">ZZODRIVE_NO_KEYCHAIN=1</code> می‌توان خاموش کرد).
- حالت دسترسی از گوشی فقط برای شبکه‌های مطمئن است.
- رمزنگاری از AES-256-CTR همراه با HMAC-SHA256 و مشتق‌سازی کلید با PBKDF2-HMAC-SHA256 (۶۰۰٬۰۰۰ تکرار) و سپس HKDF-SHA256 استفاده می‌کند. فایل‌های رمزنگاری‌شده با قالب قدیمی v1 (۲۰۰٬۰۰۰ تکرار) هنوز خوانده می‌شوند.
- zzoDrive حساب ابری یا اشتراک جداگانه ندارد؛ رابط وب به‌صورت محلی اجرا می‌شود و تلگرام لایهٔ انتقال و ذخیره‌سازی فایل‌هاست.

</div>

---

<p align="center">
  <img src="zzodrive/web/static/images/icon-192.png" alt="" width="48"><br>
  Made by <a href="https://github.com/pwoyam">Pouya</a> · <a href="https://t.me/pwoyam">Telegram</a> · <a href="LICENSE">MIT License</a><br>
  <sub>If zzoDrive is useful to you, a ⭐ helps. zzoDrive is not affiliated with Telegram.</sub>
</p>
