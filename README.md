# zzoDrive

<p align="center">
  <strong>Turn Telegram into your personal cloud drive.</strong><br>
  A desktop app for uploading, organizing, and downloading files through your own Telegram bot and private channel.
</p>

<p align="center">
  <a href="https://github.com/pwoyam/zzodrive/releases"><img src="https://img.shields.io/github/v/release/pwoyam/zzodrive?style=for-the-badge&color=2563eb" alt="Latest release"></a>
  <a href="https://github.com/pwoyam/zzodrive/blob/main/LICENSE"><img src="https://img.shields.io/github/license/pwoyam/zzodrive?style=for-the-badge" alt="MIT License"></a>
  <a href="https://github.com/pwoyam/zzodrive/stargazers"><img src="https://img.shields.io/github/stars/pwoyam/zzodrive?style=for-the-badge" alt="GitHub stars"></a>
  <a href="https://github.com/pwoyam/zzodrive/releases"><img src="https://img.shields.io/github/downloads/pwoyam/zzodrive/total?style=for-the-badge" alt="Downloads"></a>
</p>

<p align="center">
  <a href="#-english">English</a> · <a href="#-فارسی">فارسی</a> · <a href="https://github.com/pwoyam/zzodrive/releases">Download</a>
</p>

---

## 🇬🇧 English

### Your files. Your Telegram. Your control.

zzoDrive turns a Telegram bot and a private channel into a personal file-storage workflow. Manage your files from a clean, locally hosted web interface—without running a separate cloud-storage server.

### What you can do

| Capability | Description |
| --- | --- |
| **File management** | Browse, organize, and search your stored files. |
| **Drag & drop uploads** | Add files through the web interface. |
| **Folder uploads** | Upload folders while preserving their directory structure. |
| **Fast transfers** | Parallel transfer support with progress and speed information. |
| **Optional file encryption** | Encrypt individual files before they are uploaded. |
| **Proxy support** | Connect through MTProxy, SOCKS4, SOCKS5, or HTTP proxies. |
| **Bilingual interface** | Use the interface in English or Persian (RTL). |
| **Local web interface** | The app serves its interface on your own machine. |

### Get zzoDrive

**The latest release is v2.2.0.** Pre-built packages are currently published for Windows x64 and Linux x64.

<p align="center">
  <a href="https://github.com/pwoyam/zzodrive/releases/latest"><img src="https://img.shields.io/badge/Download-Latest%20Release-2563eb?style=for-the-badge" alt="Download latest release"></a>
</p>

| Platform | Package |
| --- | --- |
| Windows x64 | `zzodrive-windows-x64.zip` |
| Linux x64 | `zzodrive-linux-x64.zip` |
| macOS | Run from source (instructions below). |

