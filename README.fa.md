<div align="center">

# Xray-Scanner

**دریافت، تست و چرخش خودکار کانفیگ‌های پروکسی برای [Xray-core](https://github.com/XTLS/Xray-core)**

![License](https://img.shields.io/badge/license-MIT-blue)
![Python](https://img.shields.io/badge/python-3.8%2B-3776AB)
![Platform](https://img.shields.io/badge/platform-linux-lightgrey)

[English](README.md) · فارسی

</div>

Xray-Scanner یه لیست لینک پروکسی می‌گیره، هر لینک رو از داخل یه Xray واقعی و محلی رد می‌کنه، **تأخیر، سرعت
دانلود/آپلود و کشور خروجی** رو اندازه می‌گیره و فقط موارد سالم رو پشت یه بالانسر توی کانفیگ Xray نگه می‌داره.
می‌تونی یه بار اجراش کنی یا به‌صورت سرویس بذاری که خودش لیست رو آپدیت کنه و پروکسی‌های مرده رو حذف کنه.

## امکانات

- **پروتکل‌ها:** VLESS (‏TCP ‏· WS ‏· gRPC ‏· HTTP/2 ‏· XHTTP ‏· HTTPUpgrade ‏· KCP با TLS یا REALITY)، VMess،
  Trojan، Shadowsocks، SOCKS و Hysteria2.
- **تست واقعی** (نه فقط پینگ TCP): هر لینک پروسس Xray مخصوص خودش رو داره و کامل تست می‌شه.
- **سریع:** چند پروسس × چند ترد، با تنظیم دلخواه.
- **تغییر امن:** قبل از هر تغییر بکاپ گرفته می‌شه، با `xray run -test` اعتبارسنجی می‌شه و اگه سرویس بالا نیومد
  خودکار برمی‌گرده.
- **خودتمیزکن:** `-auto` خروجی‌های مرده رو حذف می‌کنه، ولی اگه *همه* خراب بودن (مثلاً اینترنت قطعه) کانفیگ
  رو پاک نمی‌کنه.
- **قفل روی یه کشور** و **گزارش** از خروجی‌هایی که الان توی کانفیگ داری.
- **حالت دائمی** (`-loop`) با سرویس systemd آماده.
- هم لیست ساده‌ی لینک‌ها رو می‌فهمه هم **سابسکریپشن base64** رو.

## طرز کار

```
  سورس (URL یا فایل) ── هر خط یه لینک، یا سابسکریپشن base64
          │
          ▼
     ┌─────────┐   هر لینک ← یه Xray مجزا ← تأخیر · دانلود · آپلود · کشور
     │  scan   │ ─────────────────────────────────────────────────────────────┐
     └─────────┘                                                              ▼
                                                                         result.json
                                                                              │
   ┌──────────────────────────────────────────────────────────────────────────┘
   ▼
 ┌────────┐   بکاپ ← افزودن proxy-1, proxy-2 … ← بالانسر + observatory ← اعتبارسنجی ← ریستارت
 │ append │ ────────────────────────────────────────────────────────────────► کانفیگ xray
 └────────┘                                                                       ▲
 ┌────────┐   تست همه‌ی proxy-* ← حذف مرده‌ها ← اعتبارسنجی ← ریستارت               │
 │  auto  │ ──────────────────────────────────────────────────────────────────────┘
 └────────┘
```

## نصب روی لینوکس

**پیش‌نیازها:** لینوکس، دسترسی root، پایتون ۳.۸ به بالا و `curl`. systemd برای سرویس استفاده می‌شه ولی اجباری نیست.

### نصب با یه دستور

```bash
git clone https://github.com/AmirVoid12/Xray-Scanner.git
cd Xray-Scanner
sudo ./install.sh --source "https://example.com/configs.txt"
```

نصاب این کارها رو می‌کنه:

1. `python3`، `venv`، `pip` و `curl` رو با پکیج‌منیجر سیستم نصب می‌کنه (apt, dnf, yum, pacman, zypper)؛
2. **Xray-core** رو با اسکریپت رسمی [XTLS/Xray-install](https://github.com/XTLS/Xray-install) نصب می‌کنه؛
3. پروژه رو به `/opt/xray-scanner` کپی می‌کنه و یه virtualenv جدا با وابستگی‌های پایتون می‌سازه؛
4. `config/settings.json` رو می‌سازه و — فقط اگه هنوز کانفیگ Xray نداری — یه کانفیگ اولیه‌ی آماده می‌ذاره
   (SOCKS روی `127.0.0.1:10808` و HTTP روی `127.0.0.1:10809`)؛ کانفیگ موجود هیچ‌وقت بازنویسی نمی‌شه؛
5. سرویس systemd به اسم `xray-scanner` رو نصب می‌کنه و اگه سورس داده باشی همون لحظه استارتش می‌کنه.

| گزینه | معنی |
| --- | --- |
| `--source URL` | منبع لینک‌های پروکسی — یه URL یا فایل محلی |
| `--dir PATH` | مسیر نصب (پیش‌فرض `/opt/xray-scanner`) |
| `--cpu N` / `--thread N` | تعداد پروسس / تعداد ترد هر پروسس برای سرویس |
| `--skip-xray` | Xray-core نصب نشه و از همونی که داری استفاده بشه |
| `--no-service` | سرویس systemd نصب نشه |
| `--uninstall` | حذف سرویس و پوشه‌ی نصب (Xray-core دست‌نخورده می‌مونه) |
| `-y`, `--yes` | بدون پرسیدن تأیید |

برای آپدیت بعداً: `git pull && sudo ./install.sh` — تنظیمات و داده‌هات حفظ می‌شن.

### نصب دستی

```bash
# ۱. Xray-core (نصاب رسمی؛ هر وقت خواستی برای آپدیت دوباره اجراش کن)
bash -c "$(curl -L https://github.com/XTLS/Xray-install/raw/main/install-release.sh)" @ install

# ۲. وابستگی‌های پایتون
git clone https://github.com/AmirVoid12/Xray-Scanner.git && cd Xray-Scanner
python3 -m venv venv
./venv/bin/pip install -r requirements.txt

# ۳. اجرا
./venv/bin/python main.py -h
```

> لینک‌های Hysteria2 به Xray-core جدید نیاز دارن. اگه همه با `invalid_config` ردّ شدن، Xray-core رو آپدیت کن.

## دادن سورس

«سورس» همون جاییه که لینک‌های پروکسی ازش خونده می‌شن. می‌تونه این‌ها باشه:

- یه **URL با `http(s)`** — لینک سابسکریپشن یا هر صفحه‌ای که لیست رو برمی‌گردونه؛
- یه **مسیر فایل محلی** (‏`/path/to/configs.txt` یا `file:///path/to/configs.txt`).

محتوا باید **هر خط یه لینک** باشه — خط‌های خالی و خط‌هایی که با `#` شروع می‌شن نادیده گرفته می‌شن و
تکراری‌ها حذف می‌شن. **سابسکریپشن base64** هم کار می‌کنه.

```text
# configs.txt
vless://UUID@example.com:443?type=ws&security=tls&sni=example.com&path=%2Fws#my-vless
vmess://eyJ2IjoiMiIsInBzIjoi...
trojan://password@example.com:443?security=tls&sni=example.com#my-trojan
ss://YWVzLTI1Ni1nY206c2VjcmV0@1.2.3.4:8388#my-ss
hysteria2://secret@example.com:443?sni=example.com#my-hy2
```

سه راه برای تنظیمش:

```bash
# الف) موقع نصب
sudo ./install.sh --source "https://example.com/configs.txt"

# ب) توی فایل تنظیمات (برای -loop و سرویس)
sudo nano /opt/xray-scanner/config/settings.json        # مقدار "sourceUrl" رو بذار
sudo systemctl restart xray-scanner

# ج) برای یه اسکن یک‌باره، مستقیم فایل رو بده
python3 main.py -scan configs.txt -output result.json
```

> URL خصوصی سابسکریپشن یا API key رو فقط توی `config/settings.json` نگه دار — این فایل توی git نادیده گرفته می‌شه.

## طرز استفاده

```bash
python3 main.py [دستور] [گزینه‌ها]
```

| دستور | کارش |
| --- | --- |
| `-scan FILE` `-output result.json` | همه‌ی لینک‌های `FILE` رو تست می‌کنه و سالم‌ها رو از سریع به کند ذخیره می‌کنه |
| `-append XRAY_CONFIG` `-result result.json` | بهترین لینک‌های اسکن‌شده رو به‌صورت `proxy-1`, `proxy-2`, … به کانفیگ Xray اضافه می‌کنه و بالانسر رو تنظیم می‌کنه |
| `-auto` | سلامت خروجی‌های `proxy-*` رو چک می‌کنه و مرده‌ها رو حذف می‌کنه |
| `-report XRAY_CONFIG` `-output country_result.json` | همه‌ی خروجی‌های یه کانفیگ رو بدون تغییر دادنش تست می‌کنه |
| `-filter-country CC` `-country-result country_result.json` | بالانسر رو به یه کشور محدود می‌کنه (مثلاً `DE`) |
| `-loop` | کل خط لوله رو همیشگی اجرا می‌کنه: دریافت سورس ← اسکن ← append ← auto |

| گزینه | معنی |
| --- | --- |
| `--cpu N` | تعداد پروسس (پیش‌فرض: نصف هسته‌ها) |
| `--thread N` | تعداد ترد هر پروسس (پیش‌فرض: ۴) |
| `-config PATH` | کانفیگ Xray به‌جای مقدار داخل `settings.json` |
| `--no-restart` | کانفیگ عوض می‌شه ولی سرویس Xray ریستارت نمی‌شه |
| `--version` | نمایش نسخه |

### سناریوهای رایج

```bash
# یه لیست رو اسکن کن و بهترین‌ها رو توی کانفیگ Xray بذار
python3 main.py -scan configs.txt -output result.json --cpu 4 --thread 4
sudo python3 main.py -append /usr/local/etc/xray/config.json -result result.json

# پروکسی‌هایی که از کار افتادن رو حذف کن
sudo python3 main.py -auto --cpu 4 --thread 4

# ببین خروجی‌ها از کدوم کشورن، بعد فقط آلمانی‌ها رو نگه دار
python3 main.py -report /usr/local/etc/xray/config.json -output country_result.json
sudo python3 main.py -filter-country DE -country-result country_result.json \
                     -config /usr/local/etc/xray/config.json

# همه‌ی این‌ها رو دائمی و خودکار اجرا کن
sudo python3 main.py -loop --cpu 4 --thread 4
```

`-append` نتیجه‌ها رو با این فرمول رتبه‌بندی می‌کنه: `دانلود + ۰٫۵ × آپلود − ۵ × تأخیر(ثانیه)`. موارد تکراری
(هم‌پروتکل، هم‌هاست، هم‌پورت) رد می‌شن. برای حذف کندها `minDownloadMbps` رو تنظیم کن.

> قفل کشور که با `-filter-country` زدی، دفعه‌ی بعدی که `-append` کانفیگ جدید اضافه کنه (توی `-loop`: وقتی
> سورس عوض بشه) ریست می‌شه. بعدش دوباره `-report` و `-filter-country` رو بزن.

بعد از بالا اومدن Xray، پروکسی رو این‌طوری استفاده کن:

```bash
curl -x socks5h://127.0.0.1:10808 https://ifconfig.me
```

## اجرا به‌صورت سرویس

```bash
systemctl status xray-scanner          # وضعیت
journalctl -u xray-scanner -f          # لاگ زنده
sudo systemctl restart xray-scanner    # بعد از ویرایش settings.json
sudo systemctl disable --now xray-scanner
```

هر چرخه: دانلود سورس ← اگه عوض شده بود اسکن و append ← چک سلامت با `-auto` ← خواب به اندازه‌ی
`cycleIntervalSeconds` (پیش‌فرض ۳۰ دقیقه). اگه سورس عوض نشده باشه اسکن انجام نمی‌شه و اگه همه‌ی پروکسی‌ها
سالم باشن، Xray ریستارت نمی‌شه.

## تنظیمات

فایل `config/settings.json` بار اول با این مقادیر پیش‌فرض ساخته می‌شه:

| کلید | پیش‌فرض | معنی |
| --- | --- | --- |
| `sourceUrl` | `""` | URL یا فایل لینک‌های پروکسی (برای `-loop` الزامیه) |
| `xrayBinary` | `/usr/local/bin/xray` | مسیر Xray (اگه نبود از `$PATH` پیدا می‌شه) |
| `xrayConfigPath` | `/usr/local/etc/xray/config.json` | کانفیگ Xray که تغییر می‌کنه |
| `serviceName` | `xray` | سرویس systemd که بعد از تغییرات ریستارت می‌شه |
| `balancerTag` | `balancer-main` | بالانسری که `-append` می‌سازه / آپدیت می‌کنه |
| `scannerDir` | `<project>/data` | جایی که `-loop` فایل‌های `configs.txt`، `result.json` و وضعیتش رو نگه می‌داره |
| `socksBasePort` | `30000` | اولین پورت محلی برای نمونه‌های تست |
| `readyTimeout` | `6` | ثانیه‌ی انتظار برای بالا اومدن هر نمونه‌ی تست |
| `requestTimeout` | `15` | ثانیه‌ی انتظار برای هر درخواست تست |
| `latencyUrl` / `downloadUrl` / `uploadUrl` | تست سرعت Cloudflare | آدرس‌هایی که برای تست استفاده می‌شن (برای حجم دانلود، مقدار `bytes=` توی `downloadUrl` رو عوض کن) |
| `uploadBytes` | `5000000` | حجم آپلود تست (مقدار `0` تست آپلود رو خاموش می‌کنه) |
| `geoUrl` | `ip-api.com` | آدرسی که کشور خروجی رو برمی‌گردونه |
| `retryOnFail` | `true` | موقع اسکن، لینک ناموفق یه بار دیگه تست می‌شه |
| `maxAttempts` | `3` | تعداد تلاش برای هر خروجی توی `-auto` قبل از حذفش |
| `minDownloadMbps` | `0` | حداقل سرعت دانلود برای `-append` |
| `cycleIntervalSeconds` | `1800` | فاصله‌ی بین چرخه‌های `-loop` |
| `sleepAfterScan` / `sleepBeforeAuto` | `5` / `10` | مکث‌های کوتاه وسط هر چرخه |
| `downloadRetries` / `downloadRetryDelay` / `downloadTimeout` | `10` / `5` / `300` | رفتار دانلود سورس |

## امنیت تغییرات

- قبل از هر تغییر، کانفیگ توی `config.json.bak.<timestamp>` کپی می‌شه.
- کانفیگ جدید باید از `xray run -test` رد بشه، وگرنه چیزی نوشته نمی‌شه.
- اگه سرویس ریستارت نشه یا بعدش فعال نباشه، بکاپ خودکار برمی‌گرده.
- `-auto` وقتی همه‌ی تست‌ها خراب شن کانفیگ رو پاک نمی‌کنه — چون تقریباً همیشه یعنی اینترنت قطعه.

## رفع اشکال

| مشکل | راه‌حل |
| --- | --- |
| `xray binary not found` | Xray-core رو نصب کن (`sudo ./install.sh`) یا `xrayBinary` رو تنظیم کن |
| `no source configured` | مقدار `sourceUrl` رو توی `config/settings.json` بذار |
| همه با `latency_probe_failed` خراب می‌شن | شاید آدرس‌های تست از شبکه‌ی تو بلاک باشن — `latencyUrl` / `downloadUrl` رو عوض کن |
| همه با `invalid_config` خراب می‌شن | Xray-core برای اون لینک‌ها قدیمیه — آپدیتش کن |
| کشورها `-` نشون داده می‌شن | سرویس `geoUrl` محدودیت درخواست داره یا بلاکه — یه آدرس دیگه بذار |
| `socks_port_not_ready` زیاد می‌بینی | `readyTimeout` رو بیشتر کن یا `--cpu` / `--thread` رو کمتر |
| `Permission denied` موقع ریستارت | با `sudo` اجرا کن، یا `--no-restart` بزن و خودت Xray رو ریستارت کن |
| یه پورت درگیره | `socksBasePort` رو عوض کن |

## ساختار پروژه

```
Xray-Scanner/
├── main.py                 نقطه‌ی ورود CLI
├── install.sh              نصاب تک‌دستوری لینوکس
├── requirements.txt
├── config/
│   └── xray_config.default.json   کانفیگ اولیه‌ی Xray (ورودی SOCKS و HTTP، بالانسر)
├── core/                   scan · append · auto · report · country · loop · probes · settings
├── protocols/              تبدیل لینک به outbound ی Xray (vless, vmess, trojan, ss, socks, hysteria)
├── systemd/xray-scanner.service
└── tests/
```

## توسعه

```bash
python3 -m unittest discover -s tests -v
```

## مجوز

[MIT](LICENSE)
