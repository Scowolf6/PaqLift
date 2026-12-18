"""Inventaire non privilégié. Aucune commande Exec des lanceurs n’est exécutée."""
import configparser
import os
import re
import shlex
import stat
import subprocess
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import Optional

import localapps

from catalogue import Package, ReadError, VALID, fold
from lang import t


@dataclass(frozen=True)
class Project:
    title: str
    kind: str
    target: str
    stamp: tuple = ()
    installed: Optional[datetime] = None
    estimated: bool = False
    application: Optional[Package] = None


def fingerprint(path, personal=True, link=False):
    info = path.lstat()
    if (not (stat.S_ISREG(info.st_mode) or (link and stat.S_ISLNK(info.st_mode)))
            or (personal and info.st_uid != os.getuid()) or path.parent.resolve() != path.parent):
        raise ReadError(t("Fichier non personnel ou lien.", "Not a personal file or a link."))
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def instructions(root):
    """Lire les indices du projet sans lancer make ni interpréter un script."""
    lines = []
    for directory in (root, root / "build"):
        if directory.is_symlink():
            continue
        for name in ("uninstall.sh", "Makefile", "install_manifest.txt"):
            path = directory / name
            try:
                if path.is_symlink() or not path.is_file():
                    continue
                if name == "Makefile":
                    with path.open("rb") as stream:
                        if not re.search(rb"(?m)^uninstall[ \t]*:", stream.read(1048576)):
                            continue
                    lines.append("make -C " + shlex.quote(str(directory)) + " uninstall")
                elif name == "uninstall.sh":
                    lines.append(str(path))
                else:
                    lines.append("CMake · " + str(path))
            except OSError:
                continue
    return lines


def inventory(data, home=None, extra=(), system=Path("/")):
    root = localapps.data_home(home)
    home = home or Path.home()
    rows = [Project(p.name, "APT", p.key, installed=p.installed) for p in data.entries.values()
            if not p.residual and not p.app and p.manual is not False]
    personal_apps = list(localapps.applications(root))
    own_launchers = {p.local.launcher for p in personal_apps}
    for app in personal_apps:
        name = app.name + (" · " + app.version if app.local.installation else "")
        rows.append(Project(name, t("Locale", "Local"), str(app.local.launcher),
                            installed=app.installed, estimated=True, application=app))
    personal_bins = {home / "bin", home / ".local/bin"}
    bins = personal_bins | {system / "usr/local/bin", system / "usr/local/sbin"}
    roots = {system / "opt", home / ".local/opt", home / "opt", home / "Applications",
             system / "usr/local/lib", system / "usr/local/share", home / ".local/share", root}
    folders = bins | roots | {home / name for name in ("AppImages", "Downloads",
                          "Téléchargements")}
    folders.update([system / "usr/local/share/applications", system / "usr/share/applications"])
    folders.update(extra)
    for folder in sorted(folders):
        try:
            if not folder.is_dir() or folder.resolve() != folder:
                continue
            if folder in extra:
                rows.append(Project(folder.name, "Projet", str(folder)))
            for path in folder.iterdir():
                try:
                    if path in own_launchers:
                        continue
                    ext = path.suffix.lower()
                    if path.is_symlink():
                        if folder in bins:
                            stamp = fingerprint(path, False, True)
                            kind = "Link" if folder in personal_bins and path.lstat().st_uid == os.getuid() else "System"
                            rows.append(Project(path.name, kind, str(path), stamp))
                        continue
                    if folder in roots and path.is_dir():
                        if (folder.name in ("opt", "Applications") or instructions(path)
                                or (path / path.name).is_file() or (path / "bin").is_dir()):
                            rows.append(Project(path.name, "Projet", str(path)))
                        continue
                    if ext not in (".appimage", ".desktop") and folder not in bins:
                        continue
                    stamp = fingerprint(path, False)
                    personal = path.stat().st_uid == os.getuid()
                    if ext == ".appimage":
                        with path.open("rb") as f:
                            header = f.read(11)
                        if header.startswith(b"\x7fELF") and header[8:] in (b"AI\x01", b"AI\x02"):
                            rows.append(Project(path.stem, "AppImage" if personal else "System", str(path), stamp))
                    elif ext == ".desktop" and stamp[2] <= 262144:
                        parser = configparser.ConfigParser(interpolation=None, strict=False)
                        parser.read(path, encoding="utf-8")
                        d = parser["Desktop Entry"]
                        if d.get("Type") == "Application" and not d.getboolean("Hidden", fallback=False):
                            name = d.get(t("Name[fr]", "Name[en]")) or d.get("Name") or path.stem
                            rows.append(Project(name, "Desktop", str(path), stamp))
                    elif os.access(path, os.X_OK) and ext != ".desktop":
                        kind = "Local" if personal and folder in personal_bins else "System"
                        rows.append(Project(path.name, kind, str(path), stamp))
                except (configparser.Error, ValueError, OSError, KeyError, ReadError):
                    continue
        except OSError:
            continue
    for i, item in enumerate(rows):
        # La date d'un dossier varie dès qu'un fichier est ajouté ou retiré.
        if item.stamp and 0 < item.stamp[3] <= datetime.now().timestamp()*1e9:
            try:
                rows[i] = replace(item, installed=datetime.fromtimestamp(item.stamp[3]/1e9), estimated=True)
            except (OverflowError, OSError, ValueError):
                pass
    return sorted(rows, key=lambda p: (p.kind == "APT", fold(p.title)))


