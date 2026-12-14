#!/usr/bin/env bash
#
# Xray-Scanner installer
#
# Installs Xray-core (official XTLS/Xray-install script), the Python dependencies in a
# private virtualenv, the `scanner` command and the systemd services (auto update +
# one inbound per country).
#
#   sudo ./install.sh
#   sudo ./install.sh --countries DE,NL --cpu 4
#   sudo ./install.sh --uninstall
#
set -Eeuo pipefail

INSTALL_DIR="/opt/xray-scanner"
SERVICE_NAME="xray-scanner"
XRAY_INSTALL_URL="https://github.com/XTLS/Xray-install/raw/main/install-release.sh"
SOURCE_URL=""
CPU=""
THREADS=""
SKIP_XRAY=0
NO_SERVICE=0
COUNTRIES=""
AUTO_COUNTRIES=0
UNINSTALL=0
ASSUME_YES=0

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ -t 1 ]]; then
  B=$'\033[1m'; G=$'\033[32m'; Y=$'\033[33m'; R=$'\033[31m'; C=$'\033[38;5;229m'; N=$'\033[0m'
else
  B=""; G=""; Y=""; R=""; C=""; N=""
fi
if [[ -t 1 ]]; then D=$'\033[2m'; else D=""; fi
step() { echo "${C}${B} ▸${N} ${B}$*${N}"; }
ok()   { echo "${G}${B} ✔${N} $*"; }
warn() { echo "${Y}${B} !${N} $*" >&2; }
die()  { echo "${R}${B} x${N} $*" >&2; exit 1; }

banner() {
  echo
  local g=(230 229 229 223 187 180) art=(
    "██╗  ██╗███████╗" "╚██╗██╔╝██╔════╝" " ╚███╔╝ ███████╗   ${B}Xray-Scanner"
    " ██╔██╗ ╚════██║   ${N}${D}scan  ›  sort by country  ›  serve" "██╔╝ ██╗███████║" "╚═╝  ╚═╝╚══════╝")
  local i
  for i in 0 1 2 3 4 5; do
    if [[ -t 1 ]]; then echo "  "$'\033[38;5;'"${g[$i]}m${B}${art[$i]}${N}"; else echo "  ${art[$i]}"; fi
  done
  echo
}

usage() {
  cat <<EOF
Usage: sudo ./install.sh [options]

  --source URL      extra subscription URL added to config/sources.txt
  --countries CC,CC serve these countries right away, e.g. DE,NL,US
  --auto-countries  also serve every new country that shows up in a scan
  --dir PATH        install directory            (default: ${INSTALL_DIR})
  --cpu N           worker processes for the service (default: half of the CPU cores)
  --thread N        threads per worker           (default: 4)
  --skip-xray       do not install/update Xray-core (use an existing installation)
  --no-service      do not install/enable the systemd service
  --uninstall       remove the service and the install directory (keeps Xray-core)
  -y, --yes         do not ask for confirmation
  -h, --help        show this help
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --source)     SOURCE_URL="${2:?--source needs a value}"; shift 2 ;;
    --countries)  COUNTRIES="${2:?--countries needs a value}"; shift 2 ;;
    --auto-countries) AUTO_COUNTRIES=1; shift ;;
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

banner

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
    for unit in $(systemctl list-units --all --plain --no-legend 'xray-country@*' | awk '{print $1}'); do
      systemctl disable --now "$unit" >/dev/null 2>&1 || true
    done
    rm -f "$UNIT_PATH" /etc/systemd/system/xray-country@.service
    systemctl daemon-reload
  fi
  rm -rf "$INSTALL_DIR"
  rm -f /usr/local/bin/scanner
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
xray_version() {
  xray version 2>/dev/null | sed -n '1s/^Xray \([0-9][0-9.]*\).*/\1/p'
}

install_xray() {
  if [[ $SKIP_XRAY -eq 1 ]]; then
    command -v xray >/dev/null 2>&1 || warn "--skip-xray given but no xray binary was found."
    warn "skipping Xray-core installation (--skip-xray)."
    return
  fi
  local before after script
  before="$(command -v xray >/dev/null 2>&1 && xray_version || true)"
  step "Installing the latest Xray-core${before:+ (current: ${before})}"
  script="$(mktemp)"
  if curl -fsSL -o "$script" "$XRAY_INSTALL_URL" && bash "$script" install; then
    rm -f "$script"
  else
    rm -f "$script"
    command -v xray >/dev/null 2>&1 || die "Xray-core installation failed."
    warn "could not update Xray-core, keeping version ${before:-unknown}."
    return
  fi
  command -v xray >/dev/null 2>&1 || die "Xray-core installation failed."
  after="$(xray_version)"
  if [[ -n "$before" && "$before" == "$after" ]]; then
    ok "Xray-core ${after} is already the latest"
  else
    ok "Xray-core ${after} installed"
  fi
}

