# ☁️ راهنمای همیشه‌روشن کردن ربات — باشگاه حکم بازان میانه

## ⚠️ اول یک نکته‌ی فنی مهم

**Cloudflare Worker نمی‌تواند ربات را میزبانی کند.** Worker یک تابع کوتاه‌عمر است
(چند ثانیه) و پروسه‌ی دائمی نگه نمی‌دارد؛ ربات تلگرام به یک برنامه‌ی همیشه‌درحال
با اتصال طولانی نیاز دارد.

**ولی** Cloudflare Worker می‌تواند مشکل **فیلترینگ** را برای همیشه حل کند:
یک پراکسی رایگان می‌سازد تا ربات از هر جایی بدون VPN به تلگرام وصل شود.
فایل آماده: **`cloudflare-worker.js`**

پس دو موضوع جدا هستند:

| موضوع | راه‌حل |
|---|---|
| 🚫 دسترسی به تلگرام (فیلترینگ) | Cloudflare Worker (رایگان) |
| ⏰ همیشه روشن بودن ربات | یکی از گزینه‌های زیر |

---

## 🥇 گزینه ۱ — گوشی یا لپ‌تاپ قدیمی + Cloudflare Worker (کاملاً رایگان)

بهترین گزینه اگر هزینه نمی‌خواهی بدهی:

1. پراکسی Cloudflare را بساز (پایین توضیح داده شده) و `API_BASE_URL` را در `.env` بگذار
2. روی گوشی اندروید **Termux** نصب کن (از FDroid):
   ```bash
   pkg update -y && pkg install -y python
   termux-wake-lock
   cd ~/storage/downloads/hokm_bot_package
   bash run_linux.sh
   ```
3. در تنظیمات اندروید → باتری → Termux → **Unrestricted**
4. گوشی را همیشه به شارژ و وای‌فای وصل نگه دار

**مزیت:** صفر هزینه. **عیب:** اگر برق/اینترنت برود، ربات قطع می‌شود.

---

## 🥈 گزینه ۲ — سرور ابری رایگان (Oracle Cloud Always Free)

Oracle یک ماشین مجازی **همیشه‌رایگان** می‌دهد (ARM، منابع کافی برای این ربات).

