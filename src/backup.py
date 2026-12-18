"""Liste locale et portable. Une importation ne lance aucune commande."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import stat
import tempfile

from catalogue import VALID, Package, ReadError
from lang import t
from market import App, FLAT_ID, PART, SCOPES, SNAP_ID

LIMIT = 2*1024*1024
MAX_ITEMS = 12000
FORMAT = "paqlift-list-1"
FIELDS = ("kind","key","scope","origin")


def invalid():
    return ReadError(t("Liste PaqLift invalide ou trop volumineuse.", "Invalid or oversized PaqLift list."))


def parse(row):
    if not isinstance(row, dict) or set(row) != set(FIELDS):
        raise invalid()
    kind, key, scope, origin = (row[name] for name in FIELDS)
    if any(not isinstance(v,str) or len(v)>255 or not v.isprintable() for v in row.values()):
        raise invalid()
    if kind == "apt" and not scope and not origin:
        if (VALID.fullmatch(key) and not key.split(":")[0].endswith(("+","-"))
                and not Package(key,"",None,"","").safeguard):
            return App(kind,key,key,"")
    if kind == "snap" and scope == "system" and not origin:
        if (SNAP_ID.fullmatch(key) and "_" not in key and key not in {"snapd","bare","snapd-desktop-integration"}
                and not re.fullmatch(r"core[0-9]*",key)):
            return App(kind,key,key,"",scope)
    if kind == "flatpak" and scope in SCOPES and PART.fullmatch(origin):
        ref = key.split("/")
        if len(ref)==3 and FLAT_ID.fullmatch(ref[0]) and all(PART.fullmatch(s) for s in ref[1:]):
            return App(kind,key,key,"",scope,origin)
    if kind in ("local","appimage") and not origin and not scope and key and not any(c in key for c in "/\\<>"):
        return App(kind,key,key,"",protected=True)
    raise invalid()


def identity(app):
    return app.kind, app.key, app.scope


def index(data, exporting=False):
    result = {}
    for p in [*data.entries.values(),*data.local_apps.values()]:
        if p.residual or (exporting and (p.safeguard or not (p.app or p.manual))):
            continue
        if p.channel == "apt":
            key,scope,origin = p.key,"",""
        elif p.channel in ("snap","flatpak"):
            source = p.local.payload
            key,scope,origin = source.key,source.scope,source.origin if p.channel=="flatpak" else ""
        else:
            key,scope,origin = p.name,"",""
        try:
            app = parse(dict(kind=p.channel,key=key,scope=scope,origin=origin))
        except ReadError:
            continue
        result[identity(app)] = app
    return result


def save(path, data):
    items = sorted(index(data, True).values(),key=identity)
    rows = [{f:getattr(app,f) for f in FIELDS} for app in items]
    raw = (json.dumps(dict(format=FORMAT, items=rows),ensure_ascii=False,indent=2)+"\n").encode()
    if len(raw)>LIMIT or len(rows)>MAX_ITEMS:
        raise invalid()
    path = Path(path)
    if path.suffix.lower() != ".json" or path.is_symlink():
        raise invalid()
    fd, name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)
    return len(rows)


def load(path):
    with open(path,"rb",opener=lambda p,f:os.open(p,f|os.O_NOFOLLOW|os.O_NONBLOCK)) as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size>LIMIT:
            raise invalid()
        raw = stream.read(LIMIT+1)
    if len(raw)>LIMIT:
        raise invalid()
    try:
        obj = json.loads(raw.decode("utf-8"))
    except (ValueError,RecursionError):
        raise invalid() from None
    if (not isinstance(obj,dict) or set(obj)!={"format","items"} or obj["format"]!=FORMAT
            or not isinstance(obj["items"],list) or len(obj["items"])>MAX_ITEMS):
        raise invalid()
    apps = {}
    for row in obj["items"]:
        app = parse(row)
        if identity(app) in apps:
            raise invalid()
        apps[identity(app)] = app
    return tuple(apps.values())


def compare(items, data):
    present = index(data)
    result = []
    for app in items:
        match = present.get(identity(app))
        state = "present" if match else "manual" if app.protected else "missing"
        if match and match.origin != app.origin:
            state = "origin"
        result.append((state,app))
    return sorted(result,key=lambda pair:(pair[0]!="missing",pair[1].key.casefold()))
