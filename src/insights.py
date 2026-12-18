"""Historique privé et observations locales. Aucun agent de suivi en arrière-plan."""
from __future__ import annotations

import gzip
import os
import re
import shutil
import sqlite3
import stat
import time
import xml.etree.ElementTree as ET
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from catalogue import VALID, fold
from desktop import state_dir
from lang import t
from market import App, FLAT_ID, SNAP_ID


@dataclass(frozen=True)
class Event:
    when: str
    action: str
    app: App
    ok: bool = True
    source: str = "PaqLift"


class History:
    def __init__(self, path=None):
        self.path = path or state_dir()/"journal.sqlite3"

    def append(self, action, applications, ok=True):
        self.path.parent.mkdir(0o700, parents=True, exist_ok=True)
        if self.path.is_symlink():
            raise OSError("Unexpected symbolic link")
        fd = os.open(self.path, os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        try:
            os.fchmod(fd, 0o600)
        finally:
            os.close(fd)
        now = datetime.now().isoformat(timespec="seconds", sep=" ")
        with closing(sqlite3.connect(str(self.path))) as connection, connection:
            connection.execute("""CREATE TABLE IF NOT EXISTS events (
                stamp TEXT, action TEXT, kind TEXT, package TEXT, title TEXT, version TEXT,
                scope TEXT, origin TEXT, success INTEGER)""")
            connection.executemany("INSERT INTO events VALUES (?,?,?,?,?,?,?,?,?)",
                [(now, action, a.kind, a.key, a.title, a.version, a.scope, a.origin, int(ok)) for a in applications])
            connection.execute("DELETE FROM events WHERE rowid NOT IN (SELECT rowid FROM events ORDER BY rowid DESC LIMIT 2000)")

    def read(self):
        if not self.path.is_file() or self.path.is_symlink():
            return []
        with closing(sqlite3.connect(self.path.resolve().as_uri()+"?mode=ro", uri=True)) as connection:
            return [Event(row[0], row[1], App(*row[2:8]), bool(row[8])) for row in
                    connection.execute("SELECT * FROM events ORDER BY rowid DESC LIMIT 2000")]


def record(action, apps, ok):
    try:
        History().append(action, apps, ok)
        return ""
    except (OSError, sqlite3.Error) as exc:
        return t("Journal indisponible. ", "History unavailable. ")+str(exc)


def from_apt(package):
    return App("apt", package.key, package.name, package.version, kib=package.kib, protected=package.safeguard)


def dpkg_events(directory=Path("/var/log")):
    result = []
    for filename in ("dpkg.log", "dpkg.log.1", "dpkg.log.2.gz", "dpkg.log.3.gz"):
        path = directory/filename
        if not path.is_file() or path.is_symlink():
            continue
        try:
            opener = gzip.open if filename.endswith(".gz") else open
            with opener(path, "rt", encoding="utf-8", errors="replace") as f:
                for item in f:
                    fields = item.split()
                    if len(fields) < 5 or fields[2] not in ("remove", "purge") or not VALID.fullmatch(fields[3]):
                        continue
                    _, _, action, key, version = fields[:5]
                    if key.endswith(":all"):
                        key = key[:-4]
                    result.append(Event(" ".join(fields[:2]), action,
                                        App("apt", key, key, version), True, "dpkg"))
        except (OSError, EOFError):
            continue
    return sorted(result, key=lambda e:e.when, reverse=True)[:2000]


def history(demo=False):
    if demo:
        return [Event("2026-12-15 17:20:46", "remove", App("flatpak", "org.demo.Photo/x86_64/stable",
                      "Photo Lab", "3.5", "user", "flathub")),
                Event("2026-12-09 11:52:00", "purge", App("apt", "outil-exemple", "outil-exemple", "1.0")),
                Event("2026-12-02 09:14:00", "remove", App("snap", "audio-demo", "Audio Demo", "1.0", "system"))]
    local = History().read()
    # dpkg peut terminer quelques secondes avant la validation du journal graphique.
    index = {}
    for event in local:
        if event.ok and event.app.kind == "apt":
            index.setdefault(event.app.base, []).append(datetime.fromisoformat(event.when))
    out = list(local)
    for event in dpkg_events():
        try:
            stamp = datetime.fromisoformat(event.when)
        except ValueError:
            continue
        if not any(abs((stamp-d).total_seconds()) < 300 for d in index.get(event.app.base, ())):
            out.append(event)
    return sorted(out, key=lambda e:e.when, reverse=True)


def tree_kib(folder, limit=15000, seconds=.22):
    """Taille partielle signalée si un budget ou un droit d'accès limite l'analyse."""
    total = 0
    approximate = False
    paths = [folder]
    end = time.monotonic()+seconds
    rootdev = os.stat(folder, follow_symlinks=False).st_dev
    while paths:
        try:
            with os.scandir(paths.pop()) as children:
                for item in children:
                    if limit <= 0 or time.monotonic() > end:
                        return total//1024, True
                    limit -= 1
                    try:
                        meta = item.stat(follow_symlinks=False)
                        if meta.st_dev != rootdev or item.is_symlink():
                            continue
                        if stat.S_ISDIR(meta.st_mode):
                            paths.append(Path(item.path))
                        elif stat.S_ISREG(meta.st_mode):
                            total += meta.st_size
                    except OSError:
                        approximate = True
        except OSError:
            approximate = True
    return total//1024, approximate


def residues(data, installed, events, home=None):
    home = home or Path.home()
    live = {p.base.casefold() for p in data.entries.values() if not p.residual}
    live.update(x.base.casefold() for x in installed)
    live.update(p.name.casefold() for p in data.local_apps.values())
    live.update(p.key.partition("/")[2].casefold() for p in data.local_apps.values() if p.channel=="local")
    gone = {x.base.casefold() for x in data.entries.values() if x.residual}
    gone.update(ev.app.base.casefold() for ev in events if ev.ok and ev.action in ("remove", "purge"))
    gone -= live
    gone = {s for s in gone if (VALID.fullmatch(s) or SNAP_ID.fullmatch(s) or FLAT_ID.fullmatch(s))
            and s not in {".", "..", "share", "applications", "icons", "trash", "systemd", "autostart", "flatpak", "snap", "paqlift"}}
    result = []
    end = time.monotonic()+6
    limited = False
    for rel in (".config", ".cache", ".local/share", ".local/state", ".var/app", "snap"):
        root = home/rel
        try:
            if not root.is_dir() or root.resolve() != root.absolute():
                continue
            for candidate in root.iterdir():
                if time.monotonic() >= end or len(result) >= 150:
                    return result, True
                try:
                    if (candidate.name.casefold() not in gone or candidate.is_symlink()
                            or not candidate.is_dir() or candidate.resolve().parent != root):
                        continue
                    amount, partial = tree_kib(candidate)
                    result.append((candidate, amount, partial))
                except OSError:
                    limited = True
        except OSError:
            limited = True
    return sorted(result, key=lambda x:-x[1]), limited


def _normal(text):
    text = fold(text).removesuffix(".desktop") if hasattr(str, "removesuffix") else re.sub(r"\.desktop$", "", fold(text))
    return re.sub(r"[^a-z0-9]+", "", text)


def _stamp(value):
    try:
        if value.isdigit():
            return int(value)
        when = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return int(when.timestamp())
    except (TypeError, ValueError, OverflowError, OSError):
        return 0


def last_seen(paths=None, now=None):
    """Ne conserver en mémoire que le dernier indice par application, jamais les URI."""
    now = now or time.time()
    data = Path(os.environ.get("XDG_DATA_HOME") or Path.home()/".local/share")
    paths = paths or (data/"recently-used.xbel", data/"gnome-shell/application_state")
    found = {}
    for path in paths:
        try:
            if not path.is_file() or path.is_symlink() or path.stat().st_size > 12*1024*1024:
                continue
            content = path.read_bytes()
            if b"<!DOCTYPE" in content or b"<!ENTITY" in content:
                continue
            for item in ET.fromstring(content).iter():
                if item.tag.rsplit("}", 1)[-1] != "application":
                    continue
                ident = item.get("id") or item.get("name", "")
                stamp = _stamp(item.get("last-seen") or item.get("modified", ""))
                if not ident or not 0 < stamp <= now:
                    continue
                keys = {ident}
                if ident.endswith(".desktop"):
                    keys.add(ident[:-8].rsplit(".", 1)[-1])
                for key in keys:
                    code = _normal(key)
                    if len(code) > 1:
                        found[code] = max(found.get(code, 0), stamp)
        except (OSError, ET.ParseError, ValueError):
            continue
    return found


def usage(apps, evidence, days=30, now=None):
    now = now or time.time()
    result = []
    for app in apps:
        keys = (app.title, app.base, app.base.rsplit(".", 1)[-1])
        last = max([evidence.get(_normal(s), 0) for s in keys] or [0])
        age = int((now-last)//86400) if last else None
        result.append((app, age, "unknown" if age is None else "rare" if age >= days else "recent"))
    return sorted(result, key=lambda row:({"rare":0, "recent":1, "unknown":2}[row[2]], -(row[1] or 0), row[0].title))


def volumes(data, other):
    total, used, free = shutil.disk_usage("/") if not data.demo else (256<<30, 156<<30, 100<<30)
    apt = [from_apt(p) for p in data.entries.values() if not p.residual]
    all_apps = apt+other
    totals = []
    for source in ("apt", "snap", "flatpak"):
        values = [a.kib for a in all_apps if a.kind == source]
        totals.append((source, sum(x for x in values if x is not None) if any(x is not None for x in values) else None,
                       sum(x is None for x in values)))
    largest = sorted((a for a in all_apps if a.kib), key=lambda a:-a.kib)[:25]
    return (total//1024, used//1024, free//1024), totals, largest