def trash(item, runner=subprocess.run):
    path = Path(item.target)
    personal_bin = path.parent in (Path.home() / "bin", Path.home() / ".local/bin")
    allowed = ((item.kind == "AppImage" and path.suffix.lower() == ".appimage")
               or (personal_bin and item.kind in ("Local", "Link")))
    if not allowed or fingerprint(path, link=item.kind == "Link") != item.stamp:
        raise ReadError(t("Cible modifiée ou non prise en charge.", "Changed or unsupported target."))
    runner(["/usr/bin/gio", "trash", "--", str(path)], check=True, timeout=20, capture_output=True)


def identify(path, data):
    output = subprocess.check_output(["/usr/bin/dpkg-deb", "--field", str(Path(path).absolute()),
                                      "Package", "Architecture"], text=True, timeout=10,
                                     stderr=subprocess.DEVNULL)
    fields = dict(line.split(": ", 1) for line in output.splitlines() if ": " in line)
    name, arch = fields.get("Package", ""), fields.get("Architecture", "")
    if VALID.fullmatch(name):
        matches = [p for p in data.entries.values() if p.base == name and p.arch == arch and not p.residual]
        if len(matches) == 1:
            return matches[0].key
    raise ReadError(t("Aucun paquet installé de ce nom et de cette architecture. Actualisez le catalogue.",
                      "No installed package matches this name and architecture. Refresh the catalog."))


def prepare_uninstall(path):
    """Seul un fichier choisi explicitement dans la boîte de dialogue est accepté."""
    path = Path(path)
    if path.name not in ("Makefile", "uninstall.sh") or not path.is_absolute():
        raise ReadError(t("Choisissez Makefile ou uninstall.sh.", "Select Makefile or uninstall.sh."))
    stamp = fingerprint(path, False)
    if stamp[2] > 1048576:
        raise ReadError(t("Fichier trop grand pour l’aperçu.", "Too large for preview."))
    content = path.read_text(encoding="utf-8")
    if path.name == "Makefile":
        if not re.search(r"(?m)^uninstall[ \t]*:", content):
            raise ReadError(t("Aucune cible uninstall explicite.", "No explicit uninstall target."))
        command = ("/usr/bin/make", "-f", "Makefile", "uninstall")
    else:
        command = ("/bin/bash", "./uninstall.sh")
    return path, stamp, content, command


def uninstall(plan, runner=subprocess.run):
    path, _, _, command = plan
    if os.geteuid() == 0 or prepare_uninstall(path) != plan:
        raise ReadError(t("Projet modifié ou session administrateur.", "Changed project or root session."))
    result = runner(["/usr/bin/setpriv", "--no-new-privs", "--", *command], cwd=path.parent, stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                    errors="replace", start_new_session=True, env={
                        "PATH": "/usr/bin:/bin", "HOME": str(Path.home()),
                        "LC_ALL": "C.UTF-8", "USER": os.environ.get("USER", "")})
    if result.returncode:
        raise ReadError(t("Échec de la procédure. Vérifiez les éventuels changements partiels.",
                          "Uninstall failed. Check for partial changes.") + "\n" + result.stdout[-4000:])
    return result.stdout[-4000:]
