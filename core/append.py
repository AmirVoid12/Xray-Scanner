import re
import time

from . import logger
from .xray_client import XrayClient, load_json, dump_json, backup_file, make_workdir
from protocols.registry import parse_link, outbound_key


def _score(entry):
    lat = entry.get("latency_ms")
    dl = entry.get("download_mbps") or 0
    ul = entry.get("upload_mbps") or 0
    if lat is None:
        return float("-inf")
    return (dl * 1.0 + ul * 0.5) - (lat / 1000.0) * 5.0


def run(result_path, config_path, settings, restart=True):
    logger.header("XRAY SCANNER — APPEND")

    client = XrayClient(settings["xrayBinary"])
    service_name = settings["serviceName"]
    balancer_tag = settings["balancerTag"]
    min_dl = settings["minDownloadMbps"]

    result = load_json(result_path)
    config = load_json(config_path)

    candidates = [c for c in result.get("configs", []) if c.get("status") == "ok"]
    if min_dl > 0:
        candidates = [c for c in candidates if (c.get("download_mbps") or 0) >= min_dl]
    candidates.sort(key=_score, reverse=True)

    outbounds = config.setdefault("outbounds", [])
    existing_tags = {o.get("tag") for o in outbounds if o.get("tag")}

    max_idx = 0
    for tag in existing_tags:
        m = re.match(r"^proxy-(\d+)$", tag or "")
        if m:
            max_idx = max(max_idx, int(m.group(1)))

    existing_keys = {
        outbound_key(o) for o in outbounds
        if (o.get("tag") or "").startswith("proxy-")
    }

    added_meta, seen_new_keys = [], set()
    skipped_invalid = skipped_dupe = tried = 0

    for c in candidates:
        parsed, scheme = parse_link(c.get("link", ""))
        if not parsed:
            skipped_invalid += 1
            continue
        tried += 1
        ob = parsed["outbound"]

        key = outbound_key(ob)
        if key in existing_keys or key in seen_new_keys:
            skipped_dupe += 1
            continue
        seen_new_keys.add(key)

        max_idx += 1
        tag = f"proxy-{max_idx}"
        ob["tag"] = tag
        outbounds.append(ob)
        added_meta.append({"tag": tag, "host": c.get("host"), "protocol": c.get("protocol"),
                            "latency_ms": c.get("latency_ms")})

    routing = config.setdefault("routing", {})
    balancers = routing.setdefault("balancers", [])
    bal = next((b for b in balancers if b.get("tag") == balancer_tag), None)
    if bal is None:
        balancers.append({"tag": balancer_tag, "selector": ["proxy-"],
                           "strategy": {"type": "leastLoad"}, "fallbackTag": "direct"})
    else:
        bal["selector"] = ["proxy-"]

    if "observatory" in config:
        config["observatory"]["subjectSelector"] = ["proxy-"]
    elif "burstObservatory" not in config:
        # leastLoad / leastPing balancers need an observatory to pick outbounds.
        config["observatory"] = {
            "subjectSelector": ["proxy-"],
            "probeUrl": "https://www.gstatic.com/generate_204",
            "probeInterval": "10m",
        }

    logger.kv("candidates considered", tried)
    logger.kv("added", len(added_meta), value_color="\033[32m")
    logger.kv("skipped (duplicate)", skipped_dupe)
    logger.kv("skipped (invalid)", skipped_invalid)

    if not added_meta:
        logger.warn("no new configs were added — leaving xray config untouched.")
        return

    work_dir = make_workdir("append.")
    new_config_path = f"{work_dir}/config.new.json"
    dump_json(new_config_path, config)

    logger.step("validating new config with xray ...")
    ok, log = client.validate(new_config_path)
    if not ok:
        logger.error("new config failed xray validation — aborting:")
        print(log)
        raise SystemExit(1)
    logger.ok("validation passed.")

    backup_path = backup_file(config_path)
    logger.info(f"backup created: {backup_path}")

    dump_json(config_path, config)
    logger.ok(f"new config written to {config_path}")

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

    logger.ok(f"{service_name} active with {len(added_meta)} new outbound(s) in balancer '{balancer_tag}'.")
    logger.info(f"backup kept at: {backup_path}")


def _rollback(client, backup_path, config_path, service_name):
    import shutil
    shutil.copy2(backup_path, config_path)
    ok, _ = client.restart_service(service_name)
    if not ok:
        logger.error("rollback restart also failed — manual intervention needed")
