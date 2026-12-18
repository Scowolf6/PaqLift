"""Canal GitHub, frontière polkit et contrôle final avant dpkg. Aucun accès réseau."""
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import gate
import releases
import selfupdate as update
import transaction as tr
from catalogue import ReadError


OLD = "6.3.0"
NEW = "6.4.0"
PACKAGE = b"!<arch>\nfixture"
SHA = hashlib.sha256(PACKAGE).hexdigest()
PLAN = ("Inst uninstallpro [6.3.0] (6.4.0 local-deb [all])\n"
        "Conf uninstallpro (6.4.0 local-deb [all])\n")


class Trust(unittest.TestCase):
    def test_manifest_must_still_match_before_download(self):
        for version, digest in ((OLD, SHA), (NEW, "0"*64), ("6.5.0", SHA)):
            reader = Mock(return_value=json.dumps({"version": version, "sha256": digest}))
            with self.assertRaises(ValueError):
                releases.confirmed(OLD, (NEW, SHA), reader)
            reader.assert_called_once_with("latest.json", 4096)

    def test_fixed_location_and_payload(self):
        reader = Mock(side_effect=[json.dumps({"version":NEW,"sha256":SHA}), PACKAGE])
        self.assertEqual(releases.confirmed(OLD, (NEW, SHA), reader), PACKAGE)
        self.assertEqual(reader.call_args.args[0], "6.4.0/PaqLift_6.4.0_all.deb")
        for bad in ("../payload", "https://example.org/", "6.3.1-rc", None):
            with self.assertRaises(ValueError):
                releases.package((bad, SHA), reader)
        self.assertEqual(reader.call_count, 2)

    def test_redirect_and_oversize_are_rejected(self):
        with patch("releases.http.client.HTTPSConnection") as https:
            conn = https.return_value
            response = conn.getresponse.return_value.__enter__.return_value
            response.status = 302
            with self.assertRaises(OSError):
                releases.fetch("latest.json", 4096)
            self.assertEqual(https.call_args.args[0], "raw.githubusercontent.com")
            self.assertEqual(conn.request.call_args.args[:2],
                             ("GET", "/Scowolf6/PaqLift/main/distributions/latest.json"))
            response.read.assert_not_called()
            response.status = 200
            response.read.return_value = b"12345"
            with self.assertRaises(ValueError):
                releases.fetch("latest.json", 4)
            self.assertEqual(conn.close.call_count, 2)

    def test_network_access_only_after_dropping_privileges(self):
        order = []
        account = Mock(pw_uid=42, pw_gid=65534)
        with patch("pwd.getpwnam", return_value=account), patch("releases.os") as uid, \
                patch("releases.confirmed", side_effect=lambda *_: order.append("request")):
            uid.setgroups.side_effect = lambda groups: order.append(groups)
            uid.setgid.side_effect = lambda group: order.append(group)
            uid.setuid.side_effect = lambda user: order.append(user)
            uid.geteuid.return_value = 42
            uid.getegid.return_value = 65534
            releases.fetch_as_apt(OLD, NEW, SHA)
            self.assertEqual(order, [[], 65534, 42, "request"])
            uid.geteuid.return_value = 0
            with self.assertRaises(ValueError):
                releases.fetch_as_apt(OLD, NEW, SHA)
            self.assertEqual(order.count("request"), 1)

    def test_only_the_authenticated_child_downloads_during_install(self):
        with patch("selfupdate.subprocess.run") as invoke:
            invoke.return_value.returncode = 0
            invoke.return_value.stdout = PACKAGE
            self.assertEqual(update.retrieve(OLD, NEW, SHA), PACKAGE)
            cmd = invoke.call_args.args[0]
            self.assertEqual(cmd, ["/usr/bin/python3", "-ISB", "/usr/lib/paqlift/releases.py",
                                   OLD, NEW, SHA])
            self.assertEqual(invoke.call_args.kwargs["env"], dict(tr.ENV, HOME="/nonexistent"))