1. ثبت‌نام در [cloud.oracle.com](https://www.oracle.com/cloud/free/)
   > برای تأیید هویت معمولاً کارت اعتباری می‌خواهد (مبلغی کم نمی‌شود).
2. یک VM با Ubuntu بساز (Shape: `VM.Standard.A1.Flex`)
3. وصل شو و اجرا کن:
   ```bash
   sudo apt update && sudo apt install -y python3 python3-pip git
   mkdir -p ~/hokm && cd ~/hokm
   # فایل‌های پروژه را با scp یا git اینجا بگذار
   pip3 install -r requirements.txt
   sudo cp deploy/hokm-bot.service /etc/systemd/system/
   sudo systemctl enable --now hokm-bot
   ```
4. چون سرور خارج از ایران است، **VPN و Cloudflare Worker هم لازم نیست** ✅

---

## 🆓 گزینه ۲.۵ — GitHub Actions (رایگان، بدون کارت، بدون VPN) ⭐

اگر حساب GitHub داری، بهترین گزینه‌ی بدون هزینه است: ربات هر ۵ دقیقه برای
~۵ دقیقه روی سرور گیت‌هاب اجرا می‌شود و دیتابیس را خودکار در مخزن ذخیره می‌کند.
تأخیر پاسخ تا ~۵ دقیقه است.

```bash
python deploy_github.py
```

راهنمای کامل: **`deploy/GITHUB-ACTIONS.md`**

## 🥉 گزینه ۳ — سرویس‌های PaaS (Railway / Koyeb / Render)

مناسب وقتی کد روی GitHub باشد. فایل‌های لازم (`Procfile`، `railway.json`، `render.yaml`)
در پروژه آماده است.

- **Railway:** [railway.app](https://railway.app) → New Project → Deploy from GitHub
  (یا `railway up` با CLI). فایل `Procfile` می‌گوید چطور اجرا شود.
- **Koyeb / Fly.io:** نوع سرویس را **Worker** بگذار، نه Web.
- **Render:** نوع **Background Worker** (در پلن رایگان محدود است).

> ⚠️ **مهم‌ترین نکته در PaaS:** فایل‌سیستم موقتی است و با هر ری‌استارت
> دیتابیس پاک می‌شود! حتماً یک **Volume** بساز و در متغیر محیطی بگذار:
> ```
> DB_PATH=/data/hokm.db
> ```
> (Railway: از تب Variables و Volume. Render: Disk.)

---

## 🏅 گزینه ۴ — هاست ربات ایرانی (پرداخت ریالی، ساده‌ترین از نظر پرداخت)

چند سرویس ایرانی «هاست ربات تلگرام» می‌دهند با پرداخت ریالی و پشتیبانی فارسی:
پایتون نصب‌شده، آپلود پروژه با FTP/پنل، و معمولاً دسترسی بدون فیلتر.
اگر کارت ارزی نداری، این گزینه از همه راحت‌تر است.

> فقط قبل از خرید بپرس: «پایتون ۳.۱۱+ دارد؟ دسترسی به api.telegram.org باز است؟»

---

## 💳 گزینه ۵ — VPS ارزان (پایدارترین)

سرورهای ~۲ تا ۵ دلار در ماه (Hetzner، Contabo، Racknerd). نیاز به کارت ارزی
یا پرداخت رمزارز دارد. بعد از خرید:

```bash
sudo apt update && sudo apt install -y python3 python3-pip
sudo mkdir -p /opt/hokm_bot && sudo cp -r ./* /opt/hokm_bot/
cd /opt/hokm_bot && sudo pip3 install -r requirements.txt
sudo cp deploy/hokm-bot.service /etc/systemd/system/
sudo systemctl enable --now hokm-bot
sudo journalctl -u hokm-bot -f
```

یا با Docker (دیتابیس ماندگار می‌شود):

```bash
docker compose up -d
```

---

## 🌐 ساختن پراکسی Cloudflare Worker (۵ دقیقه، رایگان)

1. ثبت‌نام در [dash.cloudflare.com](https://dash.cloudflare.com) — **فقط ایمیل، بدون کارت**
2. منوی چپ → **Compute (Workers)** → **Create** → **Worker**
3. یک اسم بده، مثلاً `hokm-tg` → **Deploy**
4. **Edit code** → کل محتوای فایل `cloudflare-worker.js` را جای کد نمونه بچسبان → **Deploy**
5. آدرسی مثل این می‌گیری:
   ```
   https://hokm-tg.USERNAME.workers.dev
   ```
6. در فایل `.env` پروژه:
   ```env
   API_BASE_URL=https://hokm-tg.USERNAME.workers.dev
   ```
7. تست:
   ```
   python check_network.py
   ```
   باید `[OK] Connected to Telegram` بدهد — بدون VPN.

> 💡 در فایل worker، متغیر `ALLOWED_BOT_ID` را برابر `9220053150` بگذار تا فقط
> ربات خودت بتواند از پراکسی استفاده کند.

---

## 📊 مقایسه‌ی سریع

| گزینه | هزینه | سختی | پایداری | پرداخت از ایران |
|---|---|---|---|---|
| گوشی/لپ‌تاپ + Worker | رایگان | آسان | متوسط | — |
| Oracle Always Free | رایگان | متوسط | خوب | کارت (تأیید) |
| Railway / Koyeb | رایگان محدود / چند دلار | متوسط | خوب | کارت |
| هاست ربات ایرانی | کم | آسان | خوب | ریالی ✅ |
| VPS ارزان | ~۲–۵ دلار/ماه | متوسط | عالی | کارت/کریپتو |

---

## ✅ بعد از هر روش، این‌ها را چک کن

```bash
python doctor.py     # همه‌چیز سالم؟
```

بعد در تلگرام `/start` بزن. اگر جواب گرفتی، تمام است 🎉

> 🔐 یادت باشد فایل `.env` (توکن ربات) را عمومی نکن. در GitHub نگذارش.
