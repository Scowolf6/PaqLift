"""Interaction avec les vrais binaires dpkg/APT sur une base éphémère. Aucune application."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import catalogue as cat
import transaction as tr


def paragraph(name, section, kb, depends="", state="install ok installed", arch="amd64"):
    extra = f"Depends: {depends}\n" if depends else ""
    if state.endswith("config-files"):
        extra += "Config-Version: 1.2\n"
    return (f"Package: {name}\nStatus: {state}\nSection: {section}\nPriority: optional\n"
            f"Installed-Size: {kb}\nArchitecture: {arch}\nVersion: 1.2\n{extra}"
            "Maintainer: Test <test@example.invalid>\nDescription: Package for testing\n\n")


def fixture(root):
    for name in ("etc/apt/apt.conf.d", "etc/apt/preferences.d", "etc/apt/sources.list.d",
                 "var/lib/dpkg/updates", "var/lib/dpkg/info", "var/lib/apt/lists/partial",
                 "var/cache/apt/archives/partial", "var/log/apt"):
        (root/name).mkdir(parents=True, exist_ok=True)
    db = root/"var/lib/dpkg"
    db.joinpath("status").write_text(
        paragraph("essai-dessin", "graphics", 9370, "libdessin-essai", arch="all")+
        paragraph("libdessin-essai", "libs", 930)+paragraph("libexemple-essai", "libs", 572)+
        paragraph("exemple-residu", "libs", 60, state="deinstall ok config-files"))
    (root/"var/lib/apt/extended_states").write_text(
        "Package: libdessin-essai\nArchitecture: amd64\nAuto-Installed: 1\n\n"
        "Package: libexemple-essai\nArchitecture: amd64\nAuto-Installed: 1\n\n")
    (root/"apt.conf").write_text(
        f'Dir "{root}/";\nDir::State::status "{db}/status";\nDir::Etc "{root}/etc/apt";\n'
        'Dir::Bin::dpkg "/usr/bin/dpkg";\nAPT::Architecture "amd64";\n')


def reader(root, cmd):
    if cmd[:2] == [cat.DPKG, "-S"]:
        return "", ""
    if cmd[:2] == [cat.DPKG, "-W"]:
        cmd = [cat.DPKG, "--admindir="+str(root/"var/lib/dpkg"), *cmd[1:]]
    elif cmd[:2] not in ([cat.APT, "-s"], [cat.MARK, "showmanual"]):
        raise AssertionError("Tests en lecture seule")
    env = {"LC_ALL":"C.UTF-8", "PATH":"/usr/bin:/bin", "APT_CONFIG":str(root/"apt.conf")}
    out = subprocess.run(cmd, capture_output=True, text=True, env=env, check=True, timeout=20)
    return out.stdout, out.stderr.strip()


class RealApt(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        fixture(self.root)
        self.read = lambda cmd:reader(self.root, cmd)
        self.data = cat.scan(self.read)

    def tearDown(self):
        self.tmp.cleanup()

    def test_simulated_inventory(self):
        self.assertEqual([p.key for p in self.data.filter(6)], ["libexemple-essai"])
        self.assertEqual(self.data.filter(7)[0].key, "exemple-residu")
        self.assertTrue(self.data.entries["essai-dessin"].manual)
        self.assertFalse(self.data.entries["libdessin-essai"].manual)

    def test_real_dependency_simulation(self):
        plan = cat.simulate(self.data, ["libdessin-essai"], False, self.read)
        self.assertEqual(plan.extra, ["essai-dessin"])
        self.assertEqual(plan.total, 10300)
        sig = tr.token(self.data, plan, "remove")
        args, _ = tr.checked_command("remove", sig, plan.requested, self.read)
        self.assertEqual(args[-1], "libdessin-essai")

    def test_real_residual_simulation(self):
        plan = cat.simulate(self.data, ["exemple-residu"], True, self.read)
        self.assertEqual(plan.changes, [("Purg", "exemple-residu")])
        self.assertFalse(plan.caution)
