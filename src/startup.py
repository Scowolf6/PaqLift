"""Réglages XDG de l’utilisateur. Aucun fichier de /etc n'est modifié."""
import configparser
import hashlib
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path

from catalogue import ReadError
from lang import t

PROTECTED = ("polkit", "policykit", "keyring", "gnome-settings", "at-spi", "accessibility", "screenlock",
           "orca", "ssh-agent", "secret-service", "power-manager", "update-notifier", "xdg-", "ibus", "gsd-")


@dataclass(frozen=True)
class Entry:
    name: str
    path: Path
    enabled: bool
    local: bool
    protected: bool
    stamp: str
    detail: str = ""


def directories():
    user = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home()/".config")/"autostart"
    others = [Path(x)/"autostart" for x in (os.environ.get("XDG_CONFIG_DIRS") or "/etc/xdg").split(":") if x.startswith("/")]
    return [user, *others]


def read_entry(path, local):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 256000:
        raise ValueError("Unsupported launcher")
    payload = path.read_bytes()
    ini = configparser.ConfigParser(interpolation=None, strict=False)
    ini.read_string(payload.decode("utf-8"))
    d = ini["Desktop Entry"]
    if d.get("Type", "Application") != "Application":
        raise ValueError("Unexpected entry")
    hidden = d.getboolean("Hidden", fallback=False)
    active = not hidden and d.getboolean("X-GNOME-Autostart-enabled", fallback=True)
    name = d.get("Name[fr]" if t("fr", "en") == "fr" else "Name") or d.get("Name") or path.stem
    flags = " ".join((path.name, d.get("Exec", ""))).lower()
    sensitive = any(word in flags for word in PROTECTED) or d.getboolean("X-GNOME-Autostart-Phase-Locked", fallback=False)
    details = " ".join(k+"="+d.get(k) for k in ("OnlyShowIn", "NotShowIn", "TryExec") if d.get(k))
    return Entry(name, path, active, local, sensitive, hashlib.sha256(payload).hexdigest(), details)


def entries(paths=None):
    paths = paths or directories()
    seen = set()
    items = []
    for i, folder in enumerate(paths):
        try:
            for file in folder.glob("*.desktop"):
                if file.name in seen:
                    continue
                seen.add(file.name)
                try:
                    items.append(read_entry(file, i == 0))
                except (OSError, ValueError, KeyError, configparser.Error):
                    continue
        except OSError:
            continue
    return sorted(items, key=lambda item:item.name.casefold())


def toggle(entry, locked, paths=None):
    paths = paths or directories()
    target = paths[0]/entry.path.name
    valid = next((x for x in entries(paths) if x.path == entry.path), None)
    if locked or not valid or valid != entry or valid.protected or target.is_symlink():
        raise ReadError(t("Entrée protégée ou modifiée. Actualisez.", "Protected or changed entry. Refresh."))
    if not paths[0].is_absolute() or paths[0].is_symlink():
        raise ReadError("Invalid XDG directory")
    paths[0].mkdir(mode=0o700, parents=True, exist_ok=True)
    if not entry.local:
        if not entry.enabled or target.exists():
            raise ReadError(t("Cet élément dépend des réglages système.", "This item is managed by the system."))
        # Désactivation par surcharge minimale, sans recopier de ligne Exec.
        text = "[Desktop Entry]\nType=Application\nHidden=true\nX-PaqLift-Override=true\nName="+entry.name.replace("\n", " ")+"\n"
    else:
        text = target.read_text(encoding="utf-8")
        if "\nX-PaqLift-Override=true\n" in text and not entry.enabled and "\nExec=" not in text:
            if hashlib.sha256(target.read_bytes()).hexdigest() != entry.stamp:
                raise ReadError("Changed entry")
            target.unlink()
            return
        if not re.search(r"(?m)^Exec\s*=", text):
            raise ReadError(t("Lanceur incomplet.", "Incomplete launcher."))
        text = re.sub(r"(?im)^(Hidden|X-GNOME-Autostart-enabled)\s*=.*\n?", "", text)
        values = "Hidden="+str(entry.enabled).lower()+"\nX-GNOME-Autostart-enabled="+str(not entry.enabled).lower()+"\n"
        text = text.replace("[Desktop Entry]\n", "[Desktop Entry]\n"+values, 1)
        if values not in text:
            raise ReadError("Invalid desktop entry")
    fd, name = tempfile.mkstemp(prefix=".paqlift-", dir=paths[0])
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(text)
        if target.is_symlink() or (entry.local and hashlib.sha256(target.read_bytes()).hexdigest() != entry.stamp):
            raise ReadError("Changed entry")
        if entry.local:
            os.chmod(name, target.stat().st_mode & 0o700)
            os.replace(name, target)
        else:
            os.link(name, target)
    finally:
        if os.path.exists(name):
            os.unlink(name)
