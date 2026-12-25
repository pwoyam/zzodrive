::: {align="center"}
# zzoDrive

### Your personal cloud drive, powered by Telegram.

**A free, open-source desktop application for uploading, organizing,
downloading, and streaming files through your own Telegram account.**

[![Release](https://img.shields.io/github/v/release/pwoyam/zzodrive?display_name=tag&color=blue)](https://github.com/pwoyam/zzodrive/releases)
[![License:
MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Platforms](https://img.shields.io/badge/platforms-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey)](https://github.com/pwoyam/zzodrive/releases)

[English](#english) · [فارسی](#فارسی)
:::

------------------------------------------------------------------------

## English

## What is zzoDrive?

**zzoDrive** turns a Telegram bot and a private Telegram channel into a
personal file-storage space. It runs a lightweight web interface on your
computer, so you can manage your files from your browser without relying
on a separate storage provider or subscription.

Files are stored in your Telegram channel. zzoDrive keeps a local file
index and provides tools to upload, browse, search, download, and stream
supported media.

> **Important:** Telegram is the storage provider. Files that you do not
> encrypt in zzoDrive are uploaded as ordinary Telegram files.
> Telegram's cloud storage is not the same as end-to-end encrypted
> Secret Chats.

## Highlights

-   **Simple web interface** --- use zzoDrive from your desktop browser.
-   **File and folder uploads** --- upload individual files or folders
    while retaining their folder paths.
-   **Transfer progress** --- monitor upload and download progress,
    including transfer speed.
-   **Parallel transfers** --- use parallel connections for faster
    transfers where the network allows.
-   **Large-file support** --- files above the normal single-upload
    threshold are split into parts and reassembled on download.
-   **Search and file statistics** --- find files and review storage
    statistics.
-   **Media streaming** --- stream supported audio and video formats
    from the interface.
-   **Optional file encryption** --- encrypt selected files locally
    before uploading.
-   **Proxy support** --- connect through MTProxy, SOCKS4, SOCKS5, or
    HTTP proxies.
-   **English and Persian interface** --- including Persian
    right-to-left layout.
-   **Local-first access** --- the web server listens on localhost by
    default; LAN access is an explicit opt-in.

## Download

Download the package for your operating system from **[GitHub
Releases](https://github.com/pwoyam/zzodrive/releases)**.

  Operating system   Architecture            Release asset
  ------------------ ----------------------- ----------------------------
  Windows            x86_64 (64-bit)         `zzodrive-windows-x64.zip`
  macOS              Intel (x86_64)          `zzodrive-macos-x64.zip`
  macOS              Apple Silicon (ARM64)   `zzodrive-macos-arm64.zip`
  Linux              x86_64 (64-bit)         `zzodrive-linux-x64.zip`

1.  Download the ZIP for your operating system and architecture.
2.  Extract the archive.
3.  Run the `zzodrive` executable (`zzodrive.exe` on Windows).
4.  Keep the application process or terminal window open while using
    zzoDrive.
5.  Your browser should open automatically. If it does not, visit
    **http://127.0.0.1:8765** (the port may increase if that port is
    already in use).

**No separate Python installation is required when using a release
package.**

### macOS: first launch

The macOS builds are currently **unsigned and not notarized**. macOS may
therefore block the first launch with a security warning. This does not
mean that the application has been notarized or approved by Apple.

If you downloaded the release from this repository and have verified
that it is the intended file:

1.  Extract the ZIP.
2.  In Finder, Control-click (or right-click) the `zzodrive` executable
    and choose **Open**.
3.  Review the macOS warning and choose **Open** if you trust the file.

Depending on your macOS version, you may instead need to open **System
Settings → Privacy & Security** and use **Open Anyway** for the blocked
application. Do not bypass this warning for files from untrusted
sources.

## First-time setup

You need a Telegram bot and a private channel. The bot must be an
administrator in that channel and have permission to post messages.

### 1. Create a Telegram bot

1.  Open Telegram and start a chat with
    [@BotFather](https://t.me/BotFather).
2.  Send `/newbot` and follow the instructions.
3.  Copy the bot token and keep it private.

Anyone who obtains your bot token may be able to control your bot. Never
publish it or include it in screenshots, logs, or support requests.

### 2. Create a private channel

1.  Create a new **private Telegram channel**.
2.  Add the bot you created as a channel administrator.
3.  Grant it permission to post messages.

Use a channel dedicated to zzoDrive. Do not use a public channel for
private files.

### 3. Get the channel ID

Obtain the numeric ID of your private channel. One common method is to
forward a channel message to a Telegram ID lookup bot, such as
[@username_to_id_bot](https://t.me/username_to_id_bot).

Only use a lookup bot you trust. Forwarding a message reveals that
message to the bot. Do not send your bot token or other credentials to
an ID lookup bot.

### 4. Configure zzoDrive

Open zzoDrive in your browser and enter the bot token and numeric
channel ID in the setup screen. Save the settings and connect.

### 5. Optional: configure a proxy

If Telegram is unreachable or unreliable on your network, configure a
proxy in the application.

Examples of supported URL formats:

``` text
MTProxy: tg://proxy?server=HOST&port=PORT&secret=SECRET
SOCKS5:  socks5://127.0.0.1:1080
SOCKS4:  socks4://127.0.0.1:1080
HTTP:    http://127.0.0.1:8080
```

Use the actual connection details supplied by your proxy provider. A
proxy does not provide file encryption by itself.

## File encryption

Encryption is **optional and selected per file**. When enabled, zzoDrive
encrypts the file on your computer before uploading it to Telegram. The
encrypted file is not stored in Telegram as its original readable
content.

The current encryption format (v2) uses:

-   **AES-256-CTR** for file encryption.
-   **HMAC-SHA256** for integrity verification.
-   **PBKDF2-HMAC-SHA256** with 600,000 iterations for key derivation.
-   **HKDF-SHA256** to derive separate encryption and authentication
    keys.
-   A unique random salt and initialization vector for each encrypted
    file.

zzoDrive can also read legacy v1 encrypted files created by older
versions, which used PBKDF2-HMAC-SHA256 with 200,000 iterations.

### Encryption password: read carefully

-   Choose a strong, unique password and keep a secure backup of it.
-   **If you lose the password, zzoDrive cannot recover the encrypted
    file.**
-   Changing or removing the configured password does not re-encrypt
    files already stored in Telegram.
-   Do not assume that setting a password automatically encrypts every
    upload. Encryption must be selected for the files you want to
    protect.
-   Keep an independent backup of important files and their passwords.

Encryption protects the contents of files encrypted by zzoDrive. It does
not hide all metadata, such as file size, upload timing, or other
information visible to Telegram.

## Privacy and network access

-   By default, the local web interface binds to **127.0.0.1** and is
    intended for use on the same computer.
-   LAN access is disabled by default. Enabling it exposes the interface
    to your local network and requires an access token.
-   Your Telegram bot token and application settings are stored locally
    in the user's `.zzodrive` configuration directory.
-   Files are stored in your Telegram channel, not on a
    zzoDrive-operated storage server.
-   Unencrypted files are accessible to Telegram according to Telegram's
    service and account policies.
-   zzoDrive is open source. Review the source code and permissions
    before using it with sensitive data.

### Enabling local-network access

For advanced users who want to access zzoDrive from another device on
the same network, start it with LAN mode enabled:

**macOS / Linux**

``` bash
ZZODRIVE_LAN=1 ./zzodrive
```

If running from source:

``` bash
ZZODRIVE_LAN=1 python run.py
```

**Windows PowerShell**

``` powershell
$env:ZZODRIVE_LAN="1"
.\zzodrive.exe
```

LAN mode displays an access token in the application terminal. Treat
that token as a password: share it only with devices and people you
trust. Avoid exposing the service directly to the public internet.

## Run from source

### Requirements

-   Python 3.9 or newer
-   Git
-   An internet connection to install dependencies and connect to
    Telegram

### macOS / Linux

``` bash
git clone https://github.com/pwoyam/zzodrive.git
cd zzodrive
bash install.sh
./start.sh
```

### Windows

``` bat
git clone https://github.com/pwoyam/zzodrive.git
cd zzodrive
install.bat
start.bat
```

The launcher starts the local web server and opens your browser. If the
browser does not open automatically, visit the local URL printed in the
terminal.

## Troubleshooting

  -----------------------------------------------------------------------
  Problem                             What to check
  ----------------------------------- -----------------------------------
  The browser does not open           Keep the terminal window open and
                                      visit the local URL printed by
                                      zzoDrive.

  Telegram connection fails           Check the bot token, channel ID,
                                      bot administrator permissions, and
                                      network connectivity.

  Uploads fail or stall               Check available disk space,
                                      Telegram connectivity, proxy
                                      settings, and whether the bot can
                                      post in the channel.

  Files do not appear in the list     Confirm that the file was uploaded
                                      through zzoDrive or that the app
                                      was running when a new channel file
                                      was posted.

  Encrypted file cannot be opened     Verify the encryption password. The
                                      password cannot be recovered by
                                      zzoDrive.

  macOS blocks the application        The current macOS builds are
                                      unsigned and not notarized; follow
                                      the first-launch guidance above
                                      only if you trust the downloaded
                                      file.
  -----------------------------------------------------------------------

## Development

Run the test suite from the repository root:

``` bash
python -m pip install -r requirements.txt
python -m pytest
```

Build a desktop bundle locally (requires PyInstaller):

``` bash
python -m pip install "pyinstaller>=6.0.0"
pyinstaller --clean --noconfirm zzodrive.spec
```

## License

zzoDrive is distributed under the **MIT License**. See
[LICENSE](LICENSE) for details.

## Support and contributions

-   **Bug reports and feature requests:** [GitHub
    Issues](https://github.com/pwoyam/zzodrive/issues)
-   **Source code:** [GitHub
    Repository](https://github.com/pwoyam/zzodrive)
-   **Downloads:** [GitHub
    Releases](https://github.com/pwoyam/zzodrive/releases)

If zzoDrive is useful to you, consider giving the repository a ⭐.

------------------------------------------------------------------------

## فارسی

## zzoDrive چیست؟

**zzoDrive** یک نرم‌افزار دسکتاپ رایگان و متن‌باز است که با استفاده از یک
ربات تلگرام و یک کانال خصوصی، فضایی برای ذخیره و مدیریت فایل‌ها در اختیار
شما قرار می‌دهد.

برنامه روی کامپیوتر خودتان اجرا می‌شود و رابط کاربری آن از طریق مرورگر در
دسترس است. فایل‌ها در کانال تلگرام شما ذخیره می‌شوند و zzoDrive امکان
آپلود، مرور، جست‌وجو، دانلود و پخش آنلاین رسانه‌های پشتیبانی‌شده را فراهم
می‌کند.

> **نکتهٔ مهم:** فضای ذخیره‌سازی فایل‌ها تلگرام است. فایل‌هایی که در
> zzoDrive رمزنگاری نمی‌کنید، به‌صورت فایل معمولی در تلگرام آپلود می‌شوند.
> فضای ابری تلگرام معادل Secret Chat با رمزنگاری سرتاسری نیست.

## قابلیت‌ها

-   **رابط کاربری تحت وب:** مدیریت فایل‌ها از طریق مرورگر کامپیوتر.
-   **آپلود فایل و پوشه:** امکان آپلود فایل‌های تکی و پوشه‌ها با حفظ مسیر
    پوشه‌ها.
-   **نمایش پیشرفت انتقال:** مشاهدهٔ وضعیت و سرعت آپلود و دانلود.
-   **انتقال موازی:** استفاده از چند اتصال هم‌زمان برای بهبود سرعت، در
    صورت پشتیبانی شبکه.
-   **پشتیبانی از فایل‌های بزرگ:** تقسیم فایل‌های بزرگ به چند بخش و اتصال
    مجدد آن‌ها هنگام دانلود.
-   **جست‌وجو و آمار:** جست‌وجوی فایل‌ها و مشاهدهٔ آمار فضای ذخیره‌شده.
-   **پخش آنلاین رسانه:** پخش فرمت‌های پشتیبانی‌شدهٔ صوتی و تصویری.
-   **رمزنگاری اختیاری:** رمزنگاری فایل روی کامپیوتر، پیش از ارسال به
    تلگرام.
-   **پشتیبانی از پروکسی:** MTProxy، SOCKS4، SOCKS5 و HTTP.
-   **رابط فارسی و انگلیسی:** همراه با پشتیبانی از چیدمان راست‌به‌چپ
    فارسی.
-   **دسترسی محلی:** سرور به‌صورت پیش‌فرض فقط روی کامپیوتر خودتان در دسترس
    است؛ دسترسی شبکهٔ محلی باید جداگانه فعال شود.

## دانلود

برای دریافت نسخهٔ مناسب سیستم‌عامل خود به صفحهٔ **[GitHub
Releases](https://github.com/pwoyam/zzodrive/releases)** مراجعه کنید.

  سیستم‌عامل   معماری                  نام فایل
  ----------- ----------------------- ----------------------------
  ویندوز      x86_64 (۶۴ بیتی)        `zzodrive-windows-x64.zip`
  مک          Intel (x86_64)          `zzodrive-macos-x64.zip`
  مک          Apple Silicon (ARM64)   `zzodrive-macos-arm64.zip`
  لینوکس      x86_64 (۶۴ بیتی)        `zzodrive-linux-x64.zip`

مراحل اجرا:

1.  فایل ZIP مربوط به سیستم‌عامل و معماری خود را دانلود کنید.
2.  فایل ZIP را از حالت فشرده خارج کنید.
3.  فایل اجرایی `zzodrive` را اجرا کنید؛ در ویندوز نام فایل
    `zzodrive.exe` است.
4.  هنگام استفاده از برنامه، پنجرهٔ ترمینال یا فرایند برنامه را نبندید.
5.  مرورگر باید به‌صورت خودکار باز شود. اگر باز نشد، آدرس
    **http://127.0.0.1:8765** را وارد کنید. اگر این پورت اشغال باشد،
    برنامه ممکن است از پورت بعدی استفاده کند.

**برای استفاده از فایل‌های آمادهٔ انتشار، نصب جداگانهٔ Python لازم نیست.**

### اجرای اولیه در macOS

نسخه‌های فعلی macOS **امضای دیجیتال توسعه‌دهنده و Notarization اپل را
ندارند**. بنابراین ممکن است macOS در اولین اجرا به دلیل تنظیمات امنیتی
جلوی اجرای برنامه را بگیرد. این موضوع به معنی تأیید یا Notarize شدن
برنامه توسط اپل نیست.

اگر فایل را مستقیماً از مخزن رسمی zzoDrive دریافت کرده‌اید و از معتبر بودن
آن مطمئن هستید:

1.  فایل ZIP را Extract کنید.
2.  در Finder روی فایل اجرایی `zzodrive` راست‌کلیک کنید یا با نگه‌داشتن
    Control روی آن کلیک کنید.
3.  گزینهٔ **Open** را انتخاب کنید.
4.  هشدار macOS را بررسی کنید و فقط در صورت اعتماد به فایل، اجرای آن را
    تأیید کنید.

بسته به نسخهٔ macOS ممکن است لازم باشد به مسیر **System Settings →
Privacy & Security** بروید و برای برنامهٔ مسدودشده گزینهٔ **Open Anyway**
را انتخاب کنید. این محدودیت را برای فایل‌هایی که از منابع نامعتبر دریافت
شده‌اند دور نزنید.

## راه‌اندازی اولیه

برای استفاده از zzoDrive به یک ربات تلگرام و یک کانال خصوصی نیاز دارید.
ربات باید ادمین کانال باشد و اجازهٔ ارسال پیام داشته باشد.

### ۱. ساخت ربات تلگرام

1.  در تلگرام به [@BotFather](https://t.me/BotFather) پیام بدهید.
2.  دستور `/newbot` را ارسال کنید و مراحل ساخت ربات را انجام دهید.
3.  توکن ربات را دریافت و در جای امن نگهداری کنید.

هر کسی که به توکن ربات دسترسی داشته باشد ممکن است بتواند ربات شما را
کنترل کند. توکن را در GitHub، تصویر صفحه، گزارش خطا یا پیام پشتیبانی
منتشر نکنید.

### ۲. ساخت کانال خصوصی

1.  یک **کانال خصوصی (Private Channel)** جدید در تلگرام بسازید.
2.  رباتی را که ساخته‌اید به‌عنوان ادمین به کانال اضافه کنید.
3.  مجوز ارسال پیام را برای ربات فعال کنید.

بهتر است یک کانال اختصاصی برای zzoDrive بسازید. برای فایل‌های خصوصی از
کانال عمومی استفاده نکنید.

### ۳. دریافت شناسهٔ کانال

به شناسهٔ عددی کانال (Channel ID) نیاز دارید. یکی از روش‌های رایج این است
که یک پیام از کانال را برای یک ربات دریافت شناسه، مانند
[@username_to_id_bot](https://t.me/username_to_id_bot)، فوروارد کنید.

فقط از رباتی استفاده کنید که به آن اعتماد دارید؛ با فوروارد کردن پیام،
محتوای همان پیام در اختیار آن ربات قرار می‌گیرد. توکن ربات یا اطلاعات
ورود خود را هرگز برای ربات دریافت شناسه ارسال نکنید.

### ۴. تنظیم zzoDrive

برنامه را اجرا کنید و در صفحهٔ راه‌اندازی، توکن ربات و شناسهٔ عددی کانال را
وارد کنید. تنظیمات را ذخیره و اتصال را برقرار کنید.

### ۵. تنظیم اختیاری پروکسی

اگر تلگرام در شبکهٔ شما در دسترس نیست یا اتصال پایداری ندارد، می‌توانید از
بخش تنظیمات برنامه پروکسی تعریف کنید.

نمونهٔ قالب آدرس پروکسی‌های پشتیبانی‌شده:

``` text
MTProxy: tg://proxy?server=HOST&port=PORT&secret=SECRET
SOCKS5:  socks5://127.0.0.1:1080
SOCKS4:  socks4://127.0.0.1:1080
HTTP:    http://127.0.0.1:8080
```

مقادیر واقعی را از ارائه‌دهندهٔ پروکسی خود دریافت کنید. پروکسی به‌تنهایی
فایل‌ها را رمزنگاری نمی‌کند.

## رمزنگاری فایل‌ها

رمزنگاری در zzoDrive **اختیاری و برای هر فایل جداگانه** است. اگر
رمزنگاری را فعال کنید، فایل پیش از آپلود و روی کامپیوتر شما رمز می‌شود؛
در نتیجه محتوای اصلی فایل به شکل عادی در تلگرام ذخیره نخواهد شد.

قالب فعلی رمزنگاری (نسخهٔ v2) از موارد زیر استفاده می‌کند:

-   **AES-256-CTR** برای رمزنگاری فایل.
-   **HMAC-SHA256** برای بررسی صحت و یکپارچگی داده.
-   **PBKDF2-HMAC-SHA256** با ۶۰۰٬۰۰۰ تکرار برای مشتق‌سازی کلید.
-   **HKDF-SHA256** برای تولید کلیدهای جداگانهٔ رمزنگاری و احراز اصالت.
-   Salt و IV تصادفی و منحصربه‌فرد برای هر فایل رمزنگاری‌شده.

فایل‌های رمزنگاری‌شدهٔ قدیمی با قالب v1 نیز همچنان قابل خواندن هستند. قالب
قدیمی از PBKDF2-HMAC-SHA256 با ۲۰۰٬۰۰۰ تکرار استفاده می‌کرد.

### هشدار مهم دربارهٔ رمز

-   یک رمز قوی و منحصربه‌فرد انتخاب کنید و نسخهٔ پشتیبان امنی از آن نگه
    دارید.
-   **اگر رمز را گم کنید، zzoDrive امکان بازیابی فایل رمزنگاری‌شده را
    ندارد.**
-   تغییر یا حذف رمز تنظیم‌شده، فایل‌هایی را که قبلاً در تلگرام ذخیره
    شده‌اند دوباره رمزنگاری نمی‌کند.
-   تنظیم رمز به این معنی نیست که تمام آپلودها به‌صورت خودکار رمز می‌شوند؛
    باید رمزنگاری را برای فایل‌های موردنظر فعال کنید.
-   از فایل‌های مهم و رمزهای آن‌ها نسخهٔ پشتیبان مستقل داشته باشید.

رمزنگاری، محتوای فایل‌هایی را محافظت می‌کند که با zzoDrive رمز شده‌اند؛ اما
لزوماً تمام فراداده‌ها، مانند اندازهٔ فایل، زمان آپلود و اطلاعات قابل
مشاهده برای تلگرام را مخفی نمی‌کند.

## حریم خصوصی و دسترسی شبکه

-   در حالت پیش‌فرض، رابط وب روی **127.0.0.1** اجرا می‌شود و فقط از همان
    کامپیوتر قابل دسترسی است.
-   دسترسی از شبکهٔ محلی (LAN) به‌صورت پیش‌فرض غیرفعال است. فعال‌سازی آن،
    رابط را در شبکهٔ محلی در دسترس قرار می‌دهد و به توکن دسترسی نیاز دارد.
-   توکن ربات و تنظیمات برنامه به‌صورت محلی در پوشهٔ `.zzodrive` کاربر
    ذخیره می‌شوند.
-   فایل‌ها در کانال تلگرام شما ذخیره می‌شوند، نه روی سرور ذخیره‌سازی متعلق
    به zzoDrive.
-   فایل‌های رمزنگاری‌نشده تابع سیاست‌ها و سطح دسترسی سرویس تلگرام هستند.
-   zzoDrive متن‌باز است؛ پیش از سپردن اطلاعات حساس به آن می‌توانید کد
    منبع و مجوزهایش را بررسی کنید.

### فعال‌سازی دسترسی در شبکهٔ محلی

این قابلیت برای کاربرانی است که می‌خواهند از دستگاه دیگری در همان شبکه،
مثلاً موبایل، به zzoDrive دسترسی داشته باشند.

**macOS / Linux**

``` bash
ZZODRIVE_LAN=1 ./zzodrive
```

اگر برنامه را از سورس اجرا می‌کنید:

``` bash
ZZODRIVE_LAN=1 python run.py
```

**Windows PowerShell**

``` powershell
$env:ZZODRIVE_LAN="1"
.\zzodrive.exe
```

در حالت LAN، توکن دسترسی در پنجرهٔ ترمینال نمایش داده می‌شود. با این توکن
مانند رمز عبور رفتار کنید و آن را فقط با دستگاه‌ها و افراد مورد اعتماد به
اشتراک بگذارید. سرویس را مستقیماً در اینترنت عمومی در معرض دسترسی قرار
ندهید.

## اجرا از روی سورس

### پیش‌نیازها

-   Python نسخهٔ 3.9 یا جدیدتر
-   Git
-   اتصال اینترنت برای نصب وابستگی‌ها و ارتباط با تلگرام

### macOS / Linux

``` bash
git clone https://github.com/pwoyam/zzodrive.git
cd zzodrive
bash install.sh
./start.sh
```

### Windows

``` bat
git clone https://github.com/pwoyam/zzodrive.git
cd zzodrive
install.bat
start.bat
```

برنامه سرور محلی را اجرا می‌کند و مرورگر را باز می‌کند. اگر مرورگر خودکار
باز نشد، آدرس محلی نمایش‌داده‌شده در ترمینال را وارد کنید.

## عیب‌یابی

  -----------------------------------------------------------------------
  مشکل                                مواردی که باید بررسی کنید
  ----------------------------------- -----------------------------------
  مرورگر باز نمی‌شود                   پنجرهٔ ترمینال را باز نگه دارید و
                                      آدرس محلی چاپ‌شده توسط برنامه را در
                                      مرورگر وارد کنید.

  اتصال تلگرام برقرار نمی‌شود          توکن ربات، شناسهٔ کانال، ادمین بودن
                                      ربات، مجوز ارسال پیام و اتصال شبکه
                                      را بررسی کنید.

  آپلود متوقف می‌شود یا خطا می‌دهد      فضای دیسک، اتصال تلگرام، تنظیمات
                                      پروکسی و مجوز ارسال پیام ربات در
                                      کانال را بررسی کنید.

  فایل در فهرست نمایش داده نمی‌شود     بررسی کنید فایل با zzoDrive آپلود
                                      شده باشد یا برنامه هنگام ارسال فایل
                                      جدید به کانال در حال اجرا بوده
                                      باشد.

  فایل رمزنگاری‌شده باز نمی‌شود         رمز را بررسی کنید. zzoDrive امکان
                                      بازیابی رمز گم‌شده را ندارد.

  macOS اجازهٔ اجرا نمی‌دهد             نسخه‌های فعلی macOS امضا و Notarize
                                      نشده‌اند؛ فقط در صورت اعتماد به فایل
                                      دانلودشده، راهنمای اجرای اولیهٔ بالا
                                      را دنبال کنید.
  -----------------------------------------------------------------------

## توسعه و مشارکت

برای اجرای تست‌ها از ریشهٔ مخزن:

``` bash
python -m pip install -r requirements.txt
python -m pytest
```

برای ساخت نسخهٔ اجرایی با PyInstaller:

``` bash
python -m pip install "pyinstaller>=6.0.0"
pyinstaller --clean --noconfirm zzodrive.spec
```

## مجوز

zzoDrive تحت **مجوز MIT** منتشر می‌شود. برای جزئیات به فایل
[LICENSE](LICENSE) مراجعه کنید.

## پشتیبانی و مشارکت

-   **گزارش باگ و پیشنهاد قابلیت:** [GitHub
    Issues](https://github.com/pwoyam/zzodrive/issues)
-   **کد منبع:** [مخزن GitHub](https://github.com/pwoyam/zzodrive)
-   **دریافت نسخه‌ها:** [GitHub
    Releases](https://github.com/pwoyam/zzodrive/releases)

اگر zzoDrive برایتان مفید است، با ⭐ دادن به مخزن از توسعهٔ آن حمایت
کنید.

------------------------------------------------------------------------

::: {align="center"}
**Made with care for a simpler personal cloud.**
:::

