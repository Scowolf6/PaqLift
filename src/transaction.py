"""Protocole de confirmation partagé par la fenêtre et le processus privilégié."""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from lang import t
from catalogue import APT, DPKG, FMT, Catalogue, ReadError, parse_inventory, run, simulate

LIB = Path("/usr/lib/paqlift")
HELPER = str(LIB / "admin.py")
GATE = str(LIB / "gate.py")
PKEXEC = "/usr/bin/pkexec"
ARCHIVES = Path("/var/cache/apt/archives")
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C.UTF-8", "HOME": "/root"}


def digest(value):
    raw = json.dumps(value, ensure_ascii=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


def records(data, plan):
    if data.demo or plan.caution or not plan.changes:
        raise ReadError(t("Cette simulation ne peut pas être appliquée.", "This preview cannot be applied."))
    result = []
    for op, key in plan.changes:
        p = data.entries.get(key)
        if op not in ("Remv", "Purg") or p is None or p.safeguard:
            raise ReadError(t("Le plan comporte une opération exclue.", "The plan includes an excluded operation."))
        result.append((p.base, p.version, p.arch))
    return sorted(result)


def token(data, plan, action):
    if action not in ("remove", "purge"):
        raise ReadError(t("Action non prise en charge.", "Unsupported action."))
    expected = "Purg" if action == "purge" else "Remv"
    if any(op != expected for op, _ in plan.changes):
        raise ReadError(t("Choix incohérent avec la simulation.", "Choice does not match the simulation."))
    return digest([action, plan.requested, records(data, plan)])


@dataclass
class CacheState:
    count: int
    kib: int
    signature: str


def cache_state(folder=ARCHIVES):
    items = []
    try:
        for path in folder.iterdir():
            if path.name.endswith(".deb") and not path.is_symlink() and path.is_file():
                st = path.stat()
                items.append((path.name, st.st_size, st.st_mtime_ns))
    except OSError as exc:
        raise ReadError(t("Dossier des archives APT inaccessible. ", "Cannot access the APT archives folder. ") + str(exc)) from exc
    return CacheState(len(items), sum(x[1] for x in items) // 1024, digest(sorted(items)))


def checked_command(action, signature, keys, reader=run):
    """Reconstruire depuis dpkg. Les arguments de l'interface ne font pas autorité."""
    if not re.fullmatch(r"[a-f0-9]{64}", signature):
        raise ReadError(t("Confirmation non valide.", "Invalid confirmation."))
    if action == "clean":
        if keys:
            raise ReadError(t("Le nettoyage du cache n’accepte aucun nom de paquet.", "Clearing the cache takes no package arguments."))
        state = cache_state()
        if not state.count or state.signature != signature:
            raise ReadError(t("Le cache a changé. Ouvrez à nouveau son aperçu.", "The cache changed. Review it again."))
        return [APT, "clean"], ENV.copy()
    if action not in ("remove", "purge") or not 1 <= len(keys) <= 512 or len(set(keys)) != len(keys):
        raise ReadError(t("Action ou sélection incorrecte.", "Invalid action or selection."))
    text, warning = reader([DPKG, "-W", "-f", FMT])
    if warning:
        raise ReadError(warning)
    data = Catalogue(parse_inventory(text))
    plan = simulate(data, keys, action == "purge", reader)
    if token(data, plan, action) != signature:
        raise ReadError(t("Le plan APT a changé. Actualisez la liste et relancez la simulation.", "The APT plan changed. Refresh and repeat the simulation."))
    # Une seconde comparaison a lieu sous le verrou APT, juste avant dpkg.
    env = dict(ENV, PAQLIFT_EXPECTED=digest(records(data, plan)), DEBIAN_FRONTEND="noninteractive")
    cmd = [APT, "--assume-yes", "--no-download",
           "-o", "APT::Get::allow-remove-essential=false",
           "-o", "APT::Get::allow-change-held-packages=false",
           "-o", "DPkg::Pre-Install-Pkgs::=" + GATE,
           "-o", "DPkg::Tools::options::" + GATE + "::Version=3",
           "-o", "Dpkg::Use-Pty=0", action, "--", *keys]
    return cmd, env


def installed():
    return (Path(__file__).resolve().parent == LIB and os.access(PKEXEC, os.X_OK)
            and all(os.access(p, os.X_OK) for p in (HELPER, GATE)))


def apply(action, signature, keys, *, read_only, progress=None):
    if read_only or not installed():
        raise ReadError(t("Les modifications exigent la version installée et une session polkit.", "Changes require the installed version and a polkit session."))
    # Ne jamais arrêter dpkg avec un délai d'expiration.
    cmd = [PKEXEC, "--disable-internal-agent", HELPER, action, signature, *keys]
    options = dict(stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                   text=True, encoding="utf-8", errors="replace")
    if progress is None:
        result = subprocess.run(cmd, **options)
    else:
        output = ""
        with subprocess.Popen(cmd, **options) as proc:
            for line in proc.stdout:
                if line.startswith("PAQLIFT_STAGE "):
                    progress(line.split(" ", 1)[1].strip())
                else:
                    output = (output + line)[-4096:]
        result = subprocess.CompletedProcess(cmd, proc.returncode, output)
    if result.returncode == 126:
        raise ReadError(t("Authentification annulée.", "Authentication cancelled."))
    if result.returncode == 127:
        raise ReadError(t("Accès refusé. Vérifiez l’agent d’authentification polkit de votre session.", "Access denied. Check the polkit authentication agent for this session."))
    if result.returncode:
        raise ReadError(result.stdout.strip() or t("Opération interrompue par APT.", "APT interrupted the operation."))
    return result.stdout.strip()
