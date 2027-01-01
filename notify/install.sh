#!/bin/sh
# Install or update server-notify and the server-alert@ unit. Safe to re-run: an
# existing /etc/server-notify.env (a file or a link) is never changed.
#   sudo ./install.sh
set -eu
cd "$(dirname "$0")"
[ "$(id -u)" = 0 ] || { echo "Run with sudo"; exit 1; }
for tool in curl systemctl; do
  command -v "$tool" >/dev/null || { echo "Missing: $tool"; exit 1; }
done
conf=/etc/server-notify.env
if [ -L "$conf" ] && [ ! -e "$conf" ]; then
  echo "$conf is a link to a missing file: $(readlink "$conf"). Nothing was changed."
  exit 1
fi

install -d -m 755 /usr/local/bin /etc/systemd/user
install -m 755 server-notify /usr/local/bin/server-notify
install -m 644 server-alert@.service /etc/systemd/system/
install -m 644 server-alert@.service /etc/systemd/user/
if [ ! -e "$conf" ]; then
  install -m 600 server-notify.env.example "$conf"
  echo "Fill in NTFY_URL and NTFY_TOKEN: sudo nano $conf"
fi
systemctl daemon-reload
echo "Installed server-notify. Check: sudo server-notify --test"
