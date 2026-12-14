import json
import os
import shutil

from . import logger

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_DIR = os.path.join(PROJECT_ROOT, "config")
SETTINGS_PATH = os.path.join(CONFIG_DIR, "settings.json")

DEFAULT_SETTINGS = {
    "xrayBinary": "/usr/local/bin/xray",
    "xrayConfigPath": "/usr/local/etc/xray/config.json",
    "serviceName": "xray",
    # Where -loop fetches proxy links from: an http(s) URL or a local file path.
    # The content is one link per line (or a base64 subscription).
    "sourceUrl": "",
    # Multi-source list used by `scanner` (one URL per line).
    "sourcesFile": os.path.join(CONFIG_DIR, "sources.txt"),
    "cpu": max(1, (os.cpu_count() or 2) // 2),
    "threads": 4,
    "maxNodesPerScan": 1500,
    "daemonDownloadUrl": "https://speed.cloudflare.com/__down?bytes=1000000",
    "countries": {},
    "autoCountries": False,
    "autoCountryMinNodes": 3,
    "nodesPerCountry": 10,
    "minStability": 0.5,
    "countryBasePort": 11000,
    "countryListen": "127.0.0.1",
    "countryUser": "",
    "countryPass": "",
    "manageMainConfig": True,
    "mainMaxNodes": 20,
    "scannerDir": os.path.join(PROJECT_ROOT, "data"),
    "socksBasePort": 30000,
    "readyTimeout": 6,
    "requestTimeout": 15,
    "uploadBytes": 5000000,
    "latencyUrl": "https://speed.cloudflare.com/cdn-cgi/trace",
    "downloadUrl": "https://speed.cloudflare.com/__down?bytes=10000000",
    "uploadUrl": "https://speed.cloudflare.com/__up",
    "geoUrl": "http://ip-api.com/json/?fields=status,country,countryCode,query",
    "retryOnFail": True,
    "maxAttempts": 3,
    "minDownloadMbps": 0,
    "balancerTag": "balancer-main",
    "cycleIntervalSeconds": 1800,
    "sleepAfterScan": 5,
    "sleepBeforeAuto": 10,
    "downloadRetries": 10,
    "downloadRetryDelay": 5,
    "downloadTimeout": 300,
}


def _write(data):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    with open(SETTINGS_PATH, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
        fh.write("\n")


def save(settings):
    """Persist settings to config/settings.json."""
    _write(settings)


def load():
    if not os.path.isfile(SETTINGS_PATH):
        logger.warn(f"config/settings.json not found — creating default at {SETTINGS_PATH}")
        _write(DEFAULT_SETTINGS)
        return dict(DEFAULT_SETTINGS)

    with open(SETTINGS_PATH, "r", encoding="utf-8") as fh:
        try:
            user_settings = json.load(fh)
        except json.JSONDecodeError as exc:
            logger.error(f"config/settings.json is invalid JSON ({exc}) — restoring default")
            _write(DEFAULT_SETTINGS)
            return dict(DEFAULT_SETTINGS)

    merged = dict(DEFAULT_SETTINGS)
    merged.update(user_settings)

    if set(DEFAULT_SETTINGS) - set(user_settings):
        _write(merged)

    return merged


def _is_blank_config(path):
    """True for an empty file or a bare ``{}`` (what a fresh Xray install ships)."""
    try:
        if os.path.getsize(path) == 0:
            return True
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh) == {}
    except (OSError, ValueError):
        return False


def ensure_xray_config(settings):
    xray_path = settings["xrayConfigPath"]
    exists = os.path.isfile(xray_path)
    if exists and not _is_blank_config(xray_path):
        return xray_path

    bundled = os.path.join(CONFIG_DIR, "xray_config.default.json")
    if not os.path.isfile(bundled):
        logger.error(f"xray config not found at {xray_path} and no bundled default available.")
        raise SystemExit(1)

    if exists:
        logger.warn(f"xray config at {xray_path} is empty — installing bundled default config.")
    else:
        logger.warn(f"xray config not found at {xray_path} — installing bundled default config there.")
    os.makedirs(os.path.dirname(xray_path), exist_ok=True)
    shutil.copy(bundled, xray_path)
    logger.ok(f"default xray config written to {xray_path}")
    return xray_path