# --------------------------------------------------------------------------- app files
deploy_files() {
  step "Deploying Xray-Scanner to ${INSTALL_DIR}"
  mkdir -p "$INSTALL_DIR"
  if [[ "$(cd "$INSTALL_DIR" && pwd)" != "$SCRIPT_DIR" ]]; then
    local keep=()
    [[ -f "$INSTALL_DIR/config/sources.txt" ]] && keep=(--exclude=config/sources.txt)
    tar -C "$SCRIPT_DIR" "${keep[@]}" \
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
    SOURCE_URL="$SOURCE_URL" CPU="$CPU" THREADS="$THREADS" COUNTRIES="$COUNTRIES" \
    AUTO_COUNTRIES="$AUTO_COUNTRIES" "$INSTALL_DIR/venv/bin/python" - <<'PY'
import os
import shutil
from core import settings as st, sources, countries

s = st.load()
if os.environ["SOURCE_URL"]:
    sources.add(s["sourcesFile"], os.environ["SOURCE_URL"])
for env, key in (("CPU", "cpu"), ("THREADS", "threads")):
    if os.environ[env]:
        s[key] = max(1, int(os.environ[env]))
s["xrayBinary"] = shutil.which("xray") or s["xrayBinary"]
if os.environ["AUTO_COUNTRIES"] == "1":
    s["autoCountries"] = True
for cc in filter(None, (c.strip().upper() for c in os.environ["COUNTRIES"].split(","))):
    if not countries.valid_code(cc):
        raise SystemExit(f"bad country code: {cc} (use two letters such as DE)")
    countries.register(s, cc)
st.save(s)
st.ensure_xray_config(s)
PY
  )
}

install_command() {
  step "Installing the 'scanner' command"
  cat > /usr/local/bin/scanner <<EOF
#!/usr/bin/env bash
[[ \$EUID -eq 0 ]] || exec sudo "\$0" "\$@"
exec "${INSTALL_DIR}/venv/bin/python" "${INSTALL_DIR}/scanner" "\$@"
EOF
  chmod 755 /usr/local/bin/scanner
}

# --------------------------------------------------------------------------- systemd
install_service() {
  if [[ $NO_SERVICE -eq 1 || $HAS_SYSTEMD -ne 1 ]]; then
    warn "skipping systemd services. Run manually: scanner daemon"
    return
  fi
  step "Installing systemd services"
  local unit
  for unit in "${SERVICE_NAME}.service" "xray-country@.service"; do
    sed -e "s|@INSTALL_DIR@|${INSTALL_DIR}|g" -e "s|@XRAY@|$(command -v xray)|g" \
      "$INSTALL_DIR/systemd/$unit" > "/etc/systemd/system/$unit"
  done
  systemctl daemon-reload
  systemctl enable --now xray.service >/dev/null 2>&1 \
    || warn "could not start xray.service — check: journalctl -u xray -e"
  systemctl enable "${SERVICE_NAME}.service" >/dev/null 2>&1
  systemctl restart "${SERVICE_NAME}.service"
  systemctl try-restart 'xray-country@*.service' >/dev/null 2>&1 || true
  ok "auto service enabled and started"
}

# --------------------------------------------------------------------------- run
install_packages
install_xray
deploy_files
bootstrap_config
install_command
install_service

echo
echo "  ${G}${B}✔ Xray-Scanner is installed${N}   ${D}${INSTALL_DIR}${N}"
echo
echo "  ${C}${B}scanner${N}                    ${D}interactive menu${N}"
echo "  ${C}${B}scanner update${N}             ${D}fetch + scan everything now${N}"
echo "  ${C}${B}scanner countries${N}          ${D}countries found in the last scan${N}"
echo "  ${C}${B}scanner add DE NL${N}          ${D}one service per country (socks + http)${N}"
echo "  ${C}${B}scanner set cpu 4${N}          ${D}scan workers${N}"
echo "  ${C}${B}scanner auto countries on${N}  ${D}serve new countries automatically${N}"
echo "  ${C}${B}scanner core${N}               ${D}update Xray-core to the latest release${N}"
echo
