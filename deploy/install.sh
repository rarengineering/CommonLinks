#!/usr/bin/env bash
#
# Installs or updates CommonLinks on Ubuntu Server from an extracted release.
#
#   First installation:  sudo ./deploy/install.sh --server-name links.firma.intern
#   Update:              sudo ./deploy/install.sh
#
# Run it from the extracted release directory (commonlinks-<version>/).
# Needs no internet: all Python packages are included as wheels.
#
# What it does, in order:
#   1. checks prerequisites (root, python3 version, nginx, TLS files)
#   2. creates the system user and directories
#   3. copies the release to /opt/commonlinks/releases/<version> and builds its venv
#   4. creates /etc/commonlinks/commonlinks.env (first installation only)
#   5. installs systemd units, nginx config, commonlinks-cli, commonlinks-backup
#   6. switches /opt/commonlinks/current to the new release and restarts the service
#      -> if the health check fails, it switches back to the previous release
#   7. reloads nginx and removes old releases (keeps the last 3)
#
# Full documentation: docs/installation.md

set -euo pipefail

readonly APP_USER=commonlinks
readonly APP_DIR=/opt/commonlinks
readonly DATA_DIR=/srv/commonlinks
readonly CONFIG_DIR=/etc/commonlinks
readonly ENV_FILE=$CONFIG_DIR/commonlinks.env
readonly NGINX_SITE=/etc/nginx/sites-available/commonlinks.conf
readonly NGINX_SITE_LINK=/etc/nginx/sites-enabled/commonlinks.conf
readonly NGINX_SNIPPET=/etc/nginx/snippets/commonlinks-proxy.conf
readonly TLS_CERT=/etc/ssl/certs/commonlinks.crt
readonly TLS_KEY=/etc/ssl/private/commonlinks.key
readonly HEALTH_URL=http://127.0.0.1:8000/api/v1/health
readonly KEEP_RELEASES=3

SOURCE_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
readonly SOURCE_DIR
SERVER_NAME=""
TARGET=""
INSTALL_COMPLETE=false

log() { printf '\n==> %s\n' "$*"; }
warn() { printf 'WARNUNG: %s\n' "$*" >&2; }
fail() {
  printf '\nFEHLER: %s\n' "$*" >&2
  exit 1
}

usage() {
  cat <<EOF
Installiert oder aktualisiert CommonLinks.

Erstinstallation:  sudo $0 --server-name <hostname>
Update:            sudo $0

Optionen:
  --server-name NAME   Hostname, unter dem das Dashboard erreichbar ist
                       (nur bei der Erstinstallation nötig)
  -h, --help           Diese Hilfe

Dokumentation: docs/installation.md
EOF
}

