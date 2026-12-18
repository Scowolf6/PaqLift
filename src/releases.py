"""Téléchargement à la demande. L’installation reste confiée au bureau."""
import hashlib
import json
import re
import tempfile
from pathlib import Path
from urllib.request import urlopen

ROOT = "https://raw.githubusercontent.com/Scowolf6/PaqLift/main/distributions/"


def fetch(name, limit):
    with urlopen(ROOT + name, timeout=15) as response:
        if response.geturl() != ROOT + name:
            raise ValueError("Unexpected redirect")
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Download too large")
    return data


def check(current, reader=fetch):
    info = json.loads(reader("latest.json", 4096))
    version, digest = info["version"], info["sha256"]
    if not re.fullmatch(r"[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6}", version):
        raise ValueError("Invalid version")
    if not re.fullmatch("[0-9a-f]{64}", digest):
        raise ValueError("Invalid checksum")
    if tuple(map(int, version.split("."))) > tuple(map(int, current.split("."))):
        return version, digest


def download(offer, reader=fetch):
    version, digest = offer
    name = f"PaqLift_{version}_all.deb"
    data = reader(version + "/" + name, 32 * 1024 * 1024)
    if hashlib.sha256(data).hexdigest() != digest or not data.startswith(b"!<arch>\n"):
        raise ValueError("Invalid .deb / SHA-256")
    target = Path(tempfile.mkdtemp(prefix="paqlift-")) / name
    target.write_bytes(data)
    return target
