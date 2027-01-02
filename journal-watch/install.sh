#!/bin/sh
# Install or update journal-watch on this server. Standalone: needs only this
# folder, systemd, awk and curl; works on any systemd-based Linux.
#   sudo ./install.sh [rule set ...]
# Rule sets are files in rules/ without .rules: base (default), units, zfs, caddy, ntfy.
#   e.g. sudo ./install.sh base units
# Re-running updates the program and the chosen rule files; the settings file and
# your own rule files (e.g. rules.d/local.rules) are left alone.
set -eu
cd "$(dirname "$0")"
[ "$(id -u)" = 0 ] || { echo "Run with sudo"; exit 1; }
for tool in journalctl awk curl systemctl; do
  command -v "$tool" >/dev/null || { echo "Missing: $tool"; exit 1; }
done
[ $# -gt 0 ] || set -- base
for set in "$@"; do
  [ -f "rules/$set.rules" ] || { echo "No rule set rules/$set.rules"; exit 1; }
done

install -d -m 755 /usr/local/lib/journal-watch /etc/journal-watch
install -d -m 755 /etc/journal-watch/rules.d
install -m 755 journal-watch /usr/local/bin/journal-watch
install -m 644 match.awk /usr/local/lib/journal-watch/match.awk
for set in "$@"; do
  install -m 644 "rules/$set.rules" "/etc/journal-watch/rules.d/$set.rules"
done
echo "Rule files: $(ls /etc/journal-watch/rules.d | tr '\n' ' ')"

conf=/etc/journal-watch/journal-watch.conf
if [ ! -e "$conf" ]; then
  if [ -e /etc/server-notify.env ]; then
    # server-notify is installed: send with the same settings
    { echo '# Uses the settings of server-notify (NTFY_URL, NTFY_TOKEN). Other options:'
      echo '# see journal-watch.conf.example in the repo.'
      echo '. /etc/server-notify.env'; } >"$conf"
  else
    install -m 600 journal-watch.conf.example "$conf"
    echo "Fill in NTFY_URL and NTFY_TOKEN: sudo nano $conf"
  fi
  chmod 600 "$conf"
fi

install -m 644 journal-watch.service journal-watch.timer /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now journal-watch.timer

# The zfs rules read what ZFS's event daemon logs; without it they stay silent
for set in "$@"; do
  [ "$set" = zfs ] || continue
  if ! command -v zed >/dev/null; then
    echo "WARNING: the zfs rules need ZFS's event daemon, and zed is not installed."
    echo "         Ubuntu, Debian: sudo apt install zfs-zed"
  elif ! systemctl is-active --quiet zfs-zed.service; then
    echo "WARNING: the zfs rules need ZFS's event daemon, and zfs-zed.service is not running."
    echo "         Look: systemctl status zfs-zed"
  elif [ ! -e /etc/zfs/zed.d/all-syslog.sh ]; then
    echo "WARNING: zed does not log its events, so the zfs rules stay silent:"
    echo "         /etc/zfs/zed.d/all-syslog.sh is missing."
  fi
done
echo "Installed. Check: sudo journal-watch --test ; sudo journal-watch --dry-run --since -1d"
