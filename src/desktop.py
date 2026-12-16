"""Installation non privilégiée de l'icône, compatible XDG et bureaux localisés."""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

if sys.flags.isolated:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from lang import t

ENTRY = Path("/usr/share/applications/paqlift.desktop")
PICTURE = Path("/usr/share/pixmaps/paqlift.png")
MARKER = "X-PaqLift-Shortcut=true"


def state_dir():
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home()/".local/state")/"paqlift"


def location(home=None, config=None):
    home = home or Path.home()
    config = config or (Path(os.environ.get("XDG_CONFIG_HOME") or home/".config")
                        if home == Path.home() else home/".config")
    if home == Path.home() and Path("/usr/bin/xdg-user-dir").is_file():
        try:
            p = subprocess.check_output(["/usr/bin/xdg-user-dir", "DESKTOP"],
                                        text=True, timeout=4).strip()
            if p and Path(p).is_absolute():
                return Path(p)
        except (OSError, subprocess.SubprocessError):
            pass
    try:
        text = (config/"user-dirs.dirs").read_text(encoding="utf-8")
        val = re.search(r'^XDG_DESKTOP_DIR="([^"]+)"', text, re.M)
        if val:
            path = Path(val[1].replace("$HOME", str(home)))
            if path.is_absolute():
                return path
    except (OSError, UnicodeError):
        pass
    for folder in ("Bureau", "Desktop"):
        if (home/folder).is_dir():
            return home/folder
    return home/("Bureau" if os.environ.get("LANG", "").startswith("fr") else "Desktop")


def install(folder=None, source=ENTRY, picture=PICTURE, trust=True, automatic=False):
    if os.geteuid() == 0 and source == ENTRY:
        raise OSError(t("Ouvrez votre session utilisateur, sans sudo.", "Run this command in your desktop session without sudo."))
    if not source.is_file() or not picture.is_file():
        raise OSError(t("Installez le paquet PaqLift avant de créer l’icône.", "Install PaqLift before creating the icon."))
    folder = folder or location()
    if not folder.is_absolute() or folder.resolve() in (Path.home().resolve(), Path("/")):
        raise OSError(t("Bureau XDG désactivé. Utilisez le menu Applications.", "XDG Desktop is disabled. Use the Applications menu."))
    if automatic and not folder.is_dir():
        raise OSError(t("Bureau XDG absent.", "XDG Desktop is unavailable."))
    folder.mkdir(mode=0o755, parents=True, exist_ok=True)
    content = source.read_text(encoding="utf-8").replace("\nIcon=paqlift\n",
                       "\nIcon=" + str(picture) + "\n" + MARKER + "\n")
    target = folder/"PaqLift.desktop"
    if target.is_symlink() or (target.exists() and (not target.is_file() or
            MARKER not in target.read_text(encoding="utf-8", errors="replace").splitlines())):
        raise OSError(t("Un autre fichier PaqLift.desktop existe déjà. Il reste intact.", "Another PaqLift.desktop file already exists. It has been left unchanged."))
    existing = target.is_file()
    if existing and automatic and os.access(target, os.X_OK) and target.read_bytes() == content.encode():
        return target, False
    fd, tmp = tempfile.mkstemp(prefix=".paqlift-", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
        os.chmod(tmp, 0o755)
        if existing:
            os.replace(tmp, target)
        else:
            # Ne pas remplacer un fichier apparu entre le contrôle et la création.
            try:
                os.link(tmp, target)
            except OSError as error:
                if isinstance(error, FileExistsError):
                    raise
                # Certains bureaux résident sur un volume sans liens physiques.
                with target.open("x", encoding="utf-8") as handle:
                    handle.write(content)
                    os.fchmod(handle.fileno(), 0o755)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    trusted = False
    if trust:
        try:
            trusted = subprocess.run(["/usr/bin/gio", "set", str(target), "metadata::trusted", "true"],
                                     timeout=5, capture_output=True).returncode == 0
        except (OSError, subprocess.SubprocessError):
            pass
    return target, trusted


def create_once():
    # Réutiliser le marqueur v5 pour respecter un raccourci supprimé volontairement.
    marker = state_dir()/"shortcut-v5"
    if marker.exists() or not ENTRY.exists():
        return
    try:
        marker.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        install(automatic=True)
        marker.touch(mode=0o600)
    except OSError:
        pass


def diagnostic():
    import importlib.util
    print("Python", sys.version.split()[0])
    for p in (ENTRY, PICTURE, Path("/usr/bin/paqlift"), Path("/usr/lib/paqlift/paqlift.py"),
              Path("/usr/share/icons/hicolor/256x256/apps/paqlift.png"), Path("/usr/bin/pkexec")):
        print("OK" if p.exists() else "ABSENT", p)
    print("PyQt5", "OK" if importlib.util.find_spec("PyQt5") else "ABSENT")
    print("Session graphique", os.environ.get("XDG_CURRENT_DESKTOP") or "?",
          "OK" if os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY") else "ABSENTE")
    shortcut = location()/"PaqLift.desktop"
    print("Raccourci", shortcut, "OK" if os.access(shortcut, os.X_OK) else "ABSENT ou non exécutable")
    for name in ("snap", "flatpak", "gio", "systemctl"):
        print(name, "OK" if os.access("/usr/bin/"+name, os.X_OK) else "indisponible")
    print("Journal", state_dir()/"launch.log")
    override = Path(os.environ.get("XDG_DATA_HOME") or Path.home()/".local/share")/"applications/paqlift.desktop"
    if override.exists():
        print("Priorité au lanceur local", override)
    subprocess.run(["/usr/bin/dpkg-query", "-W", "uninstallpro"], check=False)


if __name__ == "__main__":
    if sys.argv[1:] == ["--diagnostic"]:
        diagnostic()
    elif sys.argv[1:] in (["--installer-icone"], ["--install-shortcut"]):
        try:
            item, trusted = install()
            print(item)
            if not trusted:
                print("Si nécessaire, clic droit sur l’icône puis « Autoriser le lancement ».")
        except OSError as error:
            sys.exit(str(error))
    else:
        sys.exit(2)
