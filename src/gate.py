#!/usr/bin/python3 -ISB
"""Vérifie le protocole APT v3 pendant DPkg::Pre-Install-Pkgs."""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, "/usr/lib/paqlift")
from transaction import digest


def actions(stream):
    if stream.readline().strip() != "VERSION 3":
        return None
    # Les lignes de configuration peuvent comprendre des informations privées.
    for line in stream:
        if not line.strip():
            break
    return stream


def check(stream, expected):
    stream = actions(stream)
    if stream is None:
        return False
    rows = []
    for line in stream:
        fields = line.split()
        if len(fields) != 9 or fields[-1] != "**REMOVE**" or fields[5] != "-":
            return False
        rows.append(tuple(fields[:3]))
    return bool(rows) and digest(sorted(rows)) == expected


def check_software(stream, expected):
    """Une seule mise à niveau APT, architecture et versions confirmées."""
    stream = actions(stream)
    if stream is None:
        return False
    unpacked = None
    configured = False
    for line in stream:
        fields = line.split()
        if len(fields)!=9 or fields[2]!=fields[6]:
            return False
        name,old,arch,_,op,new,_,_,action = fields
        if unpacked is None:
            if (op!="<" or not action.startswith("/") or not action.endswith(".deb")
                    or digest([name,old,arch,new])!=expected):
                return False
            unpacked = name,old,arch,new
        elif (configured or action!="**CONFIGURE**" or (name,arch,new)!=(unpacked[0],unpacked[2],unpacked[3])
              or (old,op) not in ((unpacked[1],"<"),(new,"="))):
            return False
        else:
            configured = True
    return unpacked is not None


def check_upgrade(stream, previous, target, checksum):
    """Contrôler les actions finales sous verrou et l’archive transmise à dpkg."""
    import releases
    stream = actions(stream)
    if stream is None:
        return False
    unpacked = configured = False
    try:
        releases.validate((target, checksum))
        if releases.version_key(previous) >= releases.version_key(target):
            return False
        for line in stream:
            fields = line.split()
            if (len(fields) != 9 or fields[0] != "uninstallpro" or fields[2] != "all"
                    or fields[5:7] != [target, "all"]):
                return False
            upgrade = fields[1] == previous and fields[4] == "<"
            action = fields[-1]
            if action == "**CONFIGURE**":
                if not unpacked or configured or not (upgrade or (fields[1] == target and fields[4] == "=")):
                    return False
                configured = True
            elif not unpacked and upgrade and action.startswith("/") and action.endswith(".deb"):
                with open(action, "rb") as archive:
                    releases.verify(archive.read(releases.LIMIT + 1), checksum)
                unpacked = True
            else:
                return False
    except (OSError, ValueError):
        return False
    return unpacked


if __name__ == "__main__":
    if "PAQLIFT_SOFTWARE" in os.environ:
        allowed = check_software(sys.stdin,os.environ["PAQLIFT_SOFTWARE"])
    elif "PAQLIFT_UPGRADE" in os.environ:
        allowed = check_upgrade(sys.stdin, os.getenv("PAQLIFT_PREVIOUS", ""),
                                os.getenv("PAQLIFT_TARGET", ""), os.getenv("PAQLIFT_UPGRADE"))
    else:
        allowed = check(sys.stdin, os.environ.get("PAQLIFT_EXPECTED", ""))
    if not allowed:
        sys.exit("PaqLift a interrompu l’opération. La transaction finale diffère du plan confirmé.")
