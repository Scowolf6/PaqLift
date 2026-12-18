"""Reçus Linux de CyberBot. Ne jamais exécuter Exec ou un script trouvé sur le disque."""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from catalogue import ReadError
from lang import t

RECEIPT = ".cyberbot-linux.json"
VERSION = re.compile(r"[0-9]{1,8}(?:\.[0-9]{1,8}){2}")
HASH = re.compile(r"[0-9a-f]{64}")
REQUIRED = {"app/agent.py", "app/web/mark.svg", "Lancer_CyberBot.sh", "Desinstaller_CyberBot.sh"}


@dataclass(frozen=True)
class Installation:
    root: Path
    version: str
    signature: str
    timestamp: float
    kib: int | None

    @property
    def folder(self):
        return self.root / "cyberbot" / self.version

    @property
    def launcher(self):
        return self.root / "applications" / f"cyberbot-{self.version}.desktop"


@dataclass(frozen=True)
class Plan:
    installation: Installation
    files: tuple
    kept: tuple
    launcher: bool
    size: int


def invalid():
    return ReadError(t("Installation modifiée ou reçu non valide. Actualisez la liste.",
                       "Installation changed or invalid receipt. Refresh the list."))


@contextmanager
def directory(root, parts):
    """Descendre par des descripteurs de dossier, sans traverser de liens."""
    flags = os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY
    fd = os.open(root, flags)
    try:
        for name in parts:
            if not name or name in (".", "..") or "/" in name:
                raise invalid()
            child = os.open(name, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def read_file(parent, name, limit, keep=False):
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_size > limit:
            raise invalid()
        digest = hashlib.sha256()
        data = bytearray()
        length = 0
        while True:
            chunk = os.read(fd, 131072)
            if not chunk:
                break
            length += len(chunk)
            if length > limit:
                raise invalid()
            digest.update(chunk)
            if keep:
                data.extend(chunk)
        return digest.hexdigest(), info, bytes(data)
    finally:
        os.close(fd)


def record(root, version):
    if not VERSION.fullmatch(version) or root != root.resolve():
        raise invalid()
    with directory(root, ("cyberbot", version)) as parent:
        signature, info, raw = read_file(parent, RECEIPT, 2*1024**2, True)
    try:
        doc = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError) as exc:
        raise invalid() from exc
    if not isinstance(doc, dict) or doc.get("version") != version:
        raise invalid()
    files = doc.get("files")
    if not isinstance(files, dict) or len(files) > 4096 or not REQUIRED.issubset(files):
        raise invalid()
    for key, value in files.items():
        pieces = key.split("/")
        if (len(pieces) > 32 or len(key) > 2048 or any(part in ("", ".", "..", RECEIPT) for part in pieces)
                or not key.isprintable() or not isinstance(value, str) or not HASH.fullmatch(value)):
            raise invalid()
    entry = doc.get("entry")
    if not isinstance(entry, str) or not HASH.fullmatch(entry):
        raise invalid()
    return signature, info, files, entry


def discover(root):
    """Chaque version a son propre reçu. Un nom de lanceur seul n’autorise rien."""
    try:
        with directory(root, ("cyberbot",)) as fd:
            versions = [v for v in os.listdir(fd) if VERSION.fullmatch(v)]
    except OSError:
        return
    for version in sorted(versions)[:100]:
        try:
            signature, info, files, _ = record(root, version)
            total = 0
            for key in files:
                path = Path(key)
                try:
                    with directory(root, ("cyberbot", version, *path.parts[:-1])) as parent:
                        item = os.stat(path.name, dir_fd=parent, follow_symlinks=False)
                        if stat.S_ISREG(item.st_mode):
                            total += item.st_size
                except FileNotFoundError:
                    continue
            yield Installation(root, version, signature, info.st_mtime, total // 1024)
        except (OSError, ReadError, ValueError, RuntimeError):
            continue


def preview(install):
    signature, _, files, entry = record(install.root, install.version)
    if signature != install.signature:
        raise invalid()
    remove, keep = [], []
    total, budget = 0, 512 * 1024**2
    for key, expected in sorted(files.items()):
        parts = key.split("/")
        try:
            with directory(install.root, ("cyberbot", install.version, *parts[:-1])) as parent:
                digest, info, _ = read_file(parent, parts[-1], budget)
        except FileNotFoundError:
            continue
        budget -= info.st_size
        if digest == expected:
            total += info.st_size
            remove.append((key, expected))
        else:
            keep.append(key)
    try:
        with directory(install.root, ("applications",)) as parent:
            digest, _, _ = read_file(parent, install.launcher.name, 262144)
        launcher = digest == entry
        if not launcher:
            keep.append(install.launcher.name)
    except FileNotFoundError:
        launcher = False
    return Plan(install, tuple(remove), tuple(keep), launcher, total)


def unlink_checked(parent, name, expected):
    digest, info, _ = read_file(parent, name, 512 * 1024**2)
    current = os.stat(name, dir_fd=parent, follow_symlinks=False)
    if digest != expected or not os.path.samestat(info, current) or info.st_ctime_ns != current.st_ctime_ns:
        raise invalid()
    os.unlink(name, dir_fd=parent)


def remove(plan):
    """Ne viser que le contenu inchangé du reçu et les dossiers devenus vides."""
    app = plan.installation
    if os.geteuid() == 0 or preview(app) != plan:
        raise invalid()
    signature, _, _, entry = record(app.root, app.version)
    if signature != app.signature:
        raise invalid()
    dirs = set()
    for key, expected in plan.files:
        parts = key.split("/")
        with directory(app.root, ("cyberbot", app.version, *parts[:-1])) as parent:
            unlink_checked(parent, parts[-1], expected)
        dirs.update(tuple(parts[:i]) for i in range(1, len(parts)))
    if plan.launcher:
        with directory(app.root, ("applications",)) as parent:
            unlink_checked(parent, app.launcher.name, entry)
    with directory(app.root, ("cyberbot", app.version)) as parent:
        unlink_checked(parent, RECEIPT, app.signature)
    for parts in sorted(dirs, key=len, reverse=True):
        try:
            with directory(app.root, ("cyberbot", app.version, *parts[:-1])) as parent:
                os.rmdir(parts[-1], dir_fd=parent)
        except OSError:
            pass  # Le dossier peut contenir des fichiers personnels.
    with directory(app.root, ("cyberbot",)) as parent:
        try:
            os.rmdir(app.version, dir_fd=parent)
        except OSError:
            return False
    return True
