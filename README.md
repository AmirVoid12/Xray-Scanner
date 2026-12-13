<div align="center">

# Xray-Scanner

**Fetch, test and rotate proxy configs for [Xray-core](https://github.com/XTLS/Xray-core) — automatically.**

![License](https://img.shields.io/badge/license-MIT-blue)
![Python](https://img.shields.io/badge/python-3.8%2B-3776AB)
![Platform](https://img.shields.io/badge/platform-linux-lightgrey)

English · [فارسی](README.fa.md)

</div>

Xray-Scanner takes a list of proxy links, runs every one of them through a real local Xray instance,
measures **latency, download/upload speed and exit country**, and keeps only the good ones in your Xray
config behind a load-balancer. Run it once, or leave it running as a service that refreshes the list and
removes dead proxies for you.

## Features

- **Protocols:** VLESS (TCP · WS · gRPC · HTTP/2 · XHTTP · HTTPUpgrade · KCP, with TLS or REALITY), VMess,
  Trojan, Shadowsocks, SOCKS and Hysteria2.
- **Real tests**, not just a TCP ping: every link gets its own Xray process and is probed end to end.
- **Fast:** worker processes × threads, fully configurable.
- **Safe changes:** every write is backed up, validated with `xray run -test`, and rolled back if the service
  doesn't come back up.
- **Self-cleaning:** `-auto` removes dead outbounds, but refuses to wipe your config if *everything* failed
  (e.g. your network is down).
- **Country pinning** and **reports** for the outbounds already in your config.
- **Continuous mode** (`-loop`) with a ready-made systemd service.
- Understands plain link lists and **base64 subscriptions**.

## How it works

```
  source (URL or file) ── one link per line, or a base64 subscription
          │
          ▼
     ┌─────────┐   each link → its own Xray instance → latency · download · upload · country
     │  scan   │ ─────────────────────────────────────────────────────────────┐
     └─────────┘                                                              ▼
                                                                         result.json
                                                                              │
   ┌──────────────────────────────────────────────────────────────────────────┘
   ▼
 ┌────────┐   backup → add proxy-1, proxy-2 … → balancer + observatory → validate → restart
 │ append │ ────────────────────────────────────────────────────────────────► xray config
 └────────┘                                                                       ▲
 ┌────────┐   probe every proxy-* → drop the dead ones → validate → restart       │
 │  auto  │ ──────────────────────────────────────────────────────────────────────┘
 └────────┘
```

## Install (Linux)

**Requirements:** a Linux machine, root access, Python 3.8+ and `curl`. systemd is used for the service but is optional.

### One command

```bash
git clone https://github.com/AmirVoid12/Xray-Scanner.git
cd Xray-Scanner
sudo ./install.sh --source "https://example.com/configs.txt"
```

The installer will:

1. install `python3`, `venv`, `pip`, `curl` with your package manager (apt, dnf, yum, pacman, zypper);
2. install **Xray-core** with the official [XTLS/Xray-install](https://github.com/XTLS/Xray-install) script;
3. copy the project to `/opt/xray-scanner` and create a private virtualenv with the Python dependencies;
4. create `config/settings.json`, and — only if you have no Xray config yet — a working starter config
   (SOCKS `127.0.0.1:10808`, HTTP `127.0.0.1:10809`); an existing config is never overwritten;
5. install the `xray-scanner` systemd service, and start it right away if a source was given.

| Option | Meaning |
| --- | --- |
| `--source URL` | where to fetch proxy links from — a URL or a local file |
| `--dir PATH` | install directory (default `/opt/xray-scanner`) |
| `--cpu N` / `--thread N` | worker processes / threads per worker for the service |
| `--skip-xray` | don't install Xray-core, use the one you already have |
| `--no-service` | don't install the systemd service |
| `--uninstall` | remove the service and install directory (Xray-core is kept) |
| `-y`, `--yes` | don't ask for confirmation |

Update later with `git pull && sudo ./install.sh` — your settings and data are kept.

### Manual install

```bash
# 1. Xray-core (official installer; run it again any time to update)
bash -c "$(curl -L https://github.com/XTLS/Xray-install/raw/main/install-release.sh)" @ install

# 2. Python dependencies
git clone https://github.com/AmirVoid12/Xray-Scanner.git && cd Xray-Scanner
python3 -m venv venv
./venv/bin/pip install -r requirements.txt

# 3. Run
./venv/bin/python main.py -h
```

> Hysteria2 links need a recent Xray-core. If they all fail with `invalid_config`, update Xray-core.

## Giving it a source

The *source* is where the proxy links come from. It can be:

- an **`http(s)` URL** — a subscription link or any page that returns the list;
- a **local file path** (`/path/to/configs.txt` or `file:///path/to/configs.txt`).

The content is **one link per line** — blank lines and lines starting with `#` are ignored, duplicates are
dropped. A **base64-encoded subscription** works too.

```text
# configs.txt
vless://UUID@example.com:443?type=ws&security=tls&sni=example.com&path=%2Fws#my-vless
vmess://eyJ2IjoiMiIsInBzIjoi...
trojan://password@example.com:443?security=tls&sni=example.com#my-trojan
ss://YWVzLTI1Ni1nY206c2VjcmV0@1.2.3.4:8388#my-ss
hysteria2://secret@example.com:443?sni=example.com#my-hy2
```

Three ways to set it:

```bash
# a) at install time
sudo ./install.sh --source "https://example.com/configs.txt"

# b) in the settings file (used by -loop and the service)
sudo nano /opt/xray-scanner/config/settings.json        # set "sourceUrl"
sudo systemctl restart xray-scanner

# c) for a one-off scan, just pass the file
python3 main.py -scan configs.txt -output result.json
```

> Keep your private subscription URL / API key only in `config/settings.json` — it is git-ignored.

## Usage

```bash
python3 main.py [command] [options]
```

| Command | What it does |
| --- | --- |
| `-scan FILE` `-output result.json` | test every link in `FILE` and save the working ones, fastest first |
| `-append XRAY_CONFIG` `-result result.json` | add the best scanned links to an Xray config as `proxy-1`, `proxy-2`, … and wire up the balancer |
| `-auto` | health-check the `proxy-*` outbounds and remove the dead ones |
| `-report XRAY_CONFIG` `-output country_result.json` | probe every outbound in a config without changing it |
| `-filter-country CC` `-country-result country_result.json` | restrict the balancer to one country (e.g. `DE`) |
| `-loop` | run the whole pipeline forever: fetch source → scan → append → auto |

| Option | Meaning |
| --- | --- |
| `--cpu N` | worker processes (default: half of your cores) |
| `--thread N` | threads per worker (default: 4) |
| `-config PATH` | Xray config to use instead of the one in `settings.json` |
| `--no-restart` | change the config but don't restart the Xray service |
| `--version` | print the version |

### Typical workflows

```bash
# Scan a list, then put the best results into your Xray config
python3 main.py -scan configs.txt -output result.json --cpu 4 --thread 4
sudo python3 main.py -append /usr/local/etc/xray/config.json -result result.json

# Remove proxies that stopped working
sudo python3 main.py -auto --cpu 4 --thread 4

# See where your outbounds exit, then keep only German ones
python3 main.py -report /usr/local/etc/xray/config.json -output country_result.json
sudo python3 main.py -filter-country DE -country-result country_result.json \
                     -config /usr/local/etc/xray/config.json

# Do all of it continuously
sudo python3 main.py -loop --cpu 4 --thread 4
```

How `-append` ranks results: `download + 0.5 × upload − 5 × latency(s)`. Duplicates (same protocol, host and
port) are skipped. Set `minDownloadMbps` to drop slow ones.

> A country pin made with `-filter-country` is reset the next time `-append` adds new configs (in `-loop`
> mode: when the source changes). Run `-report` and `-filter-country` again afterwards.

Use the proxy once Xray is running:

```bash
curl -x socks5h://127.0.0.1:10808 https://ifconfig.me
```

## Running as a service

```bash
systemctl status xray-scanner          # state
journalctl -u xray-scanner -f          # live logs
sudo systemctl restart xray-scanner    # after editing settings.json
sudo systemctl disable --now xray-scanner
```

Every cycle: download the source → if it changed, scan and append → health-check with `-auto` → sleep
`cycleIntervalSeconds` (30 min by default). If the source is unchanged, scanning is skipped; if every proxy is
healthy, Xray is not restarted.

## Configuration

`config/settings.json` is created on first run with these defaults:

| Key | Default | Meaning |
| --- | --- | --- |
| `sourceUrl` | `""` | URL or file with the proxy links (required for `-loop`) |
| `xrayBinary` | `/usr/local/bin/xray` | path to Xray (falls back to `$PATH`) |
| `xrayConfigPath` | `/usr/local/etc/xray/config.json` | Xray config that gets modified |
| `serviceName` | `xray` | systemd service restarted after changes |
| `balancerTag` | `balancer-main` | balancer that `-append` creates / updates |
| `scannerDir` | `<project>/data` | where `-loop` keeps `configs.txt`, `result.json` and its state |
| `socksBasePort` | `30000` | first local port used by test instances |
| `readyTimeout` | `6` | seconds to wait for a test instance to start |
| `requestTimeout` | `15` | seconds per probe request |
| `latencyUrl` / `downloadUrl` / `uploadUrl` | Cloudflare speed test | endpoints used for probing (change `bytes=` in `downloadUrl` for a larger/smaller download) |
| `uploadBytes` | `5000000` | upload payload size (`0` disables the upload test) |
| `geoUrl` | `ip-api.com` | endpoint that returns the exit country |
| `retryOnFail` | `true` | retry a failed link once while scanning |
| `maxAttempts` | `3` | attempts per outbound in `-auto` before it is removed |
| `minDownloadMbps` | `0` | minimum download speed for `-append` |
| `cycleIntervalSeconds` | `1800` | pause between `-loop` cycles |
| `sleepAfterScan` / `sleepBeforeAuto` | `5` / `10` | short pauses inside a cycle |
| `downloadRetries` / `downloadRetryDelay` / `downloadTimeout` | `10` / `5` / `300` | source download behaviour |

## Safety

- Before every change the config is copied to `config.json.bak.<timestamp>`.
- The new config must pass `xray run -test` or nothing is written.
- If the service fails to restart or isn't active afterwards, the backup is restored automatically.
- `-auto` never wipes the config when every probe fails — that almost always means the network is down.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `xray binary not found` | install Xray-core (`sudo ./install.sh`) or set `xrayBinary` |
| `no source configured` | set `sourceUrl` in `config/settings.json` |
| everything fails with `latency_probe_failed` | the test URLs may be blocked from your network — change `latencyUrl` / `downloadUrl` |
| everything fails with `invalid_config` | your Xray-core is too old for those links — update it |
| countries show `-` | the `geoUrl` service is rate-limited or blocked — try another one |
| `socks_port_not_ready` often | raise `readyTimeout`, or lower `--cpu` / `--thread` |
| `Permission denied` on restart | run with `sudo`, or use `--no-restart` and restart Xray yourself |
| a port is already in use | change `socksBasePort` |

## Project layout

```
Xray-Scanner/
├── main.py                 CLI entry point
├── install.sh              one-command Linux installer
├── requirements.txt
├── config/
│   └── xray_config.default.json   starter Xray config (SOCKS + HTTP inbound, balancer)
├── core/                   scan · append · auto · report · country · loop · probes · settings
├── protocols/              link parsers → Xray outbounds (vless, vmess, trojan, ss, socks, hysteria)
├── systemd/xray-scanner.service
└── tests/
```

## Development

```bash
python3 -m unittest discover -s tests -v
```

## License

[MIT](LICENSE)
