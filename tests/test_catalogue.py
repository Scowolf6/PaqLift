"""Inventaire et garde-fous, sans mutation du système hôte."""
import io
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import catalogue as cat
import transaction as tr
from gate import check


def line(key, arch="amd64", status="installed", want="install", version="1.0", kib="1024",
         section="utils", essential="no", protected="no", summary="Éditeur de test"):
    return "\t".join((key, arch, status, want, version, kib, section, essential, protected, summary))+"\n"


BASE = line("outil") + line("outil-doc") + line("obsolete", status="config-files")
BASE += line("protege", protected="yes") + line("bloque", want="hold") + line("clef", essential="yes")


def dataset():
    return cat.Catalogue(cat.parse_inventory(BASE))


def fake(plan="Remv outil [1.0]\n", content=BASE, warning=""):
    def reader(cmd):
        if cmd[0] == cat.DPKG:
            return content, ""
        return plan, warning
    return reader


class CatalogueTests(unittest.TestCase):
    def test_parse_status(self):
        table = cat.parse_inventory(BASE + line("absent", status="not-installed"))
        self.assertNotIn("absent", table)
        self.assertTrue(table["obsolete"].residual)
        self.assertIsNone(table["obsolete"].kib)
        self.assertTrue(table["clef"].protected)
        self.assertTrue(table["bloque"].held)

    def test_corrupt_inventory(self):
        for data in ("", "broken", line("../path")):
            with self.assertRaises(cat.ReadError):
                cat.parse_inventory(data)

    def test_unicode_search_and_order(self):
        data = cat.demo_catalogue()
        self.assertEqual([p.key for p in data.filter(0, "EDITEUR VECTORIELS")], ["inkscape"])
        self.assertEqual(data.filter(0, "", 1)[0].key, "blender")
        self.assertEqual(len(data.filter(2)), 6)
        self.assertEqual(len(data.filter(6)), 2)
        self.assertEqual(len(data.filter(7)), 1)

    def test_multiarch(self):
        data = cat.Catalogue(cat.parse_inventory(line("libxx:amd64")+line("libxx:i386", "i386")))
        self.assertEqual(data.resolve("libxx:i386"), "libxx:i386")
        self.assertNotIn(data.resolve("libxx"), data.entries)

    def test_empty_optional_does_not_imply_zero(self):
        def partial(cmd):
            if cmd[0] == cat.DPKG and cmd[1] == "-W":
                return BASE, ""
            raise cat.ReadError("Test")
        data = cat.scan(partial)
        self.assertIsNone(data.entries["outil"].manual)
        self.assertFalse(data.orphans_known)
        self.assertFalse(data.marks_known)
        self.assertEqual(len(data.warnings), 3)

    def test_size(self):
        self.assertEqual(cat.size(1024), "1 Mio")
        self.assertEqual(cat.size(1536), "1,5 Mio")
        self.assertEqual(cat.size(None), "Inconnue")

    def test_read_only(self):
        for cmd in ([cat.APT, "clean"], [cat.APT, "-s", "remove", "--", "--option"],
                    [cat.MARK, "hold", "exemple"], ["/bin/sh", "-c", "echo"]):
            with self.assertRaises(cat.ReadError):
                cat.run(cmd)

    def test_demo_is_inert(self):
        data = cat.demo_catalogue()
        with patch("subprocess.run", side_effect=AssertionError):
            plan = cat.simulate(data, ["blender"])
            self.assertEqual(plan.extra, ["atelier-rendu", "atelier-modeles"])
            self.assertEqual(plan.total, 411*1024)
            with self.assertRaises(cat.ReadError):
                tr.token(data, plan, "remove")

    def test_bad_names(self):
        for keys in ([], ["outil", "absent"], ["/tmp/abc"], ["-qq"], ["a;b"], ["outil\n"]):
            with self.assertRaises(cat.ReadError):
                cat.simulate(dataset(), keys, reader=fake())

    def test_purge_separate(self):
        with self.assertRaises(cat.ReadError):
            cat.simulate(dataset(), ["obsolete"], reader=fake())
        with self.assertRaises(cat.ReadError):
            cat.simulate(dataset(), ["obsolete", "outil"], True, fake())
        plan = cat.simulate(dataset(), ["obsolete"], True, fake("Purg obsolete"))
        self.assertIsNone(plan.total)
        self.assertFalse(plan.caution)

    def test_risky_plan_denied(self):
        for more in ("Remv protege", "Remv bloque", "Remv clef", "Conf outil", "Inst absent",
                     "Remv absent", "Purg outil-doc"):
            data = dataset()
            plan = cat.simulate(data, ["outil"], reader=fake("Remv outil\n"+more))
            self.assertTrue(plan.caution, more)
            with self.assertRaises(cat.ReadError):
                tr.token(data, plan, "remove")

    def test_warning_or_missing_action(self):
        self.assertTrue(cat.simulate(dataset(), ["outil"], reader=fake("")).caution)
        self.assertTrue(cat.simulate(dataset(), ["outil"], reader=fake(warning="warning")).caution)

    def test_filtered_desktop_files(self):
        data = dataset()
        with patch("configparser.ConfigParser.read", lambda parser, *a, **kw:parser.read_string(
                "[Desktop Entry]\nType=Application\nName=Tool\nName[fr]=Atelier\nIcon=atelier\n")):
            cat.attach_apps(data, "outil: /usr/share/applications/atelier.desktop\n")
        self.assertEqual(data.filter(0, "atel")[0].icon, "atelier")

    def test_system_protection(self):
        for key in ("linux-image-6.8.0", "ubuntu-desktop", "uninstallpro", "gnome-shell"):
            self.assertTrue(cat.parse_inventory(line(key))[key].safeguard)


