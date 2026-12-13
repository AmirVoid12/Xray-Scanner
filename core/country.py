import time

from . import logger
from .xray_client import XrayClient, load_json, dump_json, backup_file, make_workdir


def run(country_result_path, config_path, country_code, settings, restart=True):
    logger.header(f"XRAY SCANNER — FILTER COUNTRY [{country_code}]")

    client = XrayClient(settings["xrayBinary"])
    service_name = settings["serviceName"]

    result = load_json(country_result_path)
    config = load_json(config_path)

    wanted_tags = {
        e.get("tag")
        for e in result.get("outbounds", [])
        if e.get("status") == "ok" and (e.get("country_code") or "").upper() == country_code.upper()
    }

    if not wanted_tags:
        logger.error(f"no ok outbounds found for country_code={country_code}, aborting")
        raise SystemExit(1)

    # Balancer selectors are prefix matches (usually just "proxy-"), so filtering the
    # existing list would empty it. Pin the balancer to the exact tags instead.
    pinned = sorted(wanted_tags)
    routing = config.setdefault("routing", {})
    for bal in routing.setdefault("balancers", []):
        bal["selector"] = list(pinned)

    if "observatory" in config:
        config["observatory"]["subjectSelector"] = list(pinned)

    logger.ok(f"kept {len(wanted_tags)} tag(s) for {country_code}")

    backup_path = backup_file(config_path)
    logger.info(f"backup created: {backup_path}")

    work_dir = make_workdir("country.")
    new_config_path = f"{work_dir}/config.new.json"
    dump_json(new_config_path, config)

    logger.step("validating new config with xray ...")
    ok, log = client.validate(new_config_path)
    if not ok:
        logger.error("validation failed, aborting:")
        print(log)
        raise SystemExit(1)
    logger.ok("validation passed.")

    dump_json(config_path, config)
    logger.ok(f"config written to {config_path}")

    if not restart:
        return

    logger.step(f"restarting {service_name} ...")
    ok, log = client.restart_service(service_name)
    if not ok:
        logger.error("restart failed, rolling back")
        _rollback(client, backup_path, config_path, service_name)
        raise SystemExit(1)

    time.sleep(1)
    if not client.is_service_active(service_name):
        logger.error("not active after restart, rolling back")
        _rollback(client, backup_path, config_path, service_name)
        raise SystemExit(1)

    logger.ok(f"{service_name} active with only {country_code} proxies in balancer.")


def _rollback(client, backup_path, config_path, service_name):
    import shutil
    shutil.copy2(backup_path, config_path)
    ok, _ = client.restart_service(service_name)
    if not ok:
        logger.error("rollback restart also failed")
