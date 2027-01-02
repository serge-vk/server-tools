# journal-watch

Every 5 minutes, reads the systemd journal entries that are new since the last run,
matches them against simple rules, and sends one ntfy message per rule that fires:
bursts of failed SSH logins, sudo failures, OOM kills, disk errors, a file system
gone read-only, Caddy proxy errors, refused ntfy logins, firewall rate limits.

It is a POSIX shell script plus one awk program: `journalctl` hands over only the
new entries (it remembers its place with a cursor) and only the six fields the rules
use, and awk makes one pass over them. A run on a quiet server takes a few
milliseconds. It needs only systemd, awk and curl, so it installs on any
systemd-based Linux server.

| File | What it is |
| --- | --- |
| `journal-watch` | the program (`/usr/local/bin`) |
| `match.awk` | the matcher (`/usr/local/lib/journal-watch`) |
| `rules/*.rules` | rule sets: `base` (any server), `units` (failed services), `zfs`, `caddy`, `ntfy` |
| `journal-watch.conf.example` | settings: ntfy address and token, cooldown |
| `journal-watch.service`, `.timer` | runs it every 5 minutes, at the lowest CPU and disk priority |
| `install.sh` | installs or updates all of the above |

## Install

`sudo ./install.sh base units` in the repo's root installs this together with
`server-notify`, and both use the token in `/etc/server-notify.env`. To install only
journal-watch, run the `install.sh` in this folder; it then has its own settings:

```
$ sudo ./install.sh base units
$ sudo nano /etc/journal-watch/journal-watch.conf    # NTFY_URL, NTFY_TOKEN
$ sudo journal-watch --test                          # a message on your phone
```

`units` reports failed services. Leave it out where services already report their own
failures with `OnFailure=server-alert@%n.service`.

`zfs` is for servers with ZFS pools: `sudo ./install.sh base units zfs`. It reports
checksum, I/O and data errors, disks that are degraded, faulted or gone, and suspended
pools. It reads what ZFS's event daemon logs, so `zed` must be running (package
`zfs-zed` on Ubuntu and Debian); the installer warns if it is not.

An existing `journal-watch.conf` and your own rule files are never changed.

**What leaves the server:** each message quotes up to five matching log lines
(`SAMPLES`), which can hold user names and addresses. Check with `--dry-run` what your
rules would send.

## Rules

Format, in `rules/base.rules`: one line per rule with name, program or unit,
lowest journal level, how many hits per run before it sends, ntfy priority, and a
regular expression for the message. Rule files are installed to
`/etc/journal-watch/rules.d/`. Put your own in a separate file there, such as
`local.rules`: `install.sh` overwrites only the rule sets you name.

Try rules against older entries without sending anything:

```
$ sudo journal-watch --dry-run --since -1d
$ sudo journal-watch --dry-run --since "2026-12-19 08:00"
```

The same rule sends at most once an hour (`COOLDOWN`); hits in between are counted
and mentioned in the next message about that rule. Its own log:
`journalctl -u journal-watch`.
