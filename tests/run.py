#!/usr/bin/python3
"""Tests for server-notify and journal-watch. Needs curl and awk; no root, no systemd.
Runs the real scripts against a small local HTTP server and a fake journalctl."""
import http.server
import json
import os
import subprocess
import tempfile
import threading
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHELL = os.environ.get("TEST_SHELL", "sh").split()   # e.g. TEST_SHELL="busybox sh"


class Handler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"])).decode()
        self.server.got.append((dict(self.headers), body))
        self.send_response(self.server.status)
        self.end_headers()

    def log_message(self, *args):
        pass


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        self.web = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        self.web.got, self.web.status = [], 200
        threading.Thread(target=self.web.serve_forever, daemon=True).start()
        self.addCleanup(self.web.server_close)
        self.addCleanup(self.web.shutdown)
        self.settings = (f"NTFY_URL=http://127.0.0.1:{self.web.server_port}/alerts\n"
                         "NTFY_TOKEN=tk_test\n")

    def path(self, name, text=None, mode=0o644):
        p = os.path.join(self.dir, name)
        if text is not None:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                f.write(text)
            os.chmod(p, mode)
        return p

    def sh(self, script, *args, **env):
        env = {**os.environ, "no_proxy": "127.0.0.1", **env}
        return subprocess.run([*SHELL, os.path.join(ROOT, script), *args], env=env,
                              capture_output=True, text=True, check=False)


class Notify(Base):
    def notify(self, *args, settings=None):
        conf = self.path("notify.env", self.settings if settings is None else settings)
        return self.sh("notify/server-notify", *args, SERVER_NOTIFY_CONF=conf)

    def test_sends(self):
        self.assertEqual(self.notify("high", "Title", "line 1\nline 2").returncode, 0)
        headers, body = self.web.got[0]
        self.assertEqual(body, "line 1\nline 2")
        self.assertEqual((headers["Title"], headers["Priority"]), ("Title", "high"))
        self.assertEqual(headers["Authorization"], "Bearer tk_test")

    def test_at_sign_is_text_not_a_file(self):
        secret = self.path("secret", "do not send")
        self.notify("low", "t", "@" + secret)
        self.assertEqual(self.web.got[0][1], "@" + secret)

    def test_no_token(self):
        self.notify("low", "t", "m", settings=self.settings.replace("tk_test", ""))
        self.assertNotIn("Authorization", self.web.got[0][0])

    def test_empty_settings_only_print(self):
        r = self.notify("low", "t", "m", settings="NTFY_URL=\nNTFY_TOKEN=\n")
        self.assertEqual((r.returncode, self.web.got), (0, []))
        self.assertIn("not sent", r.stderr)

    def test_failure_exits_0_except_in_test_mode(self):
        self.web.status = 403
        r = self.notify("low", "t", "m")
        self.assertEqual(r.returncode, 0)
        self.assertIn("failed", r.stderr)
        self.assertEqual(self.notify("--test").returncode, 1)
        self.web.status = 200
        self.assertEqual(self.notify("--test").returncode, 0)


    def strict(self, *args, **kw):
        return self.notify("--strict", *(args or ("low", "t", "m")), **kw).returncode

    def test_strict_accepted(self):
        self.assertEqual(self.strict("high", "Title", "text"), 0)
        self.assertEqual((self.web.got[0][0]["Title"], self.web.got[0][1]), ("Title", "text"))

    def test_strict_sending_failed(self):
        for status in (302, 403, 500):
            self.web.status = status
            self.assertEqual(self.strict(), 1, status)
            self.assertEqual(self.notify("low", "t", "m").returncode, 0, status)
        self.assertEqual(self.strict(settings="NTFY_URL=http://127.0.0.1:1/x\n"), 1)

    def test_wrong_arguments(self):
        for args in ([], ["--strict"], ["--strict", "low", "t"], ["low", "t"],
                     ["--strict", "low", "t", "m", "extra"]):
            self.assertEqual(self.notify(*args).returncode, 2, args)
        self.assertEqual(self.web.got, [])

    def test_strict_not_set_up(self):
        self.assertEqual(self.strict(settings="NTFY_URL=\n"), 3)
        self.assertEqual(self.strict(settings="NTFY_URL='unclosed\n"), 3)
        self.assertEqual(self.notify("low", "t", "m", settings="NTFY_URL='unclosed\n").returncode, 1)
        missing = {"SERVER_NOTIFY_CONF": self.path("missing")}
        self.assertEqual(self.sh("notify/server-notify", "--strict", "a", "b", "c", **missing).returncode, 3)
        self.assertEqual(self.sh("notify/server-notify", "a", "b", "c", **missing).returncode, 0)

    @unittest.skipIf(os.getuid() == 0, "root can read every file")
    def test_unreadable_settings(self):
        conf = {"SERVER_NOTIFY_CONF": self.path("locked.env", self.settings, 0o000)}
        self.assertEqual(self.sh("notify/server-notify", "--strict", "a", "b", "c", **conf).returncode, 3)
        self.assertEqual(self.sh("notify/server-notify", "a", "b", "c", **conf).returncode, 1)


