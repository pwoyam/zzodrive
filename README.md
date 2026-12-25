::: {align="center"}
`<img src="https://img.shields.io/badge/zzoDrive-v3.0.0-2563EB?style=for-the-badge&logo=icloud&logoColor=white" alt="zzoDrive v3.0.0" />`{=html}

# zzoDrive

### Your files. Your cloud. Your control.

**A personal desktop cloud drive powered by Telegram.**

[Features](#-features) · [Download](#-download) · [Quick
start](#-quick-start) · [Security](#-security) ·
[فارسی](#-راهنمای-فارسی)

`<br/>`{=html}

[![License:
MIT](https://img.shields.io/badge/License-MIT-0F766E?style=flat-square)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-475569?style=flat-square)](#-download)
[![Release](https://img.shields.io/badge/Release-v3.0.0-2563EB?style=flat-square)](https://github.com/pwoyam/zzodrive/releases)
:::

------------------------------------------------------------------------

::: {align="center"}
## A cloud drive with a different backend

Keep your files accessible through a clean desktop experience while
Telegram acts as the storage layer.
:::

> **What is zzoDrive?**\
> zzoDrive is a desktop application that uses a Telegram channel as its
> file-storage backend and provides a web-based interface for managing
> files.

## ✦ Screenshots

```{=html}
<!-- Add your real screenshots to docs/images/ using these exact filenames. -->
```
```{=html}
<table>
```
```{=html}
<tr>
```
```{=html}
<td width="50%" align="center">
```
`<strong>`{=html}01 ---
Dashboard`</strong>`{=html}`<br/>`{=html}`<br/>`{=html}
`<img src="docs/images/dashboard.png" alt="zzoDrive dashboard screenshot" width="100%"/>`{=html}
`<sub>`{=html}Main dashboard and navigation`</sub>`{=html}
```{=html}
</td>
```
```{=html}
<td width="50%" align="center">
```
`<strong>`{=html}02 --- File
management`</strong>`{=html}`<br/>`{=html}`<br/>`{=html}
`<img src="docs/images/file-management.png" alt="zzoDrive file management screenshot" width="100%"/>`{=html}
`<sub>`{=html}Browse and manage stored files`</sub>`{=html}
```{=html}
</td>
```
```{=html}
</tr>
```
```{=html}
</table>
```
## ✦ Features

```{=html}
<table>
```
```{=html}
<tr>
```
```{=html}
<td width="50%" valign="top">
```
### ☁ Telegram-backed storage

Use a Telegram channel as the storage layer for your files.

### ⇧ Upload and download

Upload and retrieve files through the application interface, with
parallel transfer support.

### ▤ File organization

Browse stored content and work with remote paths.

    </td>
    <td width="50%" valign="top">

### ◈ Optional file encryption

Encrypt files before storage when encryption is enabled.

### ⌁ Proxy support

Connect through supported proxy types when your network requires it.

### ▣ Desktop, web interface

Run zzoDrive locally and use its browser-based interface.

    </td>

```{=html}
</tr>
```
```{=html}
</table>
```
## ⬇ Download

**Choose the package that matches your computer.**

  -------------------------------------------------------------------------------------------------------------------
  Platform                              Architecture Package
  --------------------- ---------------------------- ----------------------------------------------------------------
  Linux                                       x86_64 [Download](https://github.com/pwoyam/zzodrive/releases/latest)

  Windows                                     x86_64 [Download](https://github.com/pwoyam/zzodrive/releases/latest)

  macOS --- Intel                             x86_64 [Download](https://github.com/pwoyam/zzodrive/releases/latest)

  macOS --- Apple                              ARM64 [Download](https://github.com/pwoyam/zzodrive/releases/latest)
  Silicon                                            
  -------------------------------------------------------------------------------------------------------------------

`<a href="https://github.com/pwoyam/zzodrive/releases/latest">`{=html}`<img src="https://img.shields.io/badge/GET%20ZzoDrive-Latest%20Release-2563EB?style=for-the-badge&logo=github&logoColor=white" alt="Get zzoDrive latest release"/>`{=html}`</a>`{=html}

Packages are published on the GitHub Releases page. Check the release
assets and select the archive for your operating system and CPU
architecture.

### macOS note

The macOS builds are not signed or notarized with an Apple Developer ID.
macOS may display a security warning when you first open the
application. Only run software you downloaded from the official
repository, and follow Apple's current guidance for opening software
from an identified developer.

## ⚡ Quick start

### Option A --- Use a release build

1.  Open [GitHub
    Releases](https://github.com/pwoyam/zzodrive/releases/latest).
2.  Download the archive for your operating system and architecture.
3.  Extract the archive.
4.  Launch the application executable from the extracted folder.
5.  Complete the first-run setup in the browser interface.

### Option B --- Run from source

**Requirements:** Python 3.9 or newer and an internet connection for
dependency installation.

``` bash
git clone https://github.com/pwoyam/zzodrive.git
cd zzodrive

# Linux / macOS
chmod +x install.sh start.sh
./install.sh
./start.sh
```

On Windows, run:

``` bat
install.bat
start.bat
```

The installer scripts create a local virtual environment and install the
project dependencies.

## ⚙ First-run configuration

On first launch, open the setup page and provide the Telegram connection
details requested by the application:

-   **Bot token** --- create a bot with
    [@BotFather](https://t.me/BotFather).
-   **Channel ID** --- the Telegram channel used for file storage.
-   **Owner ID** --- optional, if requested for your intended access
    setup.
-   **Telegram API credentials** --- the application includes default
    API credentials; you can configure your own if needed.

Make sure the bot has the permissions required to access and post in the
storage channel. Keep your bot token and configuration private.

## ◈ Security

-   zzoDrive can encrypt files before uploading them when its encryption
    feature is enabled.
-   The current v2 encryption format uses **AES-256-CTR** with
    **HMAC-SHA256** authentication and **PBKDF2-HMAC-SHA256** key
    derivation (600,000 iterations).
-   Legacy v1 data uses a 200,000-iteration PBKDF2-HMAC-SHA256
    derivation path for compatibility.
-   Encryption is optional. Do not assume files are encrypted unless you
    enable the feature.
-   Protect your Telegram bot token, channel access and local
    configuration. Anyone with sufficient access to the Telegram storage
    channel may be able to access stored content that is not encrypted.

**Important:** Encryption does not replace secure account practices,
safe device access or backups. Keep your encryption password safe;
losing it may make encrypted data unrecoverable.

## 🧩 Proxy support

zzoDrive supports these proxy schemes in its proxy configuration:

-   MTProxy
-   SOCKS5
-   SOCKS4
-   HTTP

MTProxy FakeTLS (`ee` secret) is not supported.

## 🛠 Build from source

The project uses PyInstaller to build platform-specific application
bundles.

``` bash
python -m pip install -r requirements.txt
python -m pip install "pyinstaller>=6.0.0"
pyinstaller --clean --noconfirm zzodrive.spec
```

The build output is created in the `dist/` directory. Build on the
target operating system and architecture for native packages.

## ❔ Troubleshooting

```{=html}
<details>
```
```{=html}
<summary>
```
`<strong>`{=html}The application does not start`</strong>`{=html}
```{=html}
</summary>
```
-   Confirm that you extracted the complete archive.
-   Try launching the executable from a terminal to inspect error
    output.
-   If running from source, verify that the virtual environment and
    dependencies were installed successfully.

```{=html}
</details>
```
```{=html}
<details>
```
```{=html}
<summary>
```
`<strong>`{=html}Telegram connection or upload fails`</strong>`{=html}
```{=html}
</summary>
```
-   Check your internet connection and proxy configuration.
-   Confirm that the bot token is valid.
-   Verify that the bot can access the configured channel and has
    permission to post messages.
-   Check that the configured channel ID is correct.

```{=html}
</details>
```
```{=html}
<details>
```
```{=html}
<summary>
```
`<strong>`{=html}macOS blocks the application`</strong>`{=html}
```{=html}
</summary>
```
The macOS packages are unsigned and not notarized. macOS may require an
explicit user action before opening them. Verify that the archive came
from the official GitHub Releases page before proceeding.

```{=html}
</details>
```
## 🤝 Contributing

Issues and pull requests are welcome.

1.  Fork the repository.
2.  Create a focused feature or fix branch.
3.  Test your changes.
4.  Open a pull request with a clear description.

## 📄 License

zzoDrive is distributed under the [MIT License](LICENSE).

------------------------------------------------------------------------

::: {dir="rtl"}
# راهنمای فارسی

**zzoDrive** یک نرم‌افزار دسکتاپ برای مدیریت فایل است که از کانال تلگرام
به‌عنوان لایهٔ ذخیره‌سازی استفاده می‌کند و یک رابط کاربری تحت وب در اختیار
شما می‌گذارد.

## قابلیت‌ها

-   ذخیره‌سازی فایل‌ها با استفاده از کانال تلگرام
-   بارگذاری و دریافت فایل با پشتیبانی از انتقال موازی
-   مرور و مدیریت فایل‌ها از طریق رابط برنامه
-   رمزنگاری اختیاری فایل‌ها پیش از بارگذاری
-   پشتیبانی از پراکسی‌های MTProxy، SOCKS5، SOCKS4 و HTTP
-   نسخه‌های قابل اجرا برای ویندوز، لینوکس و مک

## دانلود

از صفحهٔ [آخرین انتشارها در
گیت‌هاب](https://github.com/pwoyam/zzodrive/releases/latest)، بستهٔ متناسب
با سیستم‌عامل و معماری پردازندهٔ خود را دریافت کنید.

  سیستم‌عامل             معماری
  --------------------- --------
  Linux                 x86_64
  Windows               x86_64
  macOS Intel           x86_64
  macOS Apple Silicon   ARM64

## راه‌اندازی سریع

1.  فایل متناسب با سیستم‌عامل خود را از صفحهٔ انتشارها دانلود کنید.
2.  آرشیو را استخراج کنید.
3.  فایل اجرایی برنامه را اجرا کنید.
4.  در راه‌اندازی اولیه، اطلاعات اتصال تلگرام را وارد کنید.

برای اجرای نسخهٔ سورس، به Python نسخهٔ 3.9 یا جدیدتر نیاز دارید. در لینوکس
و مک از `install.sh` و `start.sh` و در ویندوز از `install.bat` و
`start.bat` استفاده کنید.

## امنیت

رمزنگاری فایل اختیاری است و باید آن را فعال کنید. قالب رمزنگاری فعلی v2
از AES-256-CTR، احراز اصالت HMAC-SHA256 و مشتق‌سازی کلید
PBKDF2-HMAC-SHA256 با ۶۰۰٬۰۰۰ تکرار استفاده می‌کند. اطلاعات محرمانهٔ ربات
و رمز عبور رمزنگاری را در اختیار دیگران قرار ندهید.

**نکتهٔ macOS:** نسخه‌های مک با گواهی Apple Developer امضا و notarize
نشده‌اند؛ بنابراین ممکن است macOS هنگام اجرای نخست هشدار امنیتی نمایش
دهد.

## مشارکت و مجوز

گزارش خطا و پیشنهاد بهبود از طریق بخش Issues و Pull Requests مخزن قابل
ارائه است. این پروژه تحت مجوز MIT منتشر می‌شود.
:::

------------------------------------------------------------------------

::: {align="center"}
**Built with Python · Powered by Telegram**

[GitHub Repository](https://github.com/pwoyam/zzodrive) ·
[Releases](https://github.com/pwoyam/zzodrive/releases) · [Report an
issue](https://github.com/pwoyam/zzodrive/issues)
:::