parse_args() {
  while [[ $# -gt 0 ]]; do
    case $1 in
      --server-name)
        [[ $# -ge 2 ]] || fail "--server-name braucht einen Wert"
        SERVER_NAME=$2
        shift 2
        ;;
      -h | --help)
        usage
        exit 0
        ;;
      *)
        usage >&2
        fail "Unbekannte Option: $1"
        ;;
    esac
  done

  if [[ -n $SERVER_NAME && ! $SERVER_NAME =~ ^[A-Za-z0-9.-]+$ ]]; then
    fail "Ungültiger Hostname: $SERVER_NAME"
  fi
}

# Remove a half-installed release if anything fails before it was activated.
cleanup_on_error() {
  if [[ $INSTALL_COMPLETE == false && -n $TARGET && -d $TARGET ]]; then
    if [[ $(readlink -f "$APP_DIR/current" 2>/dev/null) != "$TARGET" ]]; then
      warn "Installation abgebrochen, entferne unvollständiges Release $TARGET"
      rm -rf "$TARGET"
    fi
  fi
}

check_prerequisites() {
  log "Prüfe Voraussetzungen"

  [[ $EUID -eq 0 ]] || fail "Bitte als root ausführen: sudo $0"
  [[ -f $SOURCE_DIR/RELEASE ]] ||
    fail "RELEASE-Datei fehlt. Skript aus dem entpackten Release-Verzeichnis starten."

  # Defines RELEASE_VERSION and PYTHON_VERSION (written by deploy/build_release.py).
  # shellcheck source=/dev/null
  source "$SOURCE_DIR/RELEASE"

  local command
  for command in python3 nginx systemctl runuser useradd; do
    command -v "$command" >/dev/null ||
      fail "'$command' nicht gefunden (siehe Voraussetzungen in docs/installation.md)"
  done

  [[ $(uname -m) == x86_64 ]] || fail "Das Release enthält nur Pakete für x86_64."

  local server_python
  server_python=$(python3 -c 'import sys; print(f"{sys.version_info[0]}.{sys.version_info[1]}")')
  [[ $server_python == "$PYTHON_VERSION" ]] ||
    fail "Release ist für Python $PYTHON_VERSION gebaut, der Server hat Python $server_python.
       Release neu bauen mit: uv run python deploy/build_release.py --python-version $server_python"

  if [[ ! -f $NGINX_SITE ]]; then
    [[ -n $SERVER_NAME ]] ||
      fail "Erstinstallation: Hostname angeben, z. B. sudo $0 --server-name links.firma.intern"
    [[ -f $TLS_CERT && -f $TLS_KEY ]] ||
      fail "TLS-Zertifikat fehlt. Erwartet: $TLS_CERT und $TLS_KEY (siehe docs/installation.md)"
  elif [[ -n $SERVER_NAME ]]; then
    warn "--server-name wird ignoriert: $NGINX_SITE existiert bereits und bleibt unverändert."
  fi

  echo "Release $RELEASE_VERSION, Python $server_python, $(nginx -v 2>&1)"
}

setup_user_and_directories() {
  log "Systembenutzer und Verzeichnisse"

  if id -u "$APP_USER" >/dev/null 2>&1; then
    echo "Benutzer $APP_USER existiert bereits"
  else
    useradd --system --user-group --home-dir "$DATA_DIR" --no-create-home \
      --shell /usr/sbin/nologin "$APP_USER"
    echo "Benutzer $APP_USER angelegt"
  fi

  install -d -m 0755 -o root -g root "$APP_DIR" "$APP_DIR/releases"
  install -d -m 0750 -o "$APP_USER" -g "$APP_USER" "$DATA_DIR"
  install -d -m 0750 -o root -g "$APP_USER" "$CONFIG_DIR"
}

install_release() {
  TARGET=$APP_DIR/releases/$RELEASE_VERSION
  log "Installiere Release nach $TARGET"

  [[ ! -e $TARGET ]] ||
    fail "Release $RELEASE_VERSION ist bereits installiert ($TARGET).
       Für eine Neuinstallation zuerst entfernen (nur wenn es nicht das aktive Release ist)."

  mkdir "$TARGET"
  cp -R "$SOURCE_DIR"/. "$TARGET"/
  chown -R root:root "$TARGET"
  chmod -R u=rwX,go=rX "$TARGET"

  echo "Erstelle Python-Umgebung (offline, aus mitgelieferten Wheels)"
  # --without-pip: works without the python3-venv package. pip is run directly
  # from its wheel file instead; it is not installed into the venv.
  python3 -m venv --without-pip "$TARGET/venv"

  local pip_wheel
  pip_wheel=$(find "$TARGET/wheels" -maxdepth 1 -name 'pip-*.whl' | head -n 1)
  [[ -n $pip_wheel ]] || fail "pip-Wheel fehlt im Release (wheels/pip-*.whl)"

  "$TARGET/venv/bin/python" "$pip_wheel/pip" install \
    --no-index --find-links "$TARGET/wheels" \
    --require-hashes --requirement "$TARGET/requirements.txt" \
    --no-cache-dir --disable-pip-version-check --quiet

  # The service runs with a read-only file system: precompile the app code.
  "$TARGET/venv/bin/python" -m compileall -q "$TARGET/backend" "$TARGET/models"
}

setup_config() {
  log "Konfiguration $ENV_FILE"

  if [[ -f $ENV_FILE ]]; then
    echo "Vorhanden, bleibt unverändert"
    # New releases may introduce settings: point them out.
    local key
    while IFS='=' read -r key _; do
      [[ -z $key || $key == \#* ]] && continue
      grep -q "^${key}=" "$ENV_FILE" ||
        warn "Neue Einstellung $key fehlt in $ENV_FILE (Standardwert wird verwendet, siehe deploy/commonlinks.env.example)"
    done <"$TARGET/deploy/commonlinks.env.example"
  else
    local secret
    secret=$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')
    sed "s|__GENERATED_ON_INSTALL__|$secret|" "$TARGET/deploy/commonlinks.env.example" \
      >"$ENV_FILE.tmp"
    chown "root:$APP_USER" "$ENV_FILE.tmp"
    chmod 0640 "$ENV_FILE.tmp"
    mv "$ENV_FILE.tmp" "$ENV_FILE"
    echo "Angelegt, mit zufälligem JWT_SECRET"
  fi
}

install_system_files() {
  log "Systemdateien (systemd, nginx, Werkzeuge)"

  install -m 0644 "$TARGET/deploy/systemd/commonlinks.service" /etc/systemd/system/
  install -m 0644 "$TARGET/deploy/systemd/commonlinks-backup.service" /etc/systemd/system/
  install -m 0644 "$TARGET/deploy/systemd/commonlinks-backup.timer" /etc/systemd/system/
  install -m 0755 "$TARGET/deploy/commonlinks-cli" /usr/local/bin/commonlinks-cli
  install -m 0755 "$TARGET/deploy/backup.sh" /usr/local/sbin/commonlinks-backup

  install -d -m 0755 "$(dirname "$NGINX_SNIPPET")"
  install -m 0644 "$TARGET/deploy/nginx/commonlinks-proxy.conf" "$NGINX_SNIPPET"
  if [[ ! -f $NGINX_SITE ]]; then
    sed "s/__SERVER_NAME__/$SERVER_NAME/g" "$TARGET/deploy/nginx/commonlinks.conf" >"$NGINX_SITE"
    chmod 0644 "$NGINX_SITE"
    echo "nginx-Site für $SERVER_NAME angelegt: $NGINX_SITE"
  fi
  ln -sfn "$NGINX_SITE" "$NGINX_SITE_LINK"

  systemctl daemon-reload
  systemctl enable --quiet commonlinks.service
  systemctl enable --quiet --now commonlinks-backup.timer
}

switch_current() {
  ln -sfn "$1" "$APP_DIR/current.new"
  mv -Tf "$APP_DIR/current.new" "$APP_DIR/current"
}

wait_for_health() {
  for _ in $(seq 1 30); do
    if python3 -c "import urllib.request; urllib.request.urlopen('$HEALTH_URL', timeout=2)" \
      2>/dev/null; then
      return 0
    fi
    sleep 1
  done
  return 1
}

activate_release() {
  log "Aktiviere Release $RELEASE_VERSION"

  local previous
  previous=$(readlink -f "$APP_DIR/current" 2>/dev/null || true)

  switch_current "$TARGET"
  systemctl restart commonlinks.service

  if wait_for_health; then
    INSTALL_COMPLETE=true
    echo "Backend läuft ($HEALTH_URL)"
    return
  fi

  journalctl -u commonlinks.service -n 30 --no-pager >&2 || true
  if [[ -n $previous && -d $previous && $previous != "$TARGET" ]]; then
    warn "Neues Release startet nicht, wechsle zurück auf $previous"
    switch_current "$previous"
    systemctl restart commonlinks.service
    INSTALL_COMPLETE=false
    if wait_for_health; then
      fail "Update fehlgeschlagen. Das vorherige Release ist wieder aktiv und läuft. Log siehe oben."
    fi
    fail "Update fehlgeschlagen, und auch das vorherige Release startet nicht!
       Sofort prüfen: journalctl -u commonlinks -n 100"
  fi
  INSTALL_COMPLETE=true # keep the files for diagnosis
  fail "Backend startet nicht. Log siehe oben, weitere Details: journalctl -u commonlinks"
}

reload_nginx() {
  log "nginx"

  nginx -t 2>&1 || fail "nginx-Konfiguration ist fehlerhaft (Backend läuft bereits). Details oben."
  systemctl reload-or-restart nginx
  echo "nginx neu geladen"
}

remove_old_releases() {
  local current release count=0
  current=$(readlink -f "$APP_DIR/current")

  # Newest first; always keep the active release.
  while IFS= read -r release; do
    count=$((count + 1))
    if ((count > KEEP_RELEASES)) && [[ $release != "$current" ]]; then
      rm -rf "$release"
      echo "Altes Release entfernt: $release"
    fi
  done < <(find "$APP_DIR/releases" -mindepth 1 -maxdepth 1 -type d -printf '%T@ %p\n' |
    sort -rn | cut -d' ' -f2-)
}

print_summary() {
  local server_name
  # [[:space:]] instead of \s: Ubuntu's default awk (mawk) does not know \s.
  server_name=$(awk '/^[[:space:]]*server_name/ { gsub(";", "", $2); print $2; exit }' "$NGINX_SITE")

  log "Fertig: CommonLinks $RELEASE_VERSION ist aktiv"
  echo "URL:            https://$server_name"
  echo "Status:         systemctl status commonlinks"
  echo "Log:            journalctl -u commonlinks -f"

  local admins
  admins=$(/usr/local/bin/commonlinks-cli list-admins)
  if [[ $admins == "Keine Admins"* ]]; then
    echo
    echo "Noch kein Admin vorhanden. Anlegen mit:"
    echo "  sudo commonlinks-cli create-admin --username <name>"
  fi
}

main() {
  parse_args "$@"
  trap cleanup_on_error EXIT

  check_prerequisites
  setup_user_and_directories
  install_release
  setup_config
  install_system_files
  activate_release
  reload_nginx
  remove_old_releases
  print_summary
}

main "$@"
