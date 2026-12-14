"""One full update cycle, and the auto loop around it."""
import fcntl
import os
import time

from . import logger, sources, history, countries, scan as scan_mod
from . import append as append_mod, auto as auto_mod
from .settings import load, ensure_xray_config
from .xray_client import load_json, dump_json


def paths(settings):
    d = settings["scannerDir"]
    os.makedirs(d, exist_ok=True)
    return {n: os.path.join(d, f) for n, f in (
        ("links", "configs.txt"), ("result", "result.json"),
        ("history", "history.json"), ("lock", ".lock"))}


def latest_groups(settings):
    p = paths(settings)
    try:
        configs = load_json(p["result"])["configs"]
    except (OSError, ValueError, KeyError):
        return {}
    return countries.group(configs, history.load(p["history"]), settings["minStability"])


def _update_main(settings, p):
    cfg = ensure_xray_config(settings)
    top = load_json(p["result"])["configs"][:settings["mainMaxNodes"]]
    trimmed = p["result"] + ".main"
    dump_json(trimmed, {"configs": top})
    append_mod.run(trimmed, cfg, settings)
    auto_mod.run(cfg, settings, settings["cpu"], settings["threads"])


def cycle(settings):
    p = paths(settings)
    with open(p["lock"], "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            logger.warn("another update is already running.")
            return

        urls = sources.read_list(settings["sourcesFile"])
        logger.step(f"fetching {len(urls)} source(s) ...")
        hist = history.load(p["history"])
        links = history.select(sources.fetch_all(urls), hist, settings["maxNodesPerScan"])
        if not links:
            logger.error("nothing fetched, keeping the current configs.")
            return
        with open(p["links"], "w", encoding="utf-8") as fh:
            fh.write("\n".join(links) + "\n")

        scan_settings = {**settings, "uploadBytes": 0, "downloadUrl": settings["daemonDownloadUrl"]}
        scan_mod.run(p["links"], p["result"], scan_settings, settings["cpu"], settings["threads"])

        passed = {history.node_key(c["link"]) for c in load_json(p["result"])["configs"]}
        if not passed:
            logger.error("every node failed (network down?), history and configs unchanged.")
            return
        for link in links:
            key = history.node_key(link)
            history.record(hist, key, key in passed)
        history.save(p["history"], hist)

        # reload: countries may have been added while we were scanning
        settings = load()
        countries.apply(settings, latest_groups(settings))

        if settings["manageMainConfig"]:
            try:
                _update_main(settings, p)
            except SystemExit:
                logger.error("main config update failed.")


def run_forever():
    while True:
        try:
            cycle(load())
        except (Exception, SystemExit) as exc:
            logger.error(f"cycle failed: {exc!r}")
        wait = load()["cycleIntervalSeconds"]
        logger.step(f"next cycle in {wait}s")
        time.sleep(wait)
