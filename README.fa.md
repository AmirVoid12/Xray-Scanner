<div align="center">

<img src="assets/banner.svg" alt="Xray-Scanner" width="720">

**دریافت ⟶ تست واقعی ⟶ جداسازی بر اساس کشور ⟶ سرویس جدا برای هر کشور**

![License](https://img.shields.io/badge/license-MIT-blue)
![Python](https://img.shields.io/badge/python-3.10%2B-3776AB)
![Platform](https://img.shields.io/badge/platform-linux-lightgrey)
![Core](https://img.shields.io/badge/core-Xray--core-fdeea0)
[![CI](https://github.com/AmirVoid12/Xray-Scanner/actions/workflows/ci.yml/badge.svg)](https://github.com/AmirVoid12/Xray-Scanner/actions/workflows/ci.yml)

[English](README.md) · فارسی

</div>

**XS** یه اسکنر خودکار برای [Xray-core](https://github.com/XTLS/Xray-core) هست: لینک‌های پروکسی رو از چند منبع می‌گیره،
هر کدوم رو از داخل یه Xray واقعی تست می‌کنه (تأخیر، سرعت، کشور خروجی)، با توجه به **پایداری** رتبه‌بندی‌شون می‌کنه و
هر کشور رو جدا نگه می‌داره. هر کشوری رو که بخوای می‌تونی با یه دستور فعال کنی تا **یه سرویس و یه پورت مخصوص خودش**
داشته باشه. 
## امکانات

- **جداسازی کشورها:** خروجی هر کشور (مثلاً 🇩🇪 آلمان) جدا گروه‌بندی می‌شه و فقط نودهای پایدار می‌مونن.
- **یه سرویس برای هر کشور:** هر کشور یه سرویس systemd و یه جفت پورت SOCKS/HTTP ثابت داره، با بالانسر داخلی روی بهترین نودها.
- **رتبه‌بندی بر اساس پایداری:** تاریخچه‌ی موفقیت هر نود نگه داشته می‌شه؛ اول پایدارترین، بعد کم‌تأخیرترین.
- **حالت خودکار:** یه سرویس پس‌زمینه که هر ۳۰ دقیقه منبع‌ها رو می‌گیره، اسکن می‌کنه و همه‌چیز رو آپدیت می‌کنه. کشور جدید رو هم می‌تونه خودش اضافه کنه.
- **چند منبع:** لیست منبع‌ها توی `config/sources.txt` (لینک ساده یا سابسکریپشن base64، با حذف تکراری).
- **همه‌چیز از یه دستور:** `scanner` هم منوی تعاملی داره هم دستورهای مستقیم. CPU، تردها و بقیه رو همون‌جا تنظیم می‌کنی.
- **امن به‌صورت پیش‌فرض:** پورت‌ها فقط روی `127.0.0.1` باز می‌شن؛ بدون یوزر/پسورد هیچ‌وقت عمومی نمی‌شن.
- **بدون نشتی:** اگه همه‌ی نودهای یه کشور بمیرن، ترافیک مستقیم بیرون نمی‌ره؛ بلاک می‌شه.
- **پروتکل‌ها:** VLESS (TCP · WS · gRPC · HTTP/2 · XHTTP · HTTPUpgrade · KCP با TLS یا REALITY)، VMess، Trojan، Shadowsocks، SOCKS، Hysteria2.

## نصب

**پیش‌نیاز:** لینوکس با systemd، دسترسی root و اینترنت. بقیه‌ی چیزها (پایتون، Xray-core، venv) خودکار نصب می‌شن.

```bash
git clone https://github.com/AmirVoid12/Xray-Scanner.git
cd Xray-Scanner
sudo ./install.sh
```

یا همون موقع کشورها و CPU رو هم تعیین کن:

```bash
sudo ./install.sh --countries DE,NL,US --cpu 4 --auto-countries
```

| گزینه | معنی |
| --- | --- |
| `--countries DE,NL` | این کشورها از همون اول سرو بشن |
| `--auto-countries` | هر کشور جدیدی که توی اسکن پیدا شد خودکار اضافه بشه |
| `--source URL` | یه منبع اضافه به `config/sources.txt` |
| `--cpu N` / `--thread N` | تعداد پروسس اسکن / تردِ هر پروسس |
| `--dir PATH` | مسیر نصب (پیش‌فرض `/opt/xray-scanner`) |
| `--skip-xray` | Xray-core نصب نشه |
| `--no-service` | سرویس systemd نصب نشه |
| `--uninstall` | حذف کامل (Xray-core دست‌نخورده می‌مونه) |
| `-y` | بدون پرسیدن تأیید |

نصاب این کارها رو می‌کنه: نصب پکیج‌ها ← نصب **آخرین نسخه‌ی Xray-core** با اسکریپت رسمی (با هر بار اجرا آپدیت هم می‌شه) ← ساخت venv ← ساخت دستور `scanner` ←
نصب سرویس‌ها. برای آپدیت: `git pull && sudo ./install.sh` (تنظیمات و داده‌هات حفظ می‌شن).

## شروع سریع

```bash
scanner update          # 1) منبع‌ها رو بگیر و همه‌چیز رو اسکن کن
scanner countries       # 2) ببین کدوم کشورها نود سالم دارن
scanner add DE NL       # 3) این کشورها سرو بشن (هر کدوم یه سرویس)
scanner status          # 4) پورت‌ها و وضعیت سرویس‌ها
```

خروجی `scanner countries` یه چیزی شبیه این‌ه:

```
      COUNTRY  NODES  STABILITY         BEST     SERVED
  🇩🇪  DE       14     ████████░░  82%    38ms   ✔
  🇳🇱  NL       11     ███████░░░  74%    41ms   ✔
  🇺🇸  US        9     ██████░░░░  63%    96ms
```

بعد پروکسی کشور رو این‌طوری استفاده کن:

```bash
curl -x socks5h://127.0.0.1:11000 https://ifconfig.me     # اولین کشور (SOCKS)
curl -x http://127.0.0.1:11003    https://ifconfig.me     # دومین کشور (HTTP)
```

> هر کشور یه جفت پورت می‌گیره (SOCKS و بعدش HTTP) که از `11000` شروع می‌شه و برای همیشه ثابت می‌مونه. پورت دقیق رو `scanner status` نشون می‌ده.

## دستورها

اگه `scanner` رو بدون آرگومان بزنی، منوی تعاملی باز می‌شه.

| دستور | کارش |
| --- | --- |
| `scanner status` | وضعیت سرویس‌ها، پورت هر کشور و تنظیمات اصلی |
| `scanner update` | همین حالا منبع‌ها رو بگیر، اسکن کن و کشورها رو آپدیت کن |
| `scanner countries` | کشورهای پیدا‌شده با تعداد نود، پایداری و بهترین تأخیر |
| `scanner add DE NL` | سرو کردن کشور (سرویس + پورت ثابت) |
| `scanner rm DE` | متوقف و حذف کشور |
| `scanner show DE` | نودهای یه کشور و محل فایل‌هاش |
| `scanner sources` | لیست منبع‌ها؛ `scanner sources add URL` و `scanner sources rm URL` |
| `scanner set` | نمایش تنظیمات؛ `scanner set cpu 4` برای تغییر |
| `scanner auto on` / `off` | روشن/خاموش کردن سرویس آپدیت خودکار |
| `scanner auto countries on` | هر کشور جدیدی که نود کافی داشت خودکار اضافه بشه |
| `scanner core` | آپدیت Xray-core به آخرین نسخه و ریستارت سرویس کشورها |
| `scanner logs [DE]` | لاگ زنده‌ی سرویس اصلی یا یه کشور |

### تنظیماتی که با `scanner set NAME VALUE` عوض می‌شن

| نام | پیش‌فرض | معنی |
| --- | --- | --- |
| `cpu` | نصف هسته‌ها | تعداد پروسس اسکن |
| `threads` | `4` | تعداد ترد هر پروسس |
| `interval` | `1800` | فاصله‌ی چرخه‌های خودکار (ثانیه، حداقل ۶۰) |
| `max-scan` | `1500` | حداکثر تعداد لینکی که هر چرخه تست می‌شه |
| `per-country` | `10` | حداکثر نود پشت بالانسر هر کشور |
| `min-stability` | `0.5` | حداقل پایداری (۰ تا ۱) برای ورود به یه کشور |
| `min-auto-nodes` | `3` | حداقل نود برای اضافه‌شدنِ خودکار یه کشور |
| `listen` | `127.0.0.1` | آدرس گوش‌دادن پورت‌های کشورها |
| `user` / `pass` | خالی | یوزر و پسورد SOCKS/HTTP (برای listen غیرمحلی الزامیه) |
| `main` | `on` | کانفیگ اصلی Xray هم مدیریت بشه |

> `cpu` و `threads` از چرخه‌ی بعدی اعمال می‌شن. تغییر `listen`، `user`، `pass` و `per-country` روی کشورها با `scanner update` یا `scanner add` اعمال می‌شه.

## طرز کار

```
  sources.txt ──► لینک‌ها (ادغام + حذف تکراری)
                          │
                          ▼
                 اسکن واقعی با Xray
          تأخیر · سرعت دانلود · کشور خروجی
                          │
                          ▼
              تاریخچه‌ی پایداری هر نود
                          │
          ┌───────────────┼───────────────┐
          ▼               ▼               ▼
         DE              NL              US      ... هر کشور جدا
   ┌──────────────┐ ┌──────────────┐
   │ xray-country │ │ xray-country │   یه سرویس + بالانسر leastPing
   │  @DE.service │ │  @NL.service │   socks :11000   http :11001
   └──────────────┘ └──────────────┘
```

1. **دریافت:** همه‌ی URLهای `config/sources.txt` موازی گرفته می‌شن.
2. **تست:** نصف ظرفیت اسکن به نودهای قبلاً شناخته‌شده می‌رسه و نصف دیگه به نودهای تازه.
3. **گروه‌بندی:** نودهای سالم بر اساس کشور خروجی دسته‌بندی می‌شن و پایدارترین‌ها بالا می‌رن.
4. **ساخت:** برای هر کشور فعال، کانفیگ Xray ساخته و با `xray run -test` اعتبارسنجی می‌شه؛ اگه مشکل داشت، کانفیگ قبلی می‌مونه.
5. **اعمال:** سرویس کشور فقط وقتی ریستارت می‌شه که کانفیگش واقعاً عوض شده باشه.

## فایل‌های هر کشور

```
/opt/xray-scanner/data/countries/DE/
├── config.json        کانفیگ Xray همین کشور
├── links.txt          لینک نودها (یکی در هر خط)
└── sub_base64.txt     همون لینک‌ها به‌صورت سابسکریپشن base64
```

## امنیت

- پیش‌فرض پورت‌ها `127.0.0.1` هستن. برای دسترسی از بیرون اول `scanner set user` و `scanner set pass` رو تنظیم کن، بعد `scanner set listen 0.0.0.0`.
- اگه listen عمومی باشه ولی یوزر/پسورد نداشته باشی، XS خودش روی `127.0.0.1` برمی‌گرده و هشدار می‌ده.
- سرویس هر کشور با `DynamicUser` و `NoNewPrivileges` اجرا می‌شه.
- تنظیمات و داده‌ها (`config/settings.json` و `data/`) توی git نادیده گرفته می‌شن.

## حالت دستی (پیشرفته)

`main.py` همون ابزارهای مرحله‌ای رو نگه داشته (اسکن یه فایل، افزودن به کانفیگ اصلی Xray، حذف خروجی‌های مرده، قفل روی یه کشور):

```bash
python3 main.py -scan configs.txt -output result.json --cpu 4 --thread 4
sudo python3 main.py -append /usr/local/etc/xray/config.json -result result.json
sudo python3 main.py -auto
python3 main.py -h
```

## رفع اشکال

| مشکل | راه‌حل |
| --- | --- |
| `scanner countries` می‌گه نتیجه‌ای نیست | یه بار `scanner update` بزن (اولین اسکن چند دقیقه طول می‌کشه) |
| کشوری اضافه کردم ولی سرویسش بالا نیومد | تا اسکن بعدی نود سالم نداره؛ `scanner logs DE` رو ببین |
| همه‌ی نودها خراب می‌شن | آدرس‌های تست (`latencyUrl`/`downloadUrl`) شاید از شبکه‌ات بلاک باشن، یا Xray-core قدیمیه |
| کشور نامشخص (`-`) | سرویس `geoUrl` محدودیت درخواست داره؛ آدرس دیگه‌ای بذار |
| `systemctl failed` | با `sudo ./install.sh` نصب کن؛ بدون systemd با `scanner daemon` دستی اجرا کن |

## ساختار پروژه

```
Xray-Scanner/
├── scanner                 دستور اصلی (منو + CLI)
├── install.sh              نصاب تک‌دستوری
├── main.py                 ابزارهای دستی
├── assets/                 لوگو (XS) و بنر
├── config/
│   ├── sources.txt         لیست منبع‌ها
│   └── xray_config.default.json
├── core/                   اسکن · کشورها · پایداری · daemon · cli
├── protocols/              لینک ← outbound Xray (vless, vmess, trojan, ss, socks, hysteria)
├── systemd/                xray-scanner.service و xray-country@.service
```

## توسعه

با هر push یه CI اجرا می‌شه (ShellCheck برای `install.sh`، کامپایل و تست دودی روی پایتون ۳.۱۰ تا ۳.۱۳). با push یه تگ `v*` ریلیز خودکار منتشر می‌شه.

## مجوز

[MIT](LICENSE)
