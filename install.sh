#!/usr/bin/env bash
#
# Xray-Scanner installer
#
# Installs Xray-core (official XTLS/Xray-install script), the Python dependencies in a
# private virtualenv, bootstraps the Xray config, and sets up the systemd service.
#
#   sudo ./install.sh --source "https://example.com/configs.txt"
#   sudo ./install.sh --uninstall
#
set -Eeuo pipefail

INSTALL_DIR="/opt/xray-scanner"
SERVICE_NAME="xray-scanner"
XRAY_INSTALL_URL="https://github.com/XTLS/Xray-install/raw/main/install-release.sh"
SOURCE_URL=""
CPU=""
THREADS="4"
SKIP_XRAY=0
NO_SERVICE=0
UNINSTALL=0
ASSUME_YES=0

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ -t 1 ]]; then
  B=$'\033[1m'; G=$'\033[32m'; Y=$'\033[33m'; R=$'\033[31m'; C=$'\033[36m'; N=$'\033[0m'
else
  B=""; G=""; Y=""; R=""; C=""; N=""
fi
step() { echo "${C}${B}==>${N} ${B}$*${N}"; }
ok()   { echo "${G}${B} ok${N} $*"; }
warn() { echo "${Y}${B}warn${N} $*" >&2; }
die()  { echo "${R}${B}error${N} $*" >&2; exit 1; }

usage() {
  cat <<EOF
Usage: sudo ./install.sh [options]

  --source URL      proxy links source (http(s) URL or local file) written to settings.json
  --dir PATH        install directory            (default: ${INSTALL_DIR})
  --cpu N           worker processes for the service (default: half of the CPU cores)
  --thread N        threads per worker           (default: ${THREADS})
  --skip-xray       do not install Xray-core (use an existing installation)
  --no-service      do not install/enable the systemd service
  --uninstall       remove the service and the install directory (keeps Xray-core)
  -y, --yes         do not ask for confirmation
  -h, --help        show this help
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --source)     SOURCE_URL="${2:?--source needs a value}"; shift 2 ;;
    --dir)        INSTALL_DIR="${2:?--dir needs a value}"; shift 2 ;;
    --cpu)        CPU="${2:?--cpu needs a value}"; shift 2 ;;
    --thread)     THREADS="${2:?--thread needs a value}"; shift 2 ;;
    --skip-xray)  SKIP_XRAY=1; shift ;;
    --no-service) NO_SERVICE=1; shift ;;
    --uninstall)  UNINSTALL=1; shift ;;
    -y|--yes)     ASSUME_YES=1; shift ;;
    -h|--help)    usage; exit 0 ;;
    *)            usage; die "unknown option: $1" ;;
  esac
done

if [[ $EUID -ne 0 ]]; then
  command -v sudo >/dev/null 2>&1 || die "run this script as root (sudo not found)."
  exec sudo -E bash "$0" "$@"
fi

HAS_SYSTEMD=0
if command -v systemctl >/dev/null 2>&1 && [[ -d /run/systemd/system ]]; then
  HAS_SYSTEMD=1
fi

UNIT_PATH="/etc/systemd/system/${SERVICE_NAME}.service"

# --------------------------------------------------------------------------- uninstall
if [[ $UNINSTALL -eq 1 ]]; then
  if [[ $ASSUME_YES -ne 1 ]]; then
    read -r -p "Remove ${SERVICE_NAME} service and ${INSTALL_DIR}? [y/N] " reply
    [[ "$reply" =~ ^[Yy]$ ]] || die "aborted."
  fi
  if [[ $HAS_SYSTEMD -eq 1 ]]; then
    systemctl disable --now "${SERVICE_NAME}.service" >/dev/null 2>&1 || true
    rm -f "$UNIT_PATH"
    systemctl daemon-reload
  fi
  rm -rf "$INSTALL_DIR"
  ok "Xray-Scanner removed. Xray-core and /usr/local/etc/xray were left untouched."
  exit 0
fi

# --------------------------------------------------------------------------- packages
install_packages() {
  step "Installing system packages (python3, venv, curl)"
  if command -v apt-get >/dev/null 2>&1; then
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -qq
    apt-get install -y -qq python3 python3-venv python3-pip curl ca-certificates unzip
  elif command -v dnf >/dev/null 2>&1; then
    dnf install -y -q python3 python3-pip curl ca-certificates unzip
  elif command -v yum >/dev/null 2>&1; then
    yum install -y -q python3 python3-pip curl ca-certificates unzip
  elif command -v pacman >/dev/null 2>&1; then
    pacman -Sy --noconfirm --needed python python-pip curl ca-certificates unzip
  elif command -v zypper >/dev/null 2>&1; then
    zypper --non-interactive install python3 python3-pip curl ca-certificates unzip
  else
    warn "unknown package manager — make sure python3 (with venv), pip and curl are installed."
  fi
  command -v python3 >/dev/null 2>&1 || die "python3 is required."
  command -v curl    >/dev/null 2>&1 || die "curl is required."
}

