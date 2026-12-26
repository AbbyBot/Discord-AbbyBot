#!/usr/bin/env bash
# Installs or updates AbbyBot on a server with systemd. Run it as root:
#
#   sudo /var/www/abbybotproject.com/deploy/deploy.sh
#
# It downloads the latest version of the current branch, prepares it while the old one is still
# running, and then restarts everything. See docs/installation.md for the first installation.
set -euo pipefail

APP_DIR=/var/www/abbybotproject.com
ENV_FILE=/etc/abbybot/abbybot.env
SERVICES=(abbybot-bot abbybot-worker abbybot-api)

step() { printf '\n==> %s\n' "$*"; }
fail() { printf '\nError: %s\n' "$*" >&2; exit 1; }
as_abbybot() { sudo -H -u abbybot -- "$@"; }

# Everything is inside a function because git may replace this file while it runs.
main() {
    [[ $EUID -eq 0 ]] || fail "run this script with sudo"
    [[ -f $ENV_FILE ]] || fail "$ENV_FILE is missing: copy deploy/abbybot.env.example there"
    for tool in git uv npm; do
        as_abbybot which "$tool" >/dev/null || fail "$tool is not installed for every user"
    done
    cd "$APP_DIR"

    step "Downloading the latest version"
    as_abbybot git pull --ff-only

    step "Installing the Python packages"
    as_abbybot env UV_COMPILE_BYTECODE=1 uv sync --locked --no-dev --all-packages

    step "Building the website"
    as_abbybot npm --prefix web ci --no-audit --no-fund
    as_abbybot npm --prefix web run build

    step "Installing the systemd units"
    install -m 644 deploy/systemd/abbybot* /etc/systemd/system/
    systemctl daemon-reload
    systemctl enable abbybot.target

    step "Restarting"
    # Stopping only the target would not wait for the rest, and the migrations could be skipped.
    systemctl stop abbybot.target "${SERVICES[@]}" abbybot-migrate
    systemctl start abbybot-migrate.service ||
        fail "the migrations failed and AbbyBot is stopped: journalctl -u abbybot-migrate -n 50"
    systemctl start abbybot.target

    sleep 8 # a service that cannot start has stopped by now, and waits 10 s to try again
    local service broken=0
    for service in "${SERVICES[@]}"; do
        if systemctl is-active --quiet "$service"; then
            echo "$service: running"
        else
            echo "$service: NOT running, see: journalctl -u $service -n 50" >&2
            broken=1
        fi
    done
    exit "$broken"
}

main "$@"
