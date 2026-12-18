"""Canal public de PaqLift. Le processus de téléchargement ne reçoit aucune URL."""
import hashlib
import http.client
import json
import os
import re
import ssl
import sys
import tempfile
from pathlib import Path


HOST = "raw.githubusercontent.com"
PREFIX = "/Scowolf6/PaqLift/main/distributions/"
LIMIT = 32 * 1024 * 1024
VERSION_RE = re.compile(r"[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6}")
HASH_RE = re.compile(r"[0-9a-f]{64}")


def version_key(version):
    if not isinstance(version, str) or not VERSION_RE.fullmatch(version):
        raise ValueError("Invalid version")
    return tuple(map(int, version.split(".")))


def validate(offer):
    version, digest = offer
    version_key(version)
    if not isinstance(digest, str) or not HASH_RE.fullmatch(digest):
        raise ValueError("Invalid checksum")
    return version, digest


def fetch(name, limit):
    # Connexion directe à l'hôte prévu. Une redirection ou une page HTML est un échec.
    conn = http.client.HTTPSConnection(HOST, timeout=15, context=ssl.create_default_context())
    try:
        conn.request("GET", PREFIX + name, headers={"Cache-Control": "no-cache", "User-Agent": "PaqLift"})
        with conn.getresponse() as response:
            if response.status != 200:
                raise OSError("GitHub HTTP " + str(response.status))
            data = response.read(limit + 1)
    finally:
        conn.close()
    if len(data) > limit:
        raise ValueError("Download too large")
    return data


def check(current, reader=fetch):
    info = json.loads(reader("latest.json", 4096))
    if not isinstance(info, dict):
        raise ValueError("Invalid manifest")
    version, digest = validate((info.get("version"), info.get("sha256")))
    if version_key(version) > version_key(current):
        return version, digest


def verify(data, digest):
    if (len(data) > LIMIT or not data.startswith(b"!<arch>\n")
            or hashlib.sha256(data).hexdigest() != digest):
        raise ValueError("Invalid .deb / SHA-256")
    return data


def package(offer, reader=fetch):
    version, digest = validate(offer)
    name = f"PaqLift_{version}_all.deb"
    return name, verify(reader(version + "/" + name, LIMIT), digest)


def download(offer, reader=fetch):
    """Export manuel sans privilèges, pour les outils qui utilisent encore cette API."""
    name, data = package(offer, reader)
    target = Path(tempfile.mkdtemp(prefix="paqlift-")) / name
    target.write_bytes(data)
    return target


def confirmed(current, offer, reader=fetch):
    # Le résultat de la recherche dans la fenêtre n'autorise jamais à lui seul un paquet.
    if check(current, reader) != validate(offer):
        raise ValueError("The release has changed")
    return package(offer, reader)[1]


def fetch_as_apt(current, target, checksum):
    """Abandon définitif des privilèges avant la première requête du processus dédié."""
    import pwd
    account = pwd.getpwnam("_apt")
    if not account.pw_uid or not account.pw_gid:
        raise ValueError("Invalid APT account")
    os.setgroups([])
    os.setgid(account.pw_gid)
    os.setuid(account.pw_uid)
    if os.geteuid() != account.pw_uid or os.getegid() != account.pw_gid:
        raise ValueError("Could not switch to APT account")
    return confirmed(current, (target, checksum))


if __name__ == "__main__":
    if not (sys.flags.isolated and sys.flags.no_site and len(sys.argv) == 4 and os.geteuid() == 0):
        sys.exit("Installed updater only")
    try:
        sys.stdout.buffer.write(fetch_as_apt(*sys.argv[1:]))
    except (OSError, http.client.HTTPException, ValueError, KeyError, RecursionError) as exc:
        sys.exit(str(exc))