# --------------------------------------------------------------------------- xray-core
install_xray() {
  if [[ $SKIP_XRAY -eq 1 ]]; then
    warn "skipping Xray-core installation (--skip-xray)."
    return
  fi
  if command -v xray >/dev/null 2>&1; then
    ok "Xray-core already installed: $(xray version 2>/dev/null | sed -n 1p)"
    return
  fi
  step "Installing Xray-core (official XTLS/Xray-install script)"
  bash -c "$(curl -fsSL "$XRAY_INSTALL_URL")" @ install
  command -v xray >/dev/null 2>&1 || die "Xray-core installation failed."
  ok "installed: $(xray version 2>/dev/null | sed -n 1p)"
}

# --------------------------------------------------------------------------- app files
deploy_files() {
  step "Deploying Xray-Scanner to ${INSTALL_DIR}"
  mkdir -p "$INSTALL_DIR"
  if [[ "$(cd "$INSTALL_DIR" && pwd)" != "$SCRIPT_DIR" ]]; then
    tar -C "$SCRIPT_DIR" \
      --exclude=.git --exclude=venv --exclude=.venv --exclude=data \
      --exclude=__pycache__ --exclude=config/settings.json \
      -cf - . | tar -C "$INSTALL_DIR" -xf -
  fi

  step "Creating virtualenv and installing Python dependencies"
  python3 -m venv "$INSTALL_DIR/venv" \
    || die "could not create a virtualenv (on Debian/Ubuntu install python3-venv)."
  "$INSTALL_DIR/venv/bin/pip" install --quiet --upgrade pip
  "$INSTALL_DIR/venv/bin/pip" install --quiet -r "$INSTALL_DIR/requirements.txt"
  ok "dependencies installed"
}

bootstrap_config() {
  step "Bootstrapping settings and Xray config"
  (
    cd "$INSTALL_DIR"
    SOURCE_URL="$SOURCE_URL" "$INSTALL_DIR/venv/bin/python" - <<'PY'
import os
from core import settings as st

s = st.load()
src = os.environ.get("SOURCE_URL", "")
if src:
    s["sourceUrl"] = src
    st.save(s)
st.ensure_xray_config(s)
PY
  )
}

source_is_set() {
  (cd "$INSTALL_DIR" && "$INSTALL_DIR/venv/bin/python" -c \
    'import sys; from core import settings as st; sys.exit(0 if st.load().get("sourceUrl") else 1)')
}

# --------------------------------------------------------------------------- systemd
install_service() {
  if [[ $NO_SERVICE -eq 1 ]]; then
    warn "skipping systemd service (--no-service)."
    return
  fi
  if [[ $HAS_SYSTEMD -ne 1 ]]; then
    warn "systemd not available — skipping service. Run manually: ${INSTALL_DIR}/venv/bin/python main.py -loop"
    return
  fi

  local cpu="$CPU"
  if [[ -z "$cpu" ]]; then
    cpu=$(( $(nproc 2>/dev/null || echo 2) / 2 ))
    (( cpu < 1 )) && cpu=1
  fi

  step "Installing systemd service (${SERVICE_NAME})"
  sed -e "s|@INSTALL_DIR@|${INSTALL_DIR}|g" \
      -e "s|@CPU@|${cpu}|g" \
      -e "s|@THREADS@|${THREADS}|g" \
      "$INSTALL_DIR/systemd/xray-scanner.service" > "$UNIT_PATH"
  systemctl daemon-reload

  if command -v xray >/dev/null 2>&1; then
    systemctl enable --now xray.service >/dev/null 2>&1 \
      || warn "could not start xray.service — check: journalctl -u xray -e"
  fi

  if source_is_set; then
    systemctl enable --now "${SERVICE_NAME}.service"
    ok "service enabled and started"
  else
    warn "no source configured yet — ${SERVICE_NAME} was installed but NOT started."
  fi
}

# --------------------------------------------------------------------------- run
install_packages
install_xray
deploy_files
bootstrap_config
install_service

echo
echo "${G}${B}Xray-Scanner is installed.${N}"
echo "  install dir : ${INSTALL_DIR}"
echo "  settings    : ${INSTALL_DIR}/config/settings.json"
if ! source_is_set; then
  echo
  echo "${B}Next step:${N} give it a source of proxy links."
  echo "  1. edit ${INSTALL_DIR}/config/settings.json and set \"sourceUrl\""
  [[ $HAS_SYSTEMD -eq 1 && $NO_SERVICE -eq 0 ]] && echo "  2. systemctl enable --now ${SERVICE_NAME}"
fi
if [[ $HAS_SYSTEMD -eq 1 && $NO_SERVICE -eq 0 ]]; then
  echo
  echo "  logs        : journalctl -u ${SERVICE_NAME} -f"
  echo "  status      : systemctl status ${SERVICE_NAME}"
fi
