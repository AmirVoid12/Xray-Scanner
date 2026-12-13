import os
import queue
import shutil
from concurrent.futures import ThreadPoolExecutor, as_completed

from .xray_client import XrayClient, dump_json, wait_for_port, kill_proc, make_workdir
from .probes import probe_latency, probe_download, probe_upload, probe_geo
from protocols.registry import parse_link


def _result(link, proto, host, port, status, latency_ms=None, download_mbps=None,
            upload_mbps=None, country=None, country_code=None, exit_ip=None, error=None):
    return {
        "link": link,
        "protocol": proto,
        "host": host,
        "port": port,
        "status": status,
        "latency_ms": latency_ms,
        "download_mbps": download_mbps,
        "upload_mbps": upload_mbps,
        "country": country,
        "country_code": country_code,
        "exit_ip": exit_ip,
        "error": error,
    }


def _test_one(xray_bin, work_dir, idx, link, host, port, outbound, socks_port, opts):
    test_dir = os.path.join(work_dir, str(idx))
    os.makedirs(test_dir, exist_ok=True)
    config_path = os.path.join(test_dir, "config.json")

    client = XrayClient(xray_bin)
    dump_json(config_path, client.build_probe_config(outbound, socks_port))

    ok, _log = client.validate(config_path)
    if not ok:
        return _result(link, outbound.get("protocol"), host, port, "failed", error="invalid_config")

    def attempt():
        proc, log_file = client.spawn(config_path, os.path.join(test_dir, "client.log"))
        try:
            ready, err = wait_for_port("127.0.0.1", socks_port, opts["ready_timeout"], proc)
            if not ready:
                return _result(link, outbound.get("protocol"), host, port, "failed", error=err)

            try:
                lat = probe_latency(socks_port, opts["latency_url"], opts["request_timeout"])
            except Exception:
                return _result(link, outbound.get("protocol"), host, port, "failed", error="latency_probe_failed")
            if lat is None:
                return _result(link, outbound.get("protocol"), host, port, "failed", error="latency_probe_failed")

            dl = None
            try:
                dl = probe_download(socks_port, opts["download_url"], opts["request_timeout"])
            except Exception:
                pass

            ul = None
            if opts.get("upload_payload"):
                try:
                    ul = probe_upload(socks_port, opts["upload_url"], opts["upload_payload"], opts["request_timeout"])
                except Exception:
                    pass

            country = country_code = exit_ip = None
            try:
                country, country_code, exit_ip = probe_geo(socks_port, opts["geo_url"], opts["request_timeout"])
            except Exception:
                pass

            return _result(
                link, outbound.get("protocol"), host, port, "ok",
                latency_ms=lat, download_mbps=dl, upload_mbps=ul,
                country=country, country_code=country_code, exit_ip=exit_ip,
            )
        finally:
            kill_proc(proc)
            log_file.close()

    result = attempt()
    if result["status"] != "ok" and opts.get("retry_on_fail"):
        result = attempt()
    return result


def _run_job(port_pool, xray_bin, work_dir, idx, link, host, port, outbound, opts):
    # Each thread borrows a port from a small fixed pool, so the scanner never walks
    # up into the OS ephemeral port range no matter how long the input list is.
    socks_port = port_pool.get()
    try:
        return _test_one(xray_bin, work_dir, idx, link, host, port, outbound, socks_port, opts)
    finally:
        port_pool.put(socks_port)


def process_chunk(links, base_idx, port_start, xray_bin, opts):
    """
    Runs in its own OS process (via ProcessPoolExecutor). Internally uses a thread
    pool for concurrency; it owns the ports [port_start, port_start + threads).
    """
    threads = max(1, opts.get("threads", 4))
    port_pool = queue.Queue()
    for p in range(port_start, port_start + threads):
        port_pool.put(p)

    work_dir = make_workdir(f"proxytest_p{os.getpid()}.")
    jobs = []
    for offset, link in enumerate(links):
        parsed, _scheme = parse_link(link)
        if not parsed:
            continue
        jobs.append((base_idx + offset, link, parsed["host"], parsed["port"], parsed["outbound"]))

    results = []
    with ThreadPoolExecutor(max_workers=threads) as executor:
        futures = [
            executor.submit(_run_job, port_pool, xray_bin, work_dir, idx, link, host, port, outbound, opts)
            for (idx, link, host, port, outbound) in jobs
        ]
        for future in as_completed(futures):
            try:
                results.append(future.result())
            except Exception as exc:
                results.append(_result("", "", "", None, "failed", error=str(exc)))

    shutil.rmtree(work_dir, ignore_errors=True)
    return results
