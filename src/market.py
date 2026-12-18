"""Inventaires Snap/Flatpak et réinstallation. Jamais de chaîne shell."""
from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from catalogue import VALID, APT, ReadError
from transaction import ENV, digest
from lang import t

SNAP = "/usr/bin/snap"
FLAT = "/usr/bin/flatpak"
SNAP_ID = re.compile(r"(?=.{1,40}$)[a-z0-9]+(?:-[a-z0-9]+)*(?:_[a-z0-9]{1,10})?")
FLAT_ID = re.compile(r"[A-Za-z_][\w-]*(?:\.[\w-]+){2,}", re.ASCII)
PART = re.compile(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,159}")
SCOPES = ("user", "system")


@dataclass(frozen=True)
class App:
    kind: str
    key: str
    title: str
    version: str
    scope: str = ""
    origin: str = ""
    kib: int | None = None
    protected: bool = False

    @property
    def base(self):
        return self.key.partition("/")[0].partition(":")[0]

    @property
    def stamp(self):
        return digest([self.kind, self.key, self.version, self.scope, self.origin])

    @property
    def provider(self):
        if self.kind == "flatpak":
            return "Flatpak · " + (t("Utilisateur", "User") if self.scope == "user" else t("Système", "System"))
        return {"apt":"APT", "snap":"Snap", "appimage":"AppImage", "local":t("Locale","Local")}.get(self.kind, "?")


def invoke(args, change=False, user=False):
    env = {**os.environ, "LC_ALL": "C.UTF-8"} if user else ENV.copy()
    result = subprocess.run(args, env=env, capture_output=True, text=True, encoding="utf-8",
                            errors="replace", stdin=subprocess.DEVNULL, timeout=None if change else 35)
    if result.returncode:
        raise ReadError((result.stderr or result.stdout or t("Commande impossible.", "Command failed.")).strip())
    return result.stdout


def parse_snap(text, mounts=Path("/snap"), snaps=Path("/var/lib/snapd/snaps")):
    result = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) < 5 or not SNAP_ID.fullmatch(parts[0]):
            continue
        name, version, rev, channel = parts[:4]
        if not re.fullmatch(r"x?\d+", rev):
            continue
        flags = set(parts[-1].split(","))
        # Seules les applications dont le type est confirmé peuvent être retirées.
        allowed = False
        try:
            meta = (mounts/name/rev/"meta/snap.yaml").read_text(encoding="utf-8")
            typ = re.search(r"^type:\s*([^\s#]+)", meta, re.M)
            allowed = (not typ or typ[1].strip("\"'") == "app") and bool(re.search(r"^apps:", meta, re.M))
        except (OSError, UnicodeError):
            pass
        sensitive = (name in {"snapd", "core", "bare", "snapd-desktop-integration"}
                     or bool(re.fullmatch(r"core[0-9]+", name))
                     or bool(flags & {"base", "kernel", "gadget", "snapd", "disabled", "broken"}))
        try:
            kib = (snaps/(name+"_"+rev+".snap")).stat().st_size // 1024
        except OSError:
            kib = None
        result.append(App("snap", name, name, version+" · "+rev, "system", channel, kib,
                          not allowed or sensitive))
    return result


def parse_flatpak(text, scope):
    result = []
    if scope not in SCOPES:
        raise ReadError("Flatpak scope")
    for line in text.splitlines():
        fields = line.split("\t")
        if len(fields) < 6:
            continue
        name, arch, branch, label, version, origin = [s.strip() for s in fields[:6]]
        if not FLAT_ID.fullmatch(name) or not all(PART.fullmatch(s) for s in (arch, branch)):
            continue
        kib = None
        if len(fields) > 6:
            raw = fields[6].strip().replace("\u00a0", " ")
            match = re.fullmatch(r"([0-9.]+)\s*([kKmMgGtT]?i?B|bytes|byte)", raw)
            if match:
                units = match[2].lower()
                power = max(0, "bkmgt".find(units[0]))
                try:
                    kib = int(float(match[1]) * (1024 if "i" in units else 1000)**power / 1024)
                except (ValueError, OverflowError):
                    pass
        result.append(App("flatpak", "/".join((name, arch, branch)), label or name,
                          version or branch, scope, origin, kib))
    return result


def list_snaps():
    return parse_snap(invoke([SNAP, "list"], user=os.geteuid() != 0))


def list_flatpaks(scope):
    if scope not in SCOPES:
        raise ReadError("Flatpak scope")
    return parse_flatpak(invoke([FLAT, "list", "--app", "--"+scope,
                          "--columns=application,arch,branch,name,version,origin,size"],
                          user=True), scope)


