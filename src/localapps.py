"""Applications du menu personnel XDG, séparées du dictionnaire des paquets APT."""
from __future__ import annotations

import configparser
import os
import stat
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from catalogue import Package, fold
from lang import t
import receipts


@dataclass(frozen=True)
class LocalSource:
    launcher: Path
    installation: receipts.Installation | None = None

    @property
    def folder(self):
        return self.installation.folder if self.installation else self.launcher.parent


def data_home(home=None):
    if home is None:
        value = Path(os.environ.get("XDG_DATA_HOME") or "")
        if value.is_absolute():
            try:
                return value.resolve()
            except (ValueError, OSError, RuntimeError):
                pass
        home = Path.home()
    path = home / ".local/share"
    try:
        return path.resolve()
    except (ValueError, OSError, RuntimeError):
        return path


def launcher_info(path):
    def opener(name, flags):
        return os.open(name, flags | os.O_NOFOLLOW | os.O_NONBLOCK)

    with open(path, "rb", opener=opener) as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > 262144:
            return None
        raw = stream.read(262145)
        if len(raw) > 262144:
            return None
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.read_string(raw.decode("utf-8"))
    d = parser["Desktop Entry"]
    if (d.get("Type") != "Application" or d.getboolean("Hidden", fallback=False)
            or d.getboolean("NoDisplay", fallback=False)
            or not (d.get("Exec") or d.getboolean("DBusActivatable", fallback=False))):
        return None
    name = d.get(t("Name[fr]", "Name[en]")) or d.get("Name") or path.stem
    summary = d.get(t("Comment[fr]", "Comment[en]")) or d.get("Comment", "")
    return name[:180], summary[:400], d.get("Icon", ""), info.st_mtime


def local_icon(icon, root):
    if "/" not in icon:
        return icon
    path = Path(icon)
    try:
        if (path.is_absolute() and path.suffix.lower() in (".svg", ".png", ".xpm")
                and (root in path.parents or Path("/usr/share") in path.parents or Path("/opt") in path.parents)
                and path.resolve() == path and path.is_file() and path.stat().st_size <= 1048576):
            return str(path)
    except (OSError, RuntimeError, ValueError):
        pass
    return ""


def applications(root=None):
    root = root or data_home()
    installations = {app.launcher: app for app in receipts.discover(root)}
    directory = root / "applications"
    paths = set(installations)
    try:
        if not directory.is_symlink():
            paths.update(directory.glob("*.desktop"))
    except OSError:
        pass
    for path in sorted(paths):
        install = installations.get(path)
        try:
            info = launcher_info(path) if not directory.is_symlink() else None
        except (OSError, KeyError, ValueError, configparser.Error):
            info = None
        if install:
            # Un lanceur modifié ne peut pas renommer la cible du retrait.
            name, version = "CyberBot", install.version
            summary = t("Assistant de vigilance installé pour ce compte.",
                        "Personal security assistant installed for this account.")
            stamp, kib = install.timestamp, install.kib
            icon = str(install.folder/"app/web/mark.svg")
        elif info:
            name, summary, icon, stamp = info
            version, kib = "—", None
        else:
            continue
        try:
            when = datetime.fromtimestamp(stamp) if 0 < stamp <= datetime.now().timestamp() else None
        except (OSError, ValueError, OverflowError):
            when = None
        yield Package("local/" + path.stem, version, kib, "local", summary,
                      arch="", app=name, icon=local_icon(icon, root),
                      installed=when, estimated=True, local=LocalSource(path, install))


def attach(data, root=None):
    if data.demo:
        return
    for key in data.local_apps:
        data.search.pop(key, None)
    data.local_apps.clear()
    for app in applications(root):
        data.local_apps[app.key] = app
        data.search[app.key] = fold(" ".join((app.app, app.summary, app.version, app.key)))
