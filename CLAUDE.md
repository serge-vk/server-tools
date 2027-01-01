# Notes for Claude sessions

Generic tools for any Linux server. **This repo is public.**

- **Nothing about a real server**: no host names, domains, addresses, ports in use,
  user names or tokens, also not in examples, tests, commits or pull requests. Use
  `example.com`. Whatever belongs to one set-up goes in that set-up's own repo.
- Programs that run on servers are POSIX `sh` and awk, with only curl and systemd
  besides. `server-notify` must also run under busybox, without systemd.
- Install scripts are safe to re-run, never change existing settings in `/etc`, and
  never write inside the checkout.
- Servers install tags. A release changes `VERSION` and gets the matching tag `v<VERSION>`.
  Settings files that work with one version must keep working with the next.
- Other programs rely on the exit codes of `server-notify --strict` (README.md): do not
  change their meaning.
- Before a pull request: `tests/run.py`, and `shellcheck` on changed scripts.
