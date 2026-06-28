# 🚀 BigBlueButton (BBB) HD Batch Video Renderer

🌐 [English Description](#-english) | 🌍 [توضیحات فارسی](#-فارسی)

---

## 🇺🇸 English

[![Python Version](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12-blue)](https://www.python.org)
[![FFmpeg](https://img.shields.io/badge/FFmpeg-Required-orange)](https://ffmpeg.org)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

An ultra-fast, high-quality batch processing automation tool to convert university **BigBlueButton (BBB)** playbacks into standalone HD MP4 videos. It fully reconstructs whiteboard drawings, persistent mouse tracking, multi-level pan/zooms seamlessly.

### ✨ Features
- **⚙️ Dynamic Configuration Engine:** Reads target files directly from `config.txt` without changing code layers.
- **⚡ Ultra-Fast C++ Core:** Powered by OpenCV and raw-byte streaming to FFmpeg pipelines for maximum rendering speeds.
- **🖼️ Smart Letterboxing:** Preserves original slide aspect ratios on a Full HD ($1920 \times 1080$) canvas with safe borders.
- **🎨 Live Whiteboard Vector Rendering:** Draws teacher's real-time drawings (`shapes.svg`) directly onto frames.
- **🖱️ Calibrated Persistent Pointer:** Tracks mouse coordinates even through screen pan and zoom matrix transformations.
- **🔄 Smart Skip System:** Automatically checks for existing renders to pause and resume queues anytime without data loss.

### ⚠️ Current Limitations
- **Presentation Mode Only:** Currently, the script only supports sessions where the lecturer uploads a static slide/file and teaches over it. Sessions with live webcam sharing or desktop screensharing are not yet supported.


### 🚀 How to Use
1. Create a `config.txt` file in the root directory and write the name of your links text file inside it (e.g., `Concrete TA.txt`).
2. Place your raw BBB links inside that specified text file.
3. Run the script: `python BBB_Batch.py`

---

## 🇮🇷 فارسی

ابزاری فوق‌العاده سریع و باکیفیت برای تبدیل خودکار لایوهای ضبط‌شده **بیگ‌بلوباتن (BBB)** دانشگاه به ویدیوهای مستقل MP4 با کیفیت HD. این برنامه تمام جزئیات کلاس شامل نقاشی‌های روی تخته، حرکت ماوس، زوم‌های استاد را به صورت کاملاً همگام‌سازی شده بازسازی می‌کند.

### ✨ قابلیت‌های کلیدی
- **⚙️ موتور پیکربندی داینامیک:** خواندن فایل هدف به صورت مستقیم از `config.txt` بدون نیاز به دستکاری کدهای پایتون.
- **⚡ هسته پردازش فوق سریع:** استفاده از کتابخانه OpenCV (نوشته شده با C++) و انتقال بایت‌های خام به FFmpeg جهت رسیدن به بالاترین سرعت رندر.
- **🖼️ کادربندی هوشمند (Letterboxing):** حفظ نسبت تصویر اسلایدهای اصلی و قرار دادن آن‌ها روی بوم Full HD بدون کشیدگی.
- **🎨 رندر زنده نقاشی‌های تخته:** استخراج و ترسیم خودکار وکتورها و خطوط کشیده شده توسط استاد (`shapes.svg`).
- **🖱️ پوینتر ماوس کالیبره شده:** تعقیب دقیق مختصات ماوس استاد حتی در زمان‌هایی که روی صفحه زوم یا جابجایی (Pan) اعمال شده است.
- **🔄 سیستم هوشمند Smart Skip:** بررسی ویدیوهای رندر شده از قبل، جهت جلوگیری از پردازش تکراری و امکان متوقف کردن و ادامه دادن صف رندر در هر زمان.

### ⚠️ محدودیت‌های فعلی پروژه
- **پشتیبانی از مود اسلاید:** در حال حاضر برنامه فقط از کلاس‌هایی پشتیبانی می‌کند که استاد فایل یا اسلاید آپلود کرده و از روی آن درس می‌دهد. کلاس‌هایی که در آن‌ها استاد وبکم خود یا دسکتاپ مانیتور را به اشتراک می‌گذارد (Screenshare)، فعلاً پشتیبانی نمی‌شوند.
- **نمایش متون چت:** فقط انگلیسی پشتیبانی میشود

### 🚀 نحوه استفاده
۱. یک فایل به نام `config.txt` در پوشه اصلی برنامه بسازید و نام فایل متنی حاوی لینک‌ها را داخل آن بنویسید (مثال: `Concrete TA.txt`).
۲. لینک‌های کلاس‌های بیگ‌بلوباتن را داخل همان فایل متنی مشخص شده قرار دهید.
۳. دستور روبرو را در ترمینال اجرا کنید: `python BBB_Batch.py`


---

## 📄 License
Distributed under the MIT License. See `LICENSE` for more information.