Download the package for your platform from [GitHub Releases](https://github.com/pwoyam/zzodrive/releases/latest), extract it, and launch the executable. Follow any platform-specific instructions shown in the release or included files.

### Run from source

**Requirements:** Python 3 and Git.

**macOS / Linux**

```bash
git clone https://github.com/pwoyam/zzodrive.git
cd zzodrive
bash install.sh
./start.sh
```

**Windows**

```bat
git clone https://github.com/pwoyam/zzodrive.git
cd zzodrive
install.bat
start.bat
```

The local interface opens at:

```
http://127.0.0.1:8765
```

### First-time setup

You need a Telegram bot and a private channel. Keep your bot token private.

1. **Create a bot.** Open [@BotFather](https://t.me/BotFather), send `/newbot`, follow the prompts, and copy the token.
2. **Create a private channel.** Create a Telegram private channel and add your bot as an administrator with permission to post messages.
3. **Find the channel ID.** Use a trusted method to obtain the channel's numeric ID.
4. **Configure zzoDrive.** Enter the bot token and channel ID in the setup screen.
5. **Optional: configure a proxy.** If your network requires one, enter an MTProxy, SOCKS, or HTTP proxy URL.
6. **Optional: set an encryption password.** Enable file encryption and choose a strong, unique password.

Start zzoDrive and connect. You can then begin uploading and managing files.

> **Important:** Never share your bot token. Anyone who obtains it may be able to control your bot. Treat your encryption password as irreplaceable: files encrypted with a lost password may not be recoverable.

### File encryption

Encryption is optional and is applied per file. The current v2 format uses:

- **AES-256-CTR** for file encryption.
- **HMAC-SHA256** to authenticate the encrypted file and detect tampering.
- **PBKDF2-HMAC-SHA256** with 600,000 iterations for key derivation.
- **HKDF-SHA256** to derive separate encryption and authentication keys.
- A per-file random salt and initialization vector.

Legacy v1 encrypted files remain readable by the application. The v1 format uses the legacy 200,000-iteration PBKDF2 derivation.

**Security note:** Keep your password safe and maintain independent backups of important files. Encryption does not protect files while they are open on your computer, and your Telegram account and bot credentials should also be secured.

### Privacy and architecture

- The web interface is hosted locally by zzoDrive.
- Telegram is used as the file transport and storage layer.
- There is no separate zzoDrive cloud-storage account or subscription service.
- Review the source code and configure your Telegram bot/channel permissions according to your needs.

### License

zzoDrive is distributed under the [MIT License](LICENSE).

---

## 🇮🇷 فارسی

### تلگرام شما، فضای ذخیره‌سازی شخصی شما

**zzoDrive** یک برنامه دسکتاپ است که با استفاده از ربات و کانال خصوصی تلگرام، یک فضای ذخیره‌سازی شخصی در اختیار شما قرار می‌دهد. فایل‌ها را از طریق یک رابط وب محلی آپلود، دسته‌بندی، جست‌وجو و دانلود کنید؛ بدون نیاز به راه‌اندازی یک سرور ابری جداگانه.

### امکانات

| قابلیت | توضیح |
| --- | --- |
| **مدیریت فایل‌ها** | مشاهده، مرتب‌سازی و جست‌وجوی فایل‌ها |
| **آپلود با کشیدن و رها کردن** | افزودن فایل از طریق رابط کاربری |
| **آپلود پوشه** | حفظ ساختار پوشه‌ها هنگام آپلود |
| **انتقال سریع** | پشتیبانی از انتقال موازی همراه با نمایش وضعیت و سرعت |
| **رمزنگاری اختیاری فایل** | رمزنگاری جداگانه‌ی هر فایل پیش از آپلود |
| **پشتیبانی از پروکسی** | MTProxy، SOCKS4، SOCKS5 و HTTP |
| **رابط دوزبانه** | فارسی با چینش راست‌به‌چپ و انگلیسی |
| **رابط وب محلی** | اجرای رابط کاربری روی کامپیوتر خودتان |

### دانلود

**آخرین نسخه منتشرشده v2.2.0 است.** در حال حاضر فایل‌های اجرایی ویندوز x64 و لینوکس x64 برای این نسخه منتشر شده‌اند.

| سیستم‌عامل | فایل |
| --- | --- |
| ویندوز x64 | `zzodrive-windows-x64.zip` |
| لینوکس x64 | `zzodrive-linux-x64.zip` |
| macOS | اجرای برنامه از سورس طبق راهنمای پایین |

برای دریافت فایل‌ها به [صفحه آخرین انتشارها](https://github.com/pwoyam/zzodrive/releases/latest) بروید.

### اجرا از روی سورس

**پیش‌نیاز:** Python 3 و Git

**مک / لینوکس**

```bash
git clone https://github.com/pwoyam/zzodrive.git
cd zzodrive
bash install.sh
./start.sh
```

**ویندوز**

```bat
git clone https://github.com/pwoyam/zzodrive.git
cd zzodrive
install.bat
start.bat
```

پس از اجرا، رابط کاربری در آدرس زیر در دسترس خواهد بود:

```
http://127.0.0.1:8765
```

### راه‌اندازی اولیه

برای استفاده به یک ربات و یک کانال خصوصی تلگرام نیاز دارید.

۱. **ساخت ربات:** به [@BotFather](https://t.me/BotFather) پیام بدهید، دستور `/newbot` را ارسال کنید و توکن ربات را دریافت کنید.

۲. **ساخت کانال خصوصی:** یک کانال خصوصی بسازید و ربات را با دسترسی ارسال پیام به‌عنوان ادمین به آن اضافه کنید.

۳. **دریافت شناسه کانال:** شناسه عددی کانال را با یک روش معتبر به دست آورید.

۴. **اتصال در zzoDrive:** توکن ربات و شناسه کانال را در صفحه راه‌اندازی وارد کنید.

۵. **پروکسی (اختیاری):** در صورت نیاز، آدرس پروکسی MTProxy، SOCKS یا HTTP را وارد کنید.

۶. **رمزنگاری (اختیاری):** برای رمزنگاری فایل‌ها یک رمز قوی و منحصربه‌فرد انتخاب کنید.

پس از اتصال، می‌توانید آپلود و مدیریت فایل‌ها را شروع کنید.

> **نکته امنیتی:** توکن ربات را در اختیار دیگران قرار ندهید. اگر رمزنگاری را فعال می‌کنید، رمز عبور را در جای امن نگه دارید؛ فایل‌هایی که با رمز فراموش‌شده رمزنگاری شده‌اند ممکن است قابل بازیابی نباشند.

### جزئیات رمزنگاری

رمزنگاری برای هر فایل اختیاری است. قالب فعلی v2 از موارد زیر استفاده می‌کند:

- **AES-256-CTR** برای رمزنگاری فایل
- **HMAC-SHA256** برای احراز اصالت و تشخیص دست‌کاری فایل رمزنگاری‌شده
- **PBKDF2-HMAC-SHA256** با ۶۰۰٬۰۰۰ تکرار برای مشتق‌سازی کلید
- **HKDF-SHA256** برای تولید کلیدهای جداگانه رمزنگاری و احراز اصالت
- Salt و IV تصادفی و مستقل برای هر فایل

فایل‌های رمزنگاری‌شده با قالب قدیمی v1 نیز همچنان قابل خواندن هستند. این نسخه از PBKDF2 با ۲۰۰٬۰۰۰ تکرار استفاده می‌کند.

**توصیه امنیتی:** از رمز قوی استفاده کنید و از فایل‌های مهم نسخه پشتیبان مستقل داشته باشید. رمزنگاری، فایل‌ها را هنگام باز بودن روی کامپیوتر شما محافظت نمی‌کند؛ امنیت اکانت تلگرام و توکن ربات نیز اهمیت دارد.

### حریم خصوصی و معماری

- رابط وب توسط خود zzoDrive و به‌صورت محلی اجرا می‌شود.
- تلگرام لایه انتقال و ذخیره‌سازی فایل‌هاست.
- برای zzoDrive به حساب ابری یا اشتراک جداگانه نیاز ندارید.
- کد منبع پروژه در دسترس است؛ سطح دسترسی ربات و کانال تلگرام را با دقت تنظیم کنید.

### مجوز

این پروژه تحت [مجوز MIT](LICENSE) منتشر شده است.

---

<p align="center">
  Made with care by <a href="https://github.com/pwoyam">pwoyam</a>
  <br>
  If zzoDrive is useful to you, consider giving the project a ⭐.
</p>
