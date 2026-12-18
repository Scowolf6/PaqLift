"""Inventaire unifié. Une clé d'affichage n'est jamais un argument de commande."""
from __future__ import annotations

import configparser
import hashlib
import json
import os
import re
import shlex
import stat
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from catalogue import Package, ReadError, fold
from lang import t
import localapps
import market
import projects


@dataclass(frozen=True)
class Source:
    kind: str
    provider: str
    identity: str
    payload: object
    installation: None = None


def store(data, row, auxiliary=False):
    index = data.auxiliary if auxiliary else data.local_apps
    index[row.key] = row
    data.search[row.key] = fold(" ".join((row.name, row.key, row.summary, row.version, row.origin,
                                         row.local.identity if isinstance(row.local, Source) else "")))


def from_market(app):
    key = "/".join((app.kind, app.scope, app.key))
    summary = app.key + ("  ·  " + app.origin if app.origin else "")
    return Package(key, app.version, app.kib, app.kind, summary, arch="", app=app.title,
                   icon=app.base, protected=app.protected,
                   local=Source(app.kind, app.provider, app.key, app))


def path_key(kind, path):
    return kind + "/" + hashlib.sha256(os.fsencode(path)).hexdigest()[:24]


def dated(seconds):
    try:
        if 0 < seconds <= datetime.now().timestamp():
            return datetime.fromtimestamp(seconds)
    except (ValueError, OSError, OverflowError):
        pass


def children(root, limit=1500):
    try:
        if root.resolve() != root or not root.is_dir():
            return
        for n, path in enumerate(root.iterdir()):
            if n >= limit:
                return
            if not path.is_symlink():
                yield path
    except (OSError, RuntimeError):
        return


def read_text(path, maximum=262144):
    with open(path, "rb", opener=lambda p, f:os.open(p, f | os.O_NOFOLLOW | os.O_NONBLOCK)) as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > maximum:
            raise ValueError("metadata")
        return stream.read(maximum).decode("utf-8")


def appimage(path, title="", icon=""):
    if not path.is_absolute() or path.suffix.casefold() != ".appimage":
        return
    try:
        stamp = projects.fingerprint(path, False)
        with open(path, "rb", opener=lambda p, f:os.open(p, f | os.O_NOFOLLOW | os.O_NONBLOCK)) as stream:
            header = stream.read(11)
        if not header.startswith(b"\x7fELF") or header[8:] not in (b"AI\x01", b"AI\x02"):
            return
        personal = path.lstat().st_uid == os.getuid()
        name = title or path.stem
        project = projects.Project(name, "AppImage" if personal else "System", str(path), stamp)
        return Package(path_key("appimage", path), "—", stamp[2]//1024, "local", path.name,
                       arch="", app=name, icon=icon, protected=not personal, estimated=True,
                       installed=dated(stamp[3]/1e9), local=Source("appimage","AppImage",str(path),project))
    except (ReadError, ValueError, OSError, RuntimeError):
        return


def from_launcher(row):
    if isinstance(row.local, Source) or row.local.installation:
        return
    try:
        parser = configparser.ConfigParser(interpolation=None, strict=False)
        parser.read_string(read_text(row.local.launcher))
        tokens = shlex.split(parser["Desktop Entry"].get("Exec", ""))
        if tokens:
            return appimage(Path(tokens[0]), row.name, row.icon)
    except (OSError, KeyError, ValueError, configparser.Error):
        pass


def local_tools(home, system):
    roots = (home/".local/bin", home/"bin", system/"usr/local/bin", system/"usr/local/sbin")
    for root in roots:
        for path in children(root):
            try:
                if path.suffix.lower()==".appimage" or not os.access(path, os.X_OK):
                    continue
                stamp = projects.fingerprint(path, False)
                if root in roots[:2] and path.lstat().st_uid == os.getuid():
                    kind = "Local"
                else:
                    kind = "System"
                obj = projects.Project(path.name, kind, str(path), stamp)
                yield Package(path_key("tool",path), "—", stamp[2]//1024, "local", str(path),
                              arch="", app=path.name, estimated=True, installed=dated(stamp[3]/1e9),
                              local=Source("tool",t("Commande","Command"),str(path),obj))
            except (ReadError, OSError, ValueError, RuntimeError):
                continue


