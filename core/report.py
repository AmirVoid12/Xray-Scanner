import os
from concurrent.futures import ThreadPoolExecutor, as_completed

from . import logger
from .xray_client import XrayClient, load_json, dump_json, make_workdir, wait_for_port, kill_proc, utcnow_iso
from .probes import probe_geo_with_latency


def _test_one(client, work_dir, idx, tag, proto, ob, socks_port, opts):
    test_dir = os.path.join(work_dir, str(idx))
    os.makedirs(test_dir, exist_ok=True)
    config_path = os.path.join(test_dir, "config.json")
    dump_json(config_path, client.build_probe_config(ob, socks_port))

    base = {"tag": tag, "protocol": proto, "status": "failed", "latency_ms": None,
            "country": None, "country_code": None, "exit_ip": None, "error": None}

    ok, _ = client.validate(config_path)
    if not ok:
        base["error"] = "invalid_config"
        return base

    proc, log_file = client.spawn(config_path, os.path.join(test_dir, "client.log"))
    try:
        ready, err = wait_for_port("127.0.0.1", socks_port, opts["ready_timeout"], proc)
        if not ready:
            base["error"] = err
            return base

        try:
            country, cc, exit_ip, lat = probe_geo_with_latency(socks_port, opts["geo_url"], opts["request_timeout"])
        except Exception:
            base["error"] = "geo_probe_failed"
            return base

        base.update({"status": "ok", "latency_ms": lat, "country": country, "country_code": cc, "exit_ip": exit_ip})
        return base
    finally:
        kill_proc(proc)
        log_file.close()


def run(config_path, output_path, settings, cpu, threads):
    logger.header("XRAY SCANNER — REPORT")

    client = XrayClient(settings["xrayBinary"])
    config = load_json(config_path)
    outbounds = config.get("outbounds", [])

    jobs = []
    idx = 0
    for ob in outbounds:
        proto = ob.get("protocol", "")
        if proto in ("freedom", "blackhole", "dns"):
            continue
        idx += 1
        tag = ob.get("tag") or f"outbound-{idx}"
        socks_port = settings["socksBasePort"] + 2000 + idx
        jobs.append((idx, tag, proto, ob, socks_port))

    if not jobs:
        logger.error("no testable outbounds found.")
        raise SystemExit(1)

    opts = {"ready_timeout": settings["readyTimeout"], "request_timeout": settings["requestTimeout"],
            "geo_url": settings["geoUrl"]}

    workers = min(cpu * threads, len(jobs)) or 1
    logger.kv("outbounds to test", len(jobs))
    logger.kv("concurrency", workers)

    work_dir = make_workdir("report.")
    results = []
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = [
            executor.submit(_test_one, client, work_dir, idx, tag, proto, ob, socks_port, opts)
            for (idx, tag, proto, ob, socks_port) in jobs
        ]
        for future in as_completed(futures):
            results.append(future.result())

    ok_entries = [r for r in results if r["status"] == "ok"]
    failed_entries = [r for r in results if r["status"] != "ok"]
    ok_entries.sort(key=lambda e: e["latency_ms"] if e["latency_ms"] is not None else float("inf"))

    output = {
        "outbounds": ok_entries + failed_entries,
        "summary": {"total_tested": len(results), "ok": len(ok_entries), "failed": len(failed_entries),
                    "generated_at": utcnow_iso()},
    }
    dump_json(output_path, output)

    print()
    print(f"  {'TAG':<20}{'PROTOCOL':<10}{'COUNTRY':<20}{'LATENCY_MS':<12}{'STATUS':<8}")
    for r in output["outbounds"]:
        country = r.get("country") or "-"
        cc = r.get("country_code")
        if cc:
            country = f"{country} ({cc})"
        print(f"  {r['tag']:<20}{r['protocol']:<10}{country:<20}{str(r.get('latency_ms')):<12}{r['status']:<8}")

    logger.ok(f"ok={output['summary']['ok']} failed={output['summary']['failed']} total={output['summary']['total_tested']}")
    logger.ok(f"results saved to: {output_path}")
