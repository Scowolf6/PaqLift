"""Mise à niveau du seul paquet PaqLift, dans l’assistant polkit installé."""
import os
import subprocess
import tempfile
from pathlib import Path

import releases
import updates
from catalogue import APT, DPKG, ReadError
from transaction import ENV, GATE, LIB


def run(cmd):
    result = subprocess.run(cmd, env=ENV, stdin=subprocess.DEVNULL, capture_output=True,
                            timeout=60, text=True, errors="replace")
    if result.returncode:
        raise ReadError(result.stderr.strip()[-420:] or "Vérification du paquet impossible.")
    return result.stdout


def installed_version(reader=run):
    raw = reader([DPKG, "-W", "-f", r"${Status}\t${Version}\t${Architecture}", updates.TARGET])
    parts = raw.strip().split("\t")
    if len(parts) != 3 or parts[0] != "install ok installed" or parts[2] != "all":
        raise ReadError("PaqLift doit être installé, configuré et non bloqué par APT.")
    releases.version_key(parts[1])
    return parts[1]


def retrieve(current, target, checksum):
    cmd = ["/usr/bin/python3", "-ISB", str(LIB / "releases.py"), current, target, checksum]
    result = subprocess.run(cmd, env=dict(ENV, HOME="/nonexistent"),
                            stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    if result.returncode:
        detail = result.stderr.decode("utf-8", "replace").strip()[:250]
        raise ReadError("Téléchargement refusé. Relancez la vérification. " + detail)
    return result.stdout


def enforce_package(path, target, reader=run):
    for field, value in (("Package", updates.TARGET), ("Version", target), ("Architecture", "all")):
        actual = reader(["/usr/bin/dpkg-deb", "-f", str(path), field]).strip()
        if actual != value:
            raise ReadError("Le paquet téléchargé ne correspond pas à PaqLift " + target + ".")


def apply(cmd, env):
    # Laisser APT et dpkg aller jusqu'au bout, même si la machine est lente.
    if subprocess.run(cmd, env=env, stdin=subprocess.DEVNULL).returncode:
        raise ReadError("APT n’a pas pu terminer la mise à jour.")


def progress(stage):
    print("PAQLIFT_STAGE " + stage, flush=True)


def install(checksum, args, *, reader=run, fetch=retrieve, execute=apply, notify=progress):
    if len(args) != 2:
        raise ReadError("Invalid arguments")
    previous, target = args
    releases.validate((target, checksum))
    if (releases.version_key(previous) >= releases.version_key(target)
            or installed_version(reader) != previous):
        raise ReadError("La version installée a changé. Rouvrez PaqLift.")
    notify("download")
    data = fetch(previous, target, checksum)
    notify("verify")
    releases.verify(data, checksum)
    # Dossier créé par le processus privilégié. Aucun chemin fourni par le client.
    with tempfile.TemporaryDirectory(prefix="paqlift-update-", dir="/var/tmp") as tmp:
        path = Path(tmp) / f"PaqLift_{target}_all.deb"
        with path.open("xb") as out:
            out.write(data)
        del data
        path.chmod(0o644)
        os.chmod(tmp, 0o755)  # Le compte _apt doit pouvoir lire l’archive publique.
        enforce_package(path, target, reader)
        options = [*updates.OPTIONS, "-o", "Dpkg::Use-Pty=0", "install", "--", str(path)]
        plan = updates.parse_plan(reader([APT, "-s", *options]))
        if not plan or plan[:2] != (previous, target):
            raise ReadError("La simulation APT ne correspond plus à la mise à jour.")
        env = dict(ENV, DEBIAN_FRONTEND="noninteractive", PAQLIFT_UPGRADE=checksum,
                   PAQLIFT_PREVIOUS=previous, PAQLIFT_TARGET=target)
        cmd = [APT, "-y", "-o", "DPkg::Pre-Install-Pkgs::=" + GATE,
               "-o", "DPkg::Tools::options::" + GATE + "::Version=3", *options]
        notify("install")
        execute(cmd, env)
        notify("confirm")
        if installed_version(reader) != target:
            raise ReadError("La nouvelle version de PaqLift n’a pas été confirmée par dpkg.")
