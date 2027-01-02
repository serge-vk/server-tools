# server-tools

Small tools that every Linux server gets, whatever it runs. Alerts go to an
[ntfy](https://ntfy.sh) server of your choice.

| Folder | What it is | Needs |
| --- | --- | --- |
| `notify/` | `server-notify`: send a message to ntfy from any script. `server-alert@.service`: an alert when a systemd service fails | sh, curl (systemd for the alert unit) |
| `journal-watch/` | reads new journal entries every 5 minutes and alerts on failed logins, OOM kills, disk errors and more ([README](journal-watch/README.md)) | systemd, awk, curl |

This repo is public and holds no addresses, tokens or other settings of any real
server. Those stay in `/etc` on each server.

## Install

Pick a version from the tags. The checkout belongs to root, and the installer never
changes it.

```
$ sudo git clone --branch v0.1.0 https://github.com/serge-vk/server-tools.git /opt/server-tools
$ sudo /opt/server-tools/install.sh base units       # journal-watch rule sets
$ sudo nano /etc/server-notify.env                   # NTFY_URL, NTFY_TOKEN
$ sudo server-notify --test                          # a message on your phone
$ sudo journal-watch --test                          # another one
```

**Update**, or go back to an older version:

```
$ sudo git -C /opt/server-tools fetch --tags
$ sudo git -C /opt/server-tools checkout v0.2.0
$ sudo /opt/server-tools/install.sh base units
```

The installed version is in `/usr/local/lib/server-tools/VERSION`.

## Settings on the server

| File | Contents |
| --- | --- |
| `/etc/server-notify.env` | ntfy address and token; may be a link to an existing settings file |
| `/etc/journal-watch/journal-watch.conf` | uses the file above by default; also cooldown and host name |
| `/etc/journal-watch/rules.d/` | rules; put your own in `local.rules` |

The installers create these files only when they are missing. The rule sets you name
are overwritten at each install.

## Alert when a service fails

In the service's `[Unit]` section:

```
OnFailure=server-alert@%n.service
```

This also works for user services, if that user may read `/etc/server-notify.env`.

## Exit codes

`server-notify` exits 0 even when sending fails, so that a job never fails because of
its alert. A program that must know uses `--strict`:

```
server-notify --strict high "Title" "Message"
```

| Code | Meaning with `--strict` |
| --- | --- |
| 0 | the ntfy server accepted the message |
| 1 | sending failed (no connection, or ntfy refused it) |
| 2 | wrong arguments (the same without `--strict`) |
| 3 | not set up on this server: settings missing, unreadable or broken, or `NTFY_URL` empty |

`--test` uses the same codes.

## Without systemd (e.g. a router)

Copy `notify/server-notify` alone and point it at a settings file:
`SERVER_NOTIFY_CONF=/path/to/server-notify.env server-notify high "Title" "Message"`.

## Licence

GPL 3.0, see [LICENSE](LICENSE).