class JournalWatch(Base):
    def setUp(self):
        super().setUp()
        self.path("etc/journal-watch.conf", self.settings + "HOST_LABEL=box\n")
        for name in ("base", "zfs"):
            with open(f"{ROOT}/journal-watch/rules/{name}.rules", encoding="utf-8") as f:
                self.path(f"etc/rules.d/{name}.rules", f.read())
        self.path("bin/journalctl", f'#!/bin/sh\ncat "{self.dir}/journal"\n', 0o755)

    def watch(self, entries, *args):
        self.path("journal", "".join(json.dumps(e, separators=(",", ":")) + "\n" for e in entries))
        return self.sh("journal-watch/journal-watch", "--since", "-1h", *args,
                       PATH=f"{self.dir}/bin:{os.environ['PATH']}",
                       JOURNAL_WATCH_CONF_DIR=self.path("etc"),
                       JOURNAL_WATCH_STATE_DIR=self.path("state"),
                       JOURNAL_WATCH_AWK=os.path.join(ROOT, "journal-watch/match.awk"))

    OOM = {"SYSLOG_IDENTIFIER": "kernel", "PRIORITY": "3",
           "MESSAGE": "Out of memory: Killed process 1 (x)"}
    SSH = {"SYSLOG_IDENTIFIER": "sshd-session", "PRIORITY": "6",
           "MESSAGE": "Invalid user bob from 192.0.2.1"}

    def test_sends_then_holds_back(self):
        self.watch([self.OOM])
        headers, body = self.web.got[0]
        self.assertEqual((headers["Title"], headers["Priority"]), ("box: oom-kill (1)", "high"))
        self.assertEqual(headers["Authorization"], "Bearer tk_test")
        self.assertIn("Killed process", body)
        self.assertIn("held back", self.watch([self.OOM]).stdout)
        self.assertEqual(len(self.web.got), 1)

    def test_minimum_count(self):
        self.watch([self.SSH] * 9)
        self.assertEqual(self.web.got, [])
        self.watch([self.SSH] * 10)
        self.assertIn("... and 5 more", self.web.got[0][1])

    def test_zfs_rules(self):
        cases = {
            "class=checksum pool='tank' vdev=sda1 algorithm=fletcher4 size=4096": "zfs-errors",
            "class=io pool='tank' vdev=sda1 size=4096 err=5": "zfs-errors",
            "class=data pool='tank' priority=0 err=52": "zfs-errors",
            "class=statechange pool='tank' vdev=sda1 vdev_state=FAULTED": "zfs-disk",
            "class=statechange pool='tank' vdev=sda1 vdev_state=DEGRADED": "zfs-disk",
            "class=statechange pool='tank' vdev=sda1 vdev_state=UNAVAIL": "zfs-disk",
            "class=removed pool='tank' vdev=sda1 vdev_state=REMOVED": "zfs-disk",
            "class=vdev.open_failed pool='tank' vdev=sda1": "zfs-disk",
            "class=io_failure pool='tank'": "zfs-suspended",
            # Routine events
            "class=statechange pool='tank' vdev=sda1 vdev_state=ONLINE": None,
            "class=statechange pool='tank' vdev=sda1 vdev_state=OFFLINE": None,
            "class=scrub_start pool='tank'": None,
            "class=scrub_finish pool='tank'": None,
            "class=trim_finish pool='tank' vdev=sda1": None,
            "class=config_sync pool='data'": None,
            "class=pool_import pool='checksum'": None,
        }
        entries = [({"SYSLOG_IDENTIFIER": "zed", "PRIORITY": "5", "MESSAGE": "eid=7 " + m}, rule)
                   for m, rule in cases.items()]
        entries.append(({"SYSLOG_IDENTIFIER": "kernel", "PRIORITY": "4", "MESSAGE":
                         "WARNING: Pool 'tank' has encountered an uncorrectable I/O failure "
                         "and has been suspended."}, "zfs-suspended"))
        for entry, rule in entries:
            out = self.watch([entry], "--dry-run").stdout
            fired = [line.split()[2] for line in out.splitlines() if line.startswith("[")]
            self.assertEqual(fired, [rule] if rule else [], entry["MESSAGE"])

    def test_dry_run_sends_nothing(self):
        self.assertIn("oom-kill", self.watch([self.OOM], "--dry-run").stdout)
        self.assertEqual(self.web.got, [])

    def test_program_name_with_at_sign_is_text(self):
        # Any local user can log under any name: it must not make curl read a file
        self.path("secret: m", "do not send")
        self.watch([{"SYSLOG_IDENTIFIER": f"@{self.dir}/secret", "PRIORITY": "2", "MESSAGE": "m"}])
        self.assertEqual(self.web.got[0][1], f"@{self.dir}/secret: m")


if __name__ == "__main__":
    unittest.main()
