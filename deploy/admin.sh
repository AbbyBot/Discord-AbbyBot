#!/usr/bin/env bash
# Who may enter the internal panel (/admin on the website). Run it as root:
#
#   sudo /var/www/abbybotproject.com/deploy/admin.sh add      # also to change a password
#   sudo /var/www/abbybotproject.com/deploy/admin.sh list
#   sudo /var/www/abbybotproject.com/deploy/admin.sh remove
set -euo pipefail

APP_DIR=/var/www/abbybotproject.com

[[ $EUID -eq 0 ]] || { echo "Error: run this script with sudo" >&2; exit 1; }

# Through systemd, to get the same user and settings as the services.
exec systemd-run --quiet --collect --pty --wait \
    --uid=abbybot --gid=abbybot --working-directory="$APP_DIR" \
    --property=EnvironmentFile=/etc/abbybot/abbybot.env \
    "$APP_DIR/.venv/bin/abbybot-admin" "$@"
