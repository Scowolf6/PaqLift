#!/usr/bin/python3
"""Vérification GIO/Qt dans une copie isolée du paquet, sans installer de logiciel."""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def check(folder):
    base = Path(__file__).resolve().parents[1]
    binary, = (base/"dist").glob("PaqLift_*_all.deb")
    subprocess.run(["dpkg-deb", "-x", str(binary), str(folder)], check=True)
    user = folder/"home"
    user.mkdir()
    os.environ.update({"HOME":str(user), "XDG_CONFIG_HOME":str(user/".config"),
                       "XDG_STATE_HOME":str(user/".local/state"), "XDG_DATA_HOME":str(user/".local/share"),
                       "XDG_DATA_DIRS":str(folder/"usr/share")+":/usr/share", "QT_QPA_PLATFORM":"offscreen"})
    lib = folder/"usr/lib/paqlift"
    sys.path.insert(0, str(lib))
    import desktop
    from gi.repository import Gio
    launcher = folder/"usr/bin/paqlift"
    menu = folder/"usr/share/applications/paqlift.desktop"
    picture = folder/"usr/share/pixmaps/paqlift.png"
    assert "/usr/bin/paqlift" in menu.read_text()
    # Relocaliser les chemins absolus uniquement dans la copie de test.
    launcher.write_text(launcher.read_text().replace("/usr/lib/paqlift", str(lib)))
    menu.write_text(menu.read_text().replace("/usr/bin/paqlift", str(launcher)))
    target, _ = desktop.install(user/"Bureau", menu, picture, trust=False)
    assert os.access(target, os.X_OK)
    info = Gio.DesktopAppInfo.new("paqlift.desktop")
    assert info and info.should_show() and info.get_name() == "PaqLift"
    assert info.get_executable() == str(launcher) and info.get_icon().to_string() == "paqlift"
    assert set(info.list_actions()) == {"Demo", "ReadOnly", "Tools", "Catalog"}
    assert Gio.DesktopAppInfo.new_from_filename(str(target)).get_icon().get_file().get_path() == str(picture)
    version = subprocess.check_output([str(launcher), "--version"], text=True).strip()
    assert version == "PaqLift "+binary.name.split("_")[1]
    print("Menu et icône du bureau reconnus par GIO.", version, flush=True)
    # Chaque essai se termine dans son groupe de processus isolé. La sortie
    # 124 indique que Qt est resté ouvert jusqu'à l'expiration du délai.
    wrapper = folder/"usr/bin/paqlift-test"
    text = ('#!/bin/sh\n/usr/bin/timeout -k 1 2 "'+str(launcher)+'" "$@"\n'
            'printf "%s" "$?" > "'+str(folder/"code")+'"\n')
    wrapper.write_text(text)
    wrapper.chmod(0o755)
    for path in (menu, target):
        fixture = folder/"verify.desktop"
        fixture.write_text(path.read_text().replace(str(launcher)+"\n", str(wrapper)+" --demo\n"))
        subprocess.run(["desktop-file-validate", str(fixture)], check=True)
        assert Gio.DesktopAppInfo.new_from_filename(str(fixture)).launch([], None)
        for _ in range(100):
            if (folder/"code").is_file() and (folder/"code").read_text():
                break
            time.sleep(.05)
        code = (folder/"code").read_text()
        (folder/"code").unlink()
        report = (user/".local/state/paqlift/launch.log").read_text()
        assert code == "124" and "Traceback" not in report, (path, code, report)
        print(path.name, "a lancé la démonstration Qt hors écran.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(tmp))
