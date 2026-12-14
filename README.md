<div align="center">

<img src="assets/banner.svg" alt="Xray-Scanner" width="720">

**fetch ⟶ real tests ⟶ sort by country ⟶ one service per country**

![License](https://img.shields.io/badge/license-MIT-blue)
![Python](https://img.shields.io/badge/python-3.10%2B-3776AB)
![Platform](https://img.shields.io/badge/platform-linux-lightgrey)
![Core](https://img.shields.io/badge/core-Xray--core-fdeea0)
[![CI](https://github.com/AmirVoid12/Xray-Scanner/actions/workflows/ci.yml/badge.svg)](https://github.com/AmirVoid12/Xray-Scanner/actions/workflows/ci.yml)

English · [فارسی](README.fa.md)

</div>

**XS** is an auto scanner for [Xray-core](https://github.com/XTLS/Xray-core). It pulls proxy links from several sources,
tests each one through a real local Xray (latency, speed, exit country), ranks them by **stability**, and keeps every
country separate. Enable any country with one command and it gets **its own service and its own port**. 
## Features

- **Country separation:** nodes are grouped by their real exit country (🇩🇪 Germany, 🇳🇱 Netherlands, ...); only stable ones are kept.
- **One service per country:** each country runs as its own systemd unit with a fixed SOCKS/HTTP port pair and a balancer over its best nodes.
- **Stability ranking:** every node's pass/fail history is tracked; most stable first, then lowest latency.
- **Auto mode:** a background service refetches, rescans and refreshes everything every 30 minutes, and can add new countries by itself.
- **Multiple sources:** `config/sources.txt` (plain links or base64 subscriptions, deduplicated).
- **One command:** `scanner` has an interactive menu and direct commands. Tune CPU, threads and more from it.
- **Safe by default:** ports bind to `127.0.0.1`; without a username/password they never go public.
- **No leaks:** if every node of a country dies, traffic is blocked instead of leaving directly.
- **Protocols:** VLESS (TCP · WS · gRPC · HTTP/2 · XHTTP · HTTPUpgrade · KCP over TLS or REALITY), VMess, Trojan, Shadowsocks, SOCKS, Hysteria2.

## Install

**Requirements:** Linux with systemd, root access, internet. Everything else (Python, Xray-core, venv) is installed for you.

```bash
git clone https://github.com/AmirVoid12/Xray-Scanner.git
cd Xray-Scanner
sudo ./install.sh
```

Or pick countries and CPU right away:

```bash
sudo ./install.sh --countries DE,NL,US --cpu 4 --auto-countries
```

| Option | Meaning |
| --- | --- |
| `--countries DE,NL` | serve these countries from the start |
| `--auto-countries` | serve every new country found by a scan |
| `--source URL` | add one more source to `config/sources.txt` |
| `--cpu N` / `--thread N` | scan processes / threads per process |
| `--dir PATH` | install directory (default `/opt/xray-scanner`) |
| `--skip-xray` | do not install Xray-core |
| `--no-service` | do not install systemd services |
| `--uninstall` | remove everything (Xray-core is kept) |
| `-y` | no confirmation prompts |

The installer: installs packages → installs the **latest Xray-core** with the official script (and updates it on every run) → creates a venv → installs the `scanner`
command → installs the services. To update: `git pull && sudo ./install.sh` (settings and data are kept).

## Quick start

```bash
scanner update          # 1) fetch the sources and scan everything
scanner countries       # 2) see which countries have healthy nodes
scanner add DE NL       # 3) serve these countries (one service each)
scanner status          # 4) ports and service states
```

`scanner countries` looks like this:

```
      COUNTRY  NODES  STABILITY         BEST     SERVED
  🇩🇪  DE       14     ████████░░  82%    38ms   ✔
  🇳🇱  NL       11     ███████░░░  74%    41ms   ✔
  🇺🇸  US        9     ██████░░░░  63%    96ms
```

Then use a country's proxy:

```bash
curl -x socks5h://127.0.0.1:11000 https://ifconfig.me     # first country (SOCKS)
curl -x http://127.0.0.1:11003    https://ifconfig.me     # second country (HTTP)
```

> Each country gets a port pair (SOCKS, then HTTP) starting at `11000`, fixed forever. `scanner status` shows the exact ports.

## Commands

Run `scanner` with no arguments for the interactive menu.

| Command | What it does |
| --- | --- |
| `scanner status` | services, per-country ports and main settings |
| `scanner update` | fetch, scan and refresh countries right now |
| `scanner countries` | countries found, with node count, stability and best latency |
| `scanner add DE NL` | serve a country (service + fixed port) |
| `scanner rm DE` | stop and remove a country |
| `scanner show DE` | a country's nodes and where its files are |
| `scanner sources` | list sources; `scanner sources add URL` / `scanner sources rm URL` |
| `scanner set` | show settings; `scanner set cpu 4` to change one |
| `scanner auto on` / `off` | turn the auto-update service on or off |
| `scanner auto countries on` | automatically serve new countries with enough nodes |
| `scanner core` | update Xray-core to the latest release and restart the country services |
| `scanner logs [DE]` | follow the main service's log, or one country's |

### Settings (`scanner set NAME VALUE`)

| Name | Default | Meaning |
| --- | --- | --- |
| `cpu` | half the cores | scan processes |
| `threads` | `4` | threads per process |
| `interval` | `1800` | seconds between auto cycles (minimum 60) |
| `max-scan` | `1500` | links tested per cycle at most |
| `per-country` | `10` | nodes behind each country's balancer at most |
| `min-stability` | `0.5` | minimum stability (0-1) to enter a country |
| `min-auto-nodes` | `3` | nodes a country needs to be added automatically |
| `listen` | `127.0.0.1` | address the country ports listen on |
| `user` / `pass` | empty | SOCKS/HTTP credentials (required for non-local listen) |
| `main` | `on` | also manage the main Xray config |

> `cpu` and `threads` apply from the next cycle. Changes to `listen`, `user`, `pass` and `per-country` reach the countries on `scanner update` or `scanner add`.

## How it works

```
  sources.txt ──► links (merged + deduplicated)
                          │
                          ▼
                 real scan through Xray
          latency · download speed · exit country
                          │
                          ▼
             per-node stability history
                          │
          ┌───────────────┼───────────────┐
          ▼               ▼               ▼
         DE              NL              US      ... one group each
   ┌──────────────┐ ┌──────────────┐
   │ xray-country │ │ xray-country │   a service + leastPing balancer
   │  @DE.service │ │  @NL.service │   socks :11000   http :11001
   └──────────────┘ └──────────────┘
```

1. **Fetch:** every URL in `config/sources.txt` is downloaded in parallel.
2. **Test:** half of the scan capacity goes to known nodes, half to new ones.
3. **Group:** healthy nodes are grouped by exit country; the most stable rise to the top.
4. **Build:** each enabled country gets an Xray config validated with `xray run -test`; if it fails, the old one stays.
5. **Apply:** a country's service restarts only when its config really changed.

## Per-country files

```
/opt/xray-scanner/data/countries/DE/
├── config.json        this country's Xray config
├── links.txt          node links, one per line
└── sub_base64.txt     the same links as a base64 subscription
```

## Security

- Ports bind to `127.0.0.1` by default. To expose them, first `scanner set user` and `scanner set pass`, then `scanner set listen 0.0.0.0`.
- If listen is public but no username/password is set, XS falls back to `127.0.0.1` and warns.
- Each country service runs with `DynamicUser` and `NoNewPrivileges`.
- Settings and data (`config/settings.json`, `data/`) are git-ignored.

## Manual mode (advanced)

`main.py` keeps the step-by-step tools (scan a file, append to the main Xray config, drop dead outbounds, lock to one country):

```bash
python3 main.py -scan configs.txt -output result.json --cpu 4 --thread 4
sudo python3 main.py -append /usr/local/etc/xray/config.json -result result.json
sudo python3 main.py -auto
python3 main.py -h
```

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `scanner countries` shows no results | run `scanner update` once (the first scan takes a few minutes) |
| I added a country but its service is not up | it has no healthy node until the next scan; check `scanner logs DE` |
| every node fails | the probe URLs (`latencyUrl`/`downloadUrl`) may be blocked on your network, or Xray-core is too old |
| unknown country (`-`) | the `geoUrl` service is rate-limiting; set another one |
| `systemctl failed` | install with `sudo ./install.sh`; without systemd run `scanner daemon` by hand |

## Project layout

```
Xray-Scanner/
├── scanner                 main command (menu + CLI)
├── install.sh              one-command installer
├── main.py                 manual tools
├── assets/                 XS logo and banner
├── config/
│   ├── sources.txt         source list
│   └── xray_config.default.json
├── core/                   scan · countries · stability · daemon · cli
├── protocols/              link → Xray outbound (vless, vmess, trojan, ss, socks, hysteria)
├── .github/                CI and release workflows
├── systemd/                xray-scanner.service and xray-country@.service
```

## Development

Every push runs CI (ShellCheck for `install.sh`, compile and smoke checks on Python 3.10–3.13). Pushing a `v*` tag publishes a release.

## License

[MIT](LICENSE)
