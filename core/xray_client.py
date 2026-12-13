import contextlib
import json
import os
import shutil
import socket
import subprocess
import tempfile
import time
from datetime import datetime, timezone


def utcnow_iso():
    return datetime.now(timezone.utc).isoformat()


def utcnow_compact():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def make_workdir(prefix):
    return tempfile.mkdtemp(prefix=prefix, dir="/tmp")


def load_json(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def dump_json(path, data):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)


def backup_file(path):
    backup_path = f"{path}.bak.{utcnow_compact()}"
    shutil.copy2(path, backup_path)
    return backup_path


class XrayClient:
    def __init__(self, binary_path):
        self.binary_path = binary_path
        if not binary_path or not os.path.isfile(binary_path):
            found = shutil.which(binary_path or "xray")
            if found:
                self.binary_path = found
            else:
                raise SystemExit(
                    f"xray binary not found at '{binary_path}' and not on PATH.\n"
                    "Install Xray-core (sudo ./install.sh) or set \"xrayBinary\" in config/settings.json."
                )

    def validate(self, config_path):
        proc = subprocess.run(
            [self.binary_path, "run", "-test", "-c", config_path],
            capture_output=True,
            text=True,
        )
        return proc.returncode == 0, proc.stdout + proc.stderr

    def spawn(self, config_path, log_path):
        log_file = open(log_path, "w")
        proc = subprocess.Popen(
            [self.binary_path, "run", "-c", config_path],
            stdout=log_file,
            stderr=subprocess.STDOUT,
        )
        return proc, log_file

    def build_probe_config(self, outbound, socks_port):
        return {
            "log": {"loglevel": "warning"},
            "inbounds": [
                {
                    "listen": "127.0.0.1",
                    "port": socks_port,
                    "protocol": "socks",
                    "settings": {"udp": True, "auth": "noauth"},
                    "sniffing": {"enabled": False},
                }
            ],
            "outbounds": [dict(outbound, tag="proxy"), {"protocol": "freedom", "tag": "direct"}],
        }

    def restart_service(self, service_name):
        proc = subprocess.run(["systemctl", "restart", service_name], capture_output=True, text=True)
        return proc.returncode == 0, proc.stdout + proc.stderr

    def is_service_active(self, service_name):
        proc = subprocess.run(["systemctl", "is-active", "--quiet", service_name])
        return proc.returncode == 0


def port_is_open(host, port, timeout=0.2):
    with contextlib.suppress(Exception):
        with socket.create_connection((host, port), timeout=timeout):
            return True
    return False


def wait_for_port(host, port, timeout_s, proc):
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        if proc.poll() is not None:
            return False, "client_process_exited"
        if port_is_open(host, port):
            return True, None
        time.sleep(0.2)
    if proc.poll() is not None:
        return False, "client_process_exited"
    return False, "socks_port_not_ready"


def kill_proc(proc):
    if proc is None or proc.poll() is not None:
        return
    with contextlib.suppress(Exception):
        proc.terminate()
    time.sleep(0.2)
    if proc.poll() is None:
        with contextlib.suppress(Exception):
            proc.kill()
    with contextlib.suppress(Exception):
        proc.wait(timeout=3)


def socks_proxies(socks_port):
    url = f"socks5h://127.0.0.1:{socks_port}"
    return {"http": url, "https": url}