class TransactionTests(unittest.TestCase):
    def setUp(self):
        data = dataset()
        self.plan = cat.simulate(data, ["outil"], reader=fake())
        self.key = tr.token(data, self.plan, "remove")

    def test_matching_plan(self):
        cmd, env = tr.checked_command("remove", self.key, ["outil"], fake())
        self.assertEqual(cmd[-3:], ["remove", "--", "outil"])
        self.assertIn("DPkg::Pre-Install-Pkgs::="+tr.GATE, cmd)
        self.assertEqual(env["PAQLIFT_EXPECTED"], tr.digest([("outil", "1.0", "amd64")]))
        self.assertNotIn("APT_CONFIG", env)

    def test_changed_plan_denied(self):
        for reader in (fake("Remv outil\nRemv outil-doc"), fake(content=line("outil", version="1.1")),
                       fake(content=line("outil", arch="i386")), fake(content=line("outil", want="hold"))):
            with self.assertRaises(cat.ReadError):
                tr.checked_command("remove", self.key, ["outil"], reader)

    def test_input_types_denied(self):
        for act, key, keys in (("install", self.key, ["outil"]), ("purge", self.key, ["outil"]),
                             ("remove", "x", ["outil"]), ("remove", self.key, ["outil", "outil"]),
                             ("clean", self.key, ["outil"]), ("remove", self.key, ["--help"])):
            with self.assertRaises(cat.ReadError):
                tr.checked_command(act, key, keys, fake())

    def test_gate(self):
        header = "VERSION 3\nAPT::Example=1\n\n"
        row = "outil 1.0 amd64 none > - - none **REMOVE**\n"
        key = tr.digest([("outil", "1.0", "amd64")])
        self.assertTrue(check(io.StringIO(header+row), key))
        for text in (header+row+row, header+row.replace("REMOVE", "CONFIGURE"), header,
                     header+row.replace("amd64", "i386"), header+"corrupt", row):
            self.assertFalse(check(io.StringIO(text), key))

    def test_cache_read(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            (path/"a.deb").write_bytes(b"1"*2048)
            (path/"other").touch()
            (path/"alias.deb").symlink_to("a.deb")
            state = tr.cache_state(path)
            self.assertEqual((state.count, state.kib), (1, 2))
            with patch("transaction.cache_state", return_value=state):
                self.assertEqual(tr.checked_command("clean", state.signature, [])[0], [cat.APT, "clean"])
                with self.assertRaises(cat.ReadError):
                    tr.checked_command("clean", self.key, [])

    def test_pkexec_cancel_and_readonly(self):
        with patch("transaction.installed", return_value=True), patch("subprocess.run") as run:
            with self.assertRaises(cat.ReadError):
                tr.apply("remove", self.key, ["outil"], read_only=True)
            run.assert_not_called()
            run.return_value = subprocess.CompletedProcess([], 126, "")
            with self.assertRaisesRegex(cat.ReadError, "annulée"):
                tr.apply("remove", self.key, ["outil"], read_only=False)
            self.assertEqual(run.call_args[0][0][:3], [tr.PKEXEC, "--disable-internal-agent", tr.HELPER])
