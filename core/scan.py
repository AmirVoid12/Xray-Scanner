import os
from concurrent.futures import ProcessPoolExecutor, as_completed

from . import logger
from .links import load_links
from .xray_client import dump_json, utcnow_iso
from .worker import process_chunk


def _chunk(items, n):
    chunks = [[] for _ in range(n)]
    for i, item in enumerate(items):
        chunks[i % n].append(item)
    return [c for c in chunks if c]


def run(input_path, output_path, settings, cpu, threads):
    logger.header("XRAY SCANNER — SCAN")

    if not os.path.isfile(input_path):
        logger.error(f"input file not found: {input_path}")
        raise SystemExit(1)

    xray_bin = settings["xrayBinary"]
    lines = load_links(input_path)

    logger.info(f"loaded {len(lines)} unique link(s) from {input_path}")
    logger.kv("workers (cpu)", cpu)
    logger.kv("threads/worker", threads)
    logger.kv("total concurrency", cpu * threads)

    if not lines:
        logger.error("no lines to test.")
        raise SystemExit(1)

    upload_bytes = settings["uploadBytes"]
    opts = {
        "ready_timeout": settings["readyTimeout"],
        "request_timeout": settings["requestTimeout"],
        "latency_url": settings["latencyUrl"],
        "download_url": settings["downloadUrl"],
        "upload_url": settings["uploadUrl"],
        "geo_url": settings["geoUrl"],
        "retry_on_fail": settings["retryOnFail"],
        "upload_payload": os.urandom(upload_bytes) if upload_bytes > 0 else b"",
        "threads": threads,
    }

    chunks = _chunk(lines, cpu)
    base_port = settings["socksBasePort"]

    logger.step(f"dispatching {len(chunks)} process worker(s) ...")
    results = []
    running_idx = 0
    with ProcessPoolExecutor(max_workers=cpu) as executor:
        futures = {}
        for chunk_no, chunk in enumerate(chunks):
            port_start = base_port + chunk_no * threads
            future = executor.submit(process_chunk, chunk, running_idx, port_start, xray_bin, opts)
            futures[future] = len(chunk)
            running_idx += len(chunk)

        done = 0
        total_jobs = len(chunks)
        for future in as_completed(futures):
            results.extend(future.result())
            done += 1
            logger.info(f"worker {done}/{total_jobs} finished ({len(results)} results so far)")

    ok_entries = [r for r in results if r["status"] == "ok"]
    failed_entries = [r for r in results if r["status"] != "ok"]
    ok_entries.sort(key=lambda e: e["latency_ms"] if e["latency_ms"] is not None else float("inf"))

    output = {
        "configs": ok_entries,
        "summary": {
            "total_tested": len(results),
            "ok": len(ok_entries),
            "failed": len(failed_entries),
            "sorted_by": "latency_ms_ascending",
            "generated_at": utcnow_iso(),
        },
    }
    dump_json(output_path, output)

    logger.header("SCAN RESULTS")
    logger.kv("total tested", output["summary"]["total_tested"])
    logger.kv("ok", output["summary"]["ok"], value_color="\033[32m")
    logger.kv("failed", output["summary"]["failed"], value_color="\033[31m")

    rows = ok_entries[:15]
    if rows:
        print()
        print(f"  {'HOST':<30}{'PORT':<8}{'PROTOCOL':<10}{'COUNTRY':<10}{'LATENCY_MS':<12}{'DOWN_MBPS':<11}{'UP_MBPS':<10}")
        for r in rows:
            cc = r.get("country_code") or "-"
            print(f"  {r['host']:<30}{r['port']:<8}{r['protocol']:<10}{cc:<10}{str(r['latency_ms']):<12}{str(r['download_mbps']):<11}{str(r['upload_mbps']):<10}")

    logger.ok(f"results saved to: {output_path}")
