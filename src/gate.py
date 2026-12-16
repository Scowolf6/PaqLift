#!/usr/bin/python3 -ISB
"""Vérifie le protocole APT v3 pendant DPkg::Pre-Install-Pkgs."""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, "/usr/lib/paqlift")
from transaction import digest


def check(stream, expected):
    if stream.readline().strip() != "VERSION 3":
        return False
    # Les lignes de configuration peuvent comprendre des informations privées.
    for line in stream:
        if not line.strip():
            break
    rows = []
    for line in stream:
        fields = line.split()
        if len(fields) != 9 or fields[-1] != "**REMOVE**" or fields[5] != "-":
            return False
        rows.append(tuple(fields[:3]))
    return bool(rows) and digest(sorted(rows)) == expected


if __name__ == "__main__":
    if not check(sys.stdin, os.environ.get("PAQLIFT_EXPECTED", "")):
        sys.exit("PaqLift a interrompu l’opération. La transaction finale diffère du plan confirmé.")