class Installation(unittest.TestCase):
    def setUp(self):
        self.version = OLD
        self.state = "install ok installed"
        self.fields = {"Package":"uninstallpro", "Architecture":"all", "Version":NEW}
        self.plan = PLAN
        self.download = Mock(return_value=PACKAGE)
        self.steps = []
        self.paths = []
        self.applied = []

    def read(self, cmd):
        if cmd[0] == "/usr/bin/dpkg-query":
            self.assertEqual(cmd[-1], "uninstallpro")
            return self.state+"\t"+self.version+"\tall"
        if cmd[0] == "/usr/bin/dpkg-deb":
            path = Path(cmd[2])
            self.paths.append(path)
            self.assertEqual(path.read_bytes(), PACKAGE)
            self.assertEqual(path.stat().st_mode & 0o022, 0)
            self.assertEqual(path.parent.stat().st_mode & 0o022, 0)
            return self.fields[cmd[3]]+"\n"
        self.assertEqual(cmd[:2], ["/usr/bin/apt-get", "-s"])
        return self.plan

    def execute(self, cmd, env):
        self.applied.append(cmd)
        self.assertIn("--only-upgrade", cmd)
        self.assertIn("--no-remove", cmd)
        self.assertIn("DPkg::Pre-Install-Pkgs::="+tr.GATE, cmd)
        self.assertEqual(Path(cmd[-1]).read_bytes(), PACKAGE)
        self.assertEqual(env["PAQLIFT_UPGRADE"], SHA)
        self.version = NEW

    def install(self, checksum=SHA, args=(OLD, NEW)):
        update.install(checksum, args, reader=self.read, fetch=self.download, execute=self.execute,
                       notify=self.steps.append)

    def test_success_has_four_stages_and_cleans_up(self):
        self.install()
        self.assertEqual(self.steps, ["download", "verify", "install", "confirm"])
        self.assertEqual(len(self.applied), 1)
        self.assertFalse(self.paths[0].parent.exists())

    def test_local_path_old_version_hold_and_surplus_args_are_blocked(self):
        for args in [(OLD,"/tmp/foo.deb"), (OLD, OLD), (OLD, "6.2.0"), ("6.2.0",NEW), (OLD,NEW,"extra")]:
            with self.assertRaises((ReadError, ValueError)):
                self.install(args=args)
        self.state = "hold ok installed"
        with self.assertRaises(ReadError):
            self.install()
        self.download.assert_not_called()
        self.assertFalse(self.applied)

    def test_checksum_before_inspection_and_untrusted_metadata(self):
        with self.assertRaises(ValueError):
            self.install("0"*64)
        self.assertFalse(self.paths)
        for field in self.fields:
            with patch.dict(self.fields,{field:"other"}), self.assertRaises(ReadError):
                self.install()
        self.assertFalse(self.applied)
        self.assertTrue(all(not path.parent.exists() for path in self.paths))

    def test_another_package_or_changed_plan_blocks_execution(self):
        for plan in ("", PLAN.replace(OLD, "6.3.1"), PLAN.replace(NEW, "6.5.0"),
                     PLAN+"Remv extra [1.0]\n", PLAN+"Inst library (2.0)\n"):
            self.plan = plan
            with self.assertRaises(ReadError):
                self.install()
        self.assertFalse(self.applied)

    def test_installed_version_is_confirmed_and_errors_clean_up(self):
        self.execute = Mock()
        with self.assertRaises(ReadError):
            self.install()
        self.execute.side_effect = OSError("locked")
        with self.assertRaises(OSError):
            self.install()
        self.assertTrue(all(not path.parent.exists() for path in self.paths))


class FinalCheck(unittest.TestCase):
    def test_gate_rechecks_exact_archive_and_refuses_any_other_action(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"PaqLift_6.4.0_all.deb"
            path.write_bytes(PACKAGE)
            start = "VERSION 3\nAPT::Architecture=amd64\n\n"
            row = "uninstallpro 6.3.0 all none < 6.4.0 all none "
            valid = start+row+str(path)+"\n"+row+"**CONFIGURE**\n"
            def allows(content):
                return gate.check_upgrade(io.StringIO(content), OLD, NEW, SHA)
            self.assertTrue(allows(valid))
            for invalid in ("", start, valid.replace(OLD, "6.1.0"), valid.replace(NEW, "6.8.0"),
                            valid.replace("uninstallpro","other"), valid.replace("VERSION 3","VERSION 2"),
                            valid.replace("**CONFIGURE**","**REMOVE**"), valid+row+str(path)+"\n"):
                self.assertFalse(allows(invalid))
            path.write_bytes(PACKAGE+b"changed")
            self.assertFalse(allows(valid))

    def test_polkit_failure_and_cancellation_do_not_report_success(self):
        with patch("transaction.installed", return_value=True), patch("transaction.subprocess.Popen") as popen:
            process = popen.return_value.__enter__.return_value
            for code in (1, 126, 127):
                process.returncode = code
                process.stdout = iter(["PAQLIFT_STAGE verify\n", "stopped\n"])
                events = []
                with self.assertRaises(ReadError):
                    tr.apply("github-update", SHA, [OLD, NEW], read_only=False, progress=events.append)
                self.assertEqual(events, ["verify"])
                self.assertEqual(popen.call_args.args[0], [tr.PKEXEC, "--disable-internal-agent", tr.HELPER,
                                                          "github-update", SHA, OLD, NEW])
                self.assertNotIn("timeout", popen.call_args.kwargs)
            with self.assertRaises(ReadError):
                tr.apply("github-update", SHA, [OLD, NEW], read_only=True, progress=events.append)
            self.assertEqual(popen.call_count, 3)
