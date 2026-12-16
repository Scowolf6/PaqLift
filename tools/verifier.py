#!/usr/bin/python3
"""Vérifier la correspondance entre les sources et le .deb sans l’installer."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import subprocess
import xml.etree.ElementTree as ET

BASE = Path(__file__).resolve().parents[1]


def main():
    files = list((BASE/"dist").glob("PaqLift_*_all.deb"))
    assert len(files) == 1, "Un seul .deb est attendu dans dist/"
    deb = files[0]
    version = deb.name.split("_")[1]
    expected = Path(str(deb)+".sha256").read_text().split()[0]
    assert sha256(deb.read_bytes()).hexdigest() == expected
    for key, value in (("Package", "uninstallpro"), ("Version", version), ("Architecture", "all")):
        assert subprocess.check_output(["dpkg-deb", "-f", str(deb), key], text=True).strip() == value
    with TemporaryDirectory() as folder:
        root = Path(folder)
        subprocess.run(["dpkg-deb", "-R", str(deb), folder], check=True)
        subprocess.run(["md5sum", "--quiet", "-c", "DEBIAN/md5sums"], check=True, cwd=root)
        assert (root/"DEBIAN/prerm").read_bytes() == (BASE/"packaging/prerm").read_bytes()
        assert os.access(root/"DEBIAN/prerm", os.X_OK)
        lib = root/"usr/lib/paqlift"
        for source in (BASE/"src").glob("*.py"):
            assert source.read_bytes() == (lib/source.name).read_bytes()
        for name in ("gate.py", "admin.py"):
            assert os.access(lib/name, os.X_OK)
        assert os.readlink(root/"usr/bin/uninstallpro") == "paqlift"
        assert os.access(root/"usr/bin/paqlift", os.X_OK)
        policies = list((root/"usr/share/polkit-1/actions").glob("*.policy"))
        assert len(policies) == 1
        assert ET.parse(policies[0]).findtext(".//allow_active") == "auth_admin"
        got = subprocess.check_output(["/usr/bin/python3", "-IB", str(lib/"paqlift.py"), "--version"], text=True)
        assert got.strip() == "PaqLift " + version
        names = list((root/"usr/share/applications").glob("*.desktop"))
        assert [f.name for f in names] == ["paqlift.desktop"]
        assert names[0].read_bytes() == (BASE/"packaging/paqlift.desktop").read_bytes()
        assert (root/"usr/share/pixmaps/paqlift.png").read_bytes() == (BASE/"assets/paqlift-256.png").read_bytes()
        for item in ("paqlift-update.timer", "paqlift-update.service"):
            assert (root/"usr/lib/systemd/system"/item).read_bytes() == (BASE/"packaging"/item).read_bytes()
        assert (root/"usr/bin/paqlift").read_bytes() == (BASE/"packaging/paqlift").read_bytes()
        subprocess.run(["desktop-file-validate", str(names[0])], check=True)
        for size in (32, 48, 64, 128, 256, 512):
            assert (root/f"usr/share/icons/hicolor/{size}x{size}/apps/paqlift.png").is_file()
    print("Paquet conforme aux sources et empreinte vérifiée.", deb.name)


if __name__ == "__main__":
    main()
