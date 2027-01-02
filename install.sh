#!/bin/sh
# Install or update everything in this repo on a systemd-based Linux server:
# server-notify, the server-alert@ unit and journal-watch. Safe to re-run.
#   sudo ./install.sh [journal-watch rule set ...]     e.g. sudo ./install.sh base units
# Rule sets: base (default), units, zfs, caddy, ntfy; see journal-watch/README.md.
set -eu
cd "$(dirname "$0")"
[ "$(id -u)" = 0 ] || { echo "Run with sudo"; exit 1; }
notify/install.sh
journal-watch/install.sh "$@"
install -d -m 755 /usr/local/lib/server-tools
install -m 644 VERSION /usr/local/lib/server-tools/VERSION
echo "server-tools $(cat VERSION) installed."
