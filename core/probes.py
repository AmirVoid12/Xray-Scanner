import time

import requests

from .xray_client import socks_proxies


def probe_latency(socks_port, url, timeout):
    t0 = time.time()
    r = requests.get(url, proxies=socks_proxies(socks_port), timeout=timeout)
    elapsed = time.time() - t0
    if r.status_code >= 400:
        return None
    return round(elapsed * 1000, 2)


def probe_download(socks_port, url, timeout):
    t0 = time.time()
    r = requests.get(url, proxies=socks_proxies(socks_port), timeout=timeout)
    elapsed = time.time() - t0
    if r.status_code != 200 or elapsed <= 0:
        return None
    nbytes = len(r.content)
    return round((nbytes * 8 / 1_000_000) / elapsed, 2)


def probe_upload(socks_port, url, payload, timeout):
    t0 = time.time()
    r = requests.post(url, data=payload, proxies=socks_proxies(socks_port), timeout=timeout)
    elapsed = time.time() - t0
    if r.status_code not in (200, 201) or elapsed <= 0:
        return None
    return round((len(payload) * 8 / 1_000_000) / elapsed, 2)


def probe_geo(socks_port, url, timeout):
    r = requests.get(url, proxies=socks_proxies(socks_port), timeout=timeout)
    data = r.json()
    return data.get("country") or None, data.get("countryCode") or None, data.get("query") or None


def probe_geo_with_latency(socks_port, url, timeout):
    t0 = time.time()
    r = requests.get(url, proxies=socks_proxies(socks_port), timeout=timeout)
    elapsed = time.time() - t0
    data = r.json()
    lat = round(elapsed * 1000, 2)
    return data.get("country") or None, data.get("countryCode") or None, data.get("query") or None, lat
