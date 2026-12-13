import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from . import logger
from .xray_client import XrayClient, load_json, dump_json, backup_file, make_workdir, wait_for_port, kill_proc
from .probes import probe_latency, probe_geo


def _test_one(client, work_dir, idx, tag, outbound, socks_port, needs_geo, opts):
    test_dir = os.path.join(work_dir, f"t{idx}")
    os.makedirs(test_dir, exist_ok=True)
    config_path = os.path.join(test_dir, "config.json")
    dump_json(config_path, client.build_probe_config(outbound, socks_port))

    ok, _ = client.validate(config_path)
    if not ok:
        return {"tag": tag, "status": "failed", "latency_ms": None, "country": None,
                "country_code": None, "error": "invalid_config", "attempts": 0}

    last_err = None
    for attempt in range(1, opts["max_attempts"] + 1):
        proc, log_file = client.spawn(config_path, os.path.join(test_dir, "client.log"))
        try:
            ready, err = wait_for_port("127.0.0.1", socks_port, opts["ready_timeout"], proc)
            if not ready:
                last_err = err
                continue

            try:
                lat = probe_latency(socks_port, opts["latency_url"], opts["request_timeout"])
            except Exception:
                last_err = "latency_probe_failed"
                continue
            if lat is None:
                last_err = "latency_probe_failed"
                continue

            country = country_code = None
            if needs_geo:
                try:
                    country, country_code, _ = probe_geo(socks_port, opts["geo_url"], opts["request_timeout"])
                except Exception:
                    pass

            return {"tag": tag, "status": "ok", "latency_ms": lat, "country": country,
                    "country_code": country_code, "error": None, "attempts": attempt}
        finally:
            kill_proc(proc)
            log_file.close()

    return {"tag": tag, "status": "failed", "latency_ms": None, "country": None,
            "country_code": None, "error": last_err, "attempts": opts["max_attempts"]}


def run(config_path, settings, cpu, threads, restart=True):
    logger.header("XRAY SCANNER — AUTO HEALTH CHECK")

    client = XrayClient(settings["xrayBinary"])
    service_name = settings["serviceName"]

    opts = {
        "ready_timeout": settings["readyTimeout"],
        "request_timeout": settings["requestTimeout"],
        "latency_url": settings["latencyUrl"],
        "geo_url": settings["geoUrl"],
        "max_attempts": settings["maxAttempts"],
    }

    config = load_json(config_path)
    outbounds = config.get("outbounds", [])

    jobs = []
    idx = 0
    for ob in outbounds:
        tag = ob.get("tag", "")
        if not tag.startswith("proxy-"):
            continue
        idx += 1
        socks_port = settings["socksBasePort"] + 1000 + idx
        needs_geo = not bool(ob.get("_country_code"))
        jobs.append((idx, tag, ob, socks_port, needs_geo))

    logger.kv("proxy outbounds found", len(jobs))
    if not jobs:
        logger.warn("nothing to test.")
        return

    workers = min(cpu * threads, len(jobs)) or 1
    logger.kv("concurrency", workers)

    work_dir = make_workdir("auto.")
    results = {}
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {
            executor.submit(_test_one, client, work_dir, idx, tag, ob, socks_port, needs_geo, opts): tag
            for (idx, tag, ob, socks_port, needs_geo) in jobs
        }
        for future in as_completed(futures):
            r = future.result()
            results[r["tag"]] = r

    if not any(r["status"] == "ok" for r in results.values()):
        logger.error("every proxy outbound failed its probe — refusing to wipe the config "
                     "(is the network down?). Nothing changed.")
        return

    alive_tags, dead_tags = [], []
    geo_changed = False
    new_outbounds = []
    for ob in outbounds:
        tag = ob.get("tag", "")
        if not tag.startswith("proxy-"):
            new_outbounds.append(ob)
            continue
        r = results.get(tag)
        if r is None:
            new_outbounds.append(ob)
            continue
        if r["status"] == "ok":
            alive_tags.append(tag)
            if r.get("country_code") and not ob.get("_country_code"):
                ob["_country_code"] = r["country_code"]
                ob["_country"] = r.get("country")
                geo_changed = True
            new_outbounds.append(ob)
            logger.ok(f"{tag}: {ob.get('_country_code') or '??'}  {r.get('latency_ms')}ms")
        else:
            dead_tags.append(tag)
            logger.error(f"{tag}: removed ({r.get('error')})")

    config["outbounds"] = new_outbounds

    routing = config.get("routing", {})
    emptied = []
    kept_balancers = []
    for bal in routing.get("balancers", []):
        bal["selector"] = [t for t in bal.get("selector", []) if t not in dead_tags]
        if not bal["selector"]:
            emptied.append(bal.get("tag"))
        else:
            kept_balancers.append(bal)
    routing["balancers"] = kept_balancers

    if emptied:
        for rule in routing.get("rules", []):
            if rule.get("balancerTag") in emptied:
                rule.pop("balancerTag", None)
                rule["outboundTag"] = "direct"

    if "observatory" in config and "subjectSelector" in config["observatory"]:
        config["observatory"]["subjectSelector"] = [
            t for t in config["observatory"]["subjectSelector"] if t not in dead_tags
        ]

    logger.header("AUTO RESULTS")
    logger.kv("alive", len(alive_tags), value_color="\033[32m")
    logger.kv("removed", len(dead_tags), value_color="\033[31m")

    if not dead_tags and not geo_changed:
        logger.ok("all outbounds healthy — nothing to change, xray not restarted.")
        return

    backup_path = backup_file(config_path)
    logger.info(f"backup created: {backup_path}")

    new_config_path = f"{work_dir}/config.new.json"
    dump_json(new_config_path, config)

    logger.step("validating new config with xray ...")
    ok, log = client.validate(new_config_path)
    if not ok:
        logger.error("new config failed validation — aborting:")
        print(log)
        raise SystemExit(1)
    logger.ok("validation passed.")

    dump_json(config_path, config)
    logger.ok(f"config written to {config_path} ({len(dead_tags)} dead outbound(s) removed)")

    if not restart:
        logger.info("restart skipped (restart=False) — run 'systemctl restart' manually.")
        return

    logger.step(f"restarting {service_name} ...")
    ok, log = client.restart_service(service_name)
    if not ok:
        logger.error("systemctl restart failed — rolling back")
        _rollback(client, backup_path, config_path, service_name)
        raise SystemExit(1)

    time.sleep(1)
    if not client.is_service_active(service_name):
        logger.error(f"{service_name} not active after restart — rolling back")
        _rollback(client, backup_path, config_path, service_name)
        raise SystemExit(1)

    logger.ok(f"{service_name} active. {len(dead_tags)} dead outbound(s) removed.")


def _rollback(client, backup_path, config_path, service_name):
    import shutil
    shutil.copy2(backup_path, config_path)
    ok, _ = client.restart_service(service_name)
    if not ok:
        logger.error("rollback restart also failed — manual intervention needed")