def developer(home, system):
    """Lire les métadonnées locales sans importer de module ni lancer npm."""
    roots = [(home/".npm-global/lib/node_modules", "npm"),
             (home/".local/lib/node_modules", "npm"), (system/"usr/local/lib/node_modules","npm")]
    for base in (home/".local/lib", system/"usr/local/lib"):
        for py in children(base, 200):
            if re.fullmatch(r"python3(?:\.\d+)?",py.name):
                roots.extend((py / sub, "Python") for sub in ("site-packages", "dist-packages"))
    for node in children(home/".nvm/versions/node", 32):
        roots.append((node/"lib/node_modules","npm"))
    count = 0
    for root, kind in roots:
        for path in children(root):
            is_py = kind == "Python"
            if is_py and path.suffix != ".dist-info":
                continue
            entries = children(path, 250) if not is_py and path.name.startswith("@") else [path]
            for folder in entries:
                if count >= 2500:
                    return
                try:
                    meta = folder / ("METADATA" if is_py else "package.json")
                    raw = read_text(meta, 512*1024)
                    if is_py:
                        fields = dict(re.findall(r"^(Name|Version): (.+)$",raw.split("\n\n",1)[0],re.M))
                        name, version = fields["Name"], fields["Version"]
                    else:
                        fields = json.loads(raw)
                        name, version = fields["name"], fields["version"]
                    if not all(isinstance(s,str) and 0 < len(s) <= 180 and s.isprintable() for s in (name, version)):
                        continue
                    yield Package(path_key(kind.lower(),folder),version,None,"local",str(folder),
                                  arch="",app=name,estimated=True,installed=dated(meta.stat().st_mtime),
                                  local=Source(kind.lower(),kind,str(folder),folder))
                    count += 1
                except (KeyError, ValueError, TypeError, OSError, RecursionError):
                    continue


def duplicates(data):
    # Un titre commun indique une piste, jamais l'autorisation d'effacer quoi que ce soit.
    groups = {}
    for row in [*data.entries.values(), *data.local_apps.values()]:
        if not row.app or row.residual or row.safeguard:
            continue
        key = " ".join(fold(row.name).split())
        for ending in (" web browser", " navigateur web"):
            if key.endswith(ending):
                key = key[:-len(ending)]
        if len(key) >= 2:
            groups.setdefault(key,[]).append(row)
    data.duplicates = {p.key for rows in groups.values() if len(rows)>1 for p in rows}


def attach(data, home=None, system=Path("/"), inventory=None):
    if not data.demo:
        localapps.attach(data, localapps.data_home(home))
    for key in data.auxiliary:
        data.search.pop(key, None)
    data.auxiliary.clear()
    apps, warnings = (inventory or market.inventory)(data.demo)
    for app in apps:
        store(data, from_market(app), auxiliary=app.protected)
    for note in warnings:
        if " · " in note:
            data.warnings.append(note)
    if data.demo:
        image = projects.Project("Pixel Notes","AppImage","~/Applications/Pixel-Notes.AppImage")
        store(data, Package("appimage/demo","—",46080,"local","Pixel-Notes.AppImage",arch="",
                            app=image.title, local=Source("appimage","AppImage",image.target,image)))
    else:
        home = home or Path.home()
        for key, row in list(data.local_apps.items()):
            image = from_launcher(row)
            if image:
                data.local_apps.pop(key)
                data.search.pop(key, None)
                store(data, image)
        for folder in (home/"Applications", home/"AppImages", home/"Downloads", home/"Téléchargements",
                       home/".local/bin", home/"bin", home/"opt", system/"opt",system/"usr/local/bin"):
            for path in children(folder):
                row = appimage(path)
                if row and row.key not in data.local_apps:
                    store(data,row)
        for browser in (local_tools,developer):
            for row in browser(home,system):
                store(data,row,auxiliary=True)
    duplicates(data)
