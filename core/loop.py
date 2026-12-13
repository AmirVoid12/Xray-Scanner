import hashlib
import os
import signal
import sys
import time

import requests

from . import logger
from . import scan as scan_mod
from . import append as append_mod
from . import auto as auto_mod
from .settings import ensure_xray_config


def _on_signal(signum, frame):
    logger.warn("termination signal received, exiting loop.")
    sys.exit(0)


def _is_url(source):
    return source.startswith(("http://", "https://"))


def _source_is_configured(source):
    return bool(source) and "YOUR_API_KEY" not in source


def _fetch_source(source, retries, delay, timeout):
    """Return the raw bytes of the source (http(s) URL or local file), or None."""
    if not _is_url(source):
        path = os.path.expanduser(source[len("file://"):] if source.startswith("file://") else source)
        try:
            with open(path, "rb") as fh:
                data = fh.read()
        except OSError as exc:
            logger.warn(f"cannot read source file {path}: {exc}")
            return None
        return data or None

    for attempt in range(1, retries + 1):
        try:
            r = requests.get(source, timeout=timeout)
            if r.status_code == 200 and r.content:
                return r.content
            logger.warn(f"download attempt {attempt}: bad status or empty body ({r.status_code})")
        except Exception as exc:
            logger.warn(f"download attempt {attempt}/{retries} failed: {exc}")
        if attempt < retries:
            time.sleep(delay)
    return None


def _read_hash(path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return fh.read().strip()
    except OSError:
        return ""


def _cycle(settings, cpu, threads, paths):
    configs_txt, last_hash_file, result_json, xray_config = paths

    data = _fetch_source(
        settings["sourceUrl"], settings["downloadRetries"],
        settings["downloadRetryDelay"], settings["downloadTimeout"],
    )

    if data is None:
        logger.error("could not fetch the source — skipping scan/append this cycle.")
    else:
        new_hash = hashlib.sha256(data).hexdigest()
        if new_hash == _read_hash(last_hash_file):
            logger.info(f"source unchanged (hash={new_hash[:12]}...) — skipping scan/append.")
        else:
            logger.info("source changed — running scan + append.")
            with open(configs_txt, "wb") as fh:
                fh.write(data)

            try:
                scan_mod.run(configs_txt, result_json, settings, cpu, threads)
                with open(last_hash_file, "w", encoding="utf-8") as fh:
                    fh.write(new_hash)

                logger.step(f"sleeping {settings['sleepAfterScan']}s before append ...")
                time.sleep(settings["sleepAfterScan"])

                try:
                    append_mod.run(result_json, xray_config, settings)
                except SystemExit:
                    logger.error("append failed — continuing to auto anyway.")
            except SystemExit:
                logger.error("scan failed — hash not saved, will retry next cycle.")

    logger.step(f"sleeping {settings['sleepBeforeAuto']}s before auto ...")
    time.sleep(settings["sleepBeforeAuto"])

    try:
        auto_mod.run(xray_config, settings, cpu, threads)
    except SystemExit:
        logger.error("auto failed.")


def run(settings, cpu, threads):
    signal.signal(signal.SIGINT, _on_signal)
    signal.signal(signal.SIGTERM, _on_signal)

    source = settings["sourceUrl"]
    if not _source_is_configured(source):
        logger.error("no source configured. Set \"sourceUrl\" in config/settings.json to an "
                     "http(s) URL or a local file with one proxy link per line.")
        raise SystemExit(1)

    scanner_dir = settings["scannerDir"]
    os.makedirs(scanner_dir, exist_ok=True)

    xray_config = ensure_xray_config(settings)
    paths = (
        os.path.join(scanner_dir, "configs.txt"),
        os.path.join(scanner_dir, ".last_source_hash"),
        os.path.join(scanner_dir, "result.json"),
        xray_config,
    )

    logger.header("XRAY SCANNER — LOOP MODE")
    logger.kv("source", source)
    logger.kv("xray config", xray_config)
    logger.kv("interval", f"{settings['cycleIntervalSeconds']}s")
    logger.kv("cpu / threads", f"{cpu} / {threads}")

    while True:
        logger.header("CYCLE START")
        try:
            _cycle(settings, cpu, threads, paths)
        except Exception as exc:  # keep the service alive across unexpected errors
            logger.error(f"cycle crashed: {exc!r}")

        logger.header("CYCLE END")
        logger.step(f"sleeping {settings['cycleIntervalSeconds']}s until next cycle ...")
        time.sleep(settings["cycleIntervalSeconds"])