def inventory(demo=False):
    if demo:
        return [
            App("snap", "draw-studio", "Draw Studio", "5.1 · 131", "system", "latest/stable", 292864),
            App("snap", "core24", "core24", "24 · 912", "system", "latest/stable", 66560, True),
            App("flatpak", "org.demo.Sound/x86_64/stable", "Sound Studio", "2.8", "user", "flathub", 112640),
            App("flatpak", "org.demo.Movie/x86_64/stable", "Movie Lab", "1.5", "system", "flathub", 193536)
        ], []
    rows, warnings = [], []
    for path, heading, call in ((SNAP, "Snap", list_snaps), (FLAT, "Flatpak", None)):
        if not os.access(path, os.X_OK):
            warnings.append(heading+t(" indisponible", " unavailable"))
            continue
        for scope in (SCOPES if path == FLAT else ("",)):
            try:
                rows.extend(call() if call else list_flatpaks(scope))
            except (OSError, ReadError, subprocess.SubprocessError) as error:
                warnings.append(heading+" "+scope+" · "+str(error)[:170])
    return rows, warnings


def snap_command(action, stamp, names, installed=None):
    if len(names) != 1 or not SNAP_ID.fullmatch(names[0]):
        raise ReadError("Invalid Snap identifier")
    name = names[0]
    items = list_snaps() if installed is None else installed
    found = next((x for x in items if x.key == name), None)
    if action == "snap-remove" and found and not found.protected and found.stamp == stamp:
        return [SNAP, "remove", name]
    if (action == "snap-install" and not found and "_" not in name
            and digest(["snap-install", name]) == stamp):
        return [SNAP, "install", name]
    raise ReadError(t("Snap protégé ou inventaire modifié. Actualisez la liste.",
                      "Protected snap or changed inventory. Refresh the list."))


def flat_command(item, install=False, installed=None):
    fields = item.key.split("/")
    if (item.kind != "flatpak" or item.scope not in SCOPES or len(fields) != 3
            or not FLAT_ID.fullmatch(fields[0]) or not all(PART.fullmatch(s) for s in fields[1:])):
        raise ReadError("Invalid Flatpak reference")
    apps = list_flatpaks(item.scope) if installed is None else installed
    known = next((p for p in apps if p.key == item.key and p.scope == item.scope), None)
    options = ["--"+item.scope, "--app", "--noninteractive", "--assumeyes"]
    if install and not known and PART.fullmatch(item.origin):
        return [FLAT, "install", *options, item.origin, "app/"+item.key]
    if not install and known and not known.protected and known.stamp == item.stamp:
        return [FLAT, "uninstall", *options, "--no-related", "app/"+item.key]
    raise ReadError(t("Source inconnue ou liste modifiée. Relancez l’analyse.",
                      "Unknown origin or changed inventory. Scan again."))


def change_flatpak(item, install, locked):
    if locked:
        raise ReadError("Read only")
    return invoke(flat_command(item, install), change=True, user=True)


def apt_install_plan(key, runner=invoke):
    if not VALID.fullmatch(key) or key.partition(":")[0].endswith(("+", "-")) or key.partition(":")[0] == "uninstallpro":
        raise ReadError(t("Nom APT non pris en charge.", "Unsupported APT package name."))
    args = ["--no-remove", "--no-upgrade", "--no-install-recommends",
            "-o", "APT::Get::AllowUnauthenticated=false",
            "-o", "APT::Get::allow-downgrades=false",
            "-o", "APT::Get::allow-change-held-packages=false", "install", "--", key]
    report = runner([APT, "-s", "-o", "APT::Get::Show-User-Simulation-Note=false", *args])
    lines = [line for line in report.splitlines() if line.startswith(("Remv ", "Purg ", "Inst ", "Conf "))]
    installs = [line.split()[1] for line in lines if line.startswith("Inst ") and len(line.split()) >= 2]
    if (not any(name == key or name == key.split(":")[0] for name in installs)
            or any(line.startswith(("Remv ", "Purg ")) for line in lines)
            or any(re.match(r"Inst \S+ \[", line) for line in lines)
            or any(len(line.split()) < 2 or line.split()[1] not in installs
                   for line in lines if line.startswith("Conf "))):
        raise ReadError(t("Réinstallation indisponible, paquet déjà présent ou plan incompatible.",
                          "Reinstallation unavailable, already installed or incompatible changes."))
    return digest(["apt-install", key, lines]), report, [APT, "-y", *args]
