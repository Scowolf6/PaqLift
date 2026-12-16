#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Helper privilégié UninstallPro — exécuté via pkexec (polkit).
Valide les noms de paquets et lance apt-get / dpkg de façon sécurisée.
"""
import re
import subprocess
import sys

PKG_RE = re.compile(r"^[a-z0-9][a-z0-9+.\-]*(?::[a-z0-9][a-z0-9-]*)?$")

def valid_pkgs(pkgs):
    out = []
    for p in pkgs:
        p = p.strip()
        if not p:
            continue
        if not PKG_RE.match(p):
            print(f"❌ Nom de paquet invalide ignoré : {p}", flush=True)
            continue
        out.append(p)
    return out

def run(cmd):
    print(f"▶ {' '.join(cmd)}", flush=True)
    print("─" * 60, flush=True)
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    for line in proc.stdout:
        print(line, end="", flush=True)
    proc.wait()
    return proc.returncode

def main():
    if len(sys.argv) < 2:
        print("Usage: uninstall-helper.py <remove|purge|autoremove|purge-residual|clean|autoclean> [paquets...]")
        return 2
    action = sys.argv[1]
    args = sys.argv[2:]

    if action == "remove":
        pkgs = valid_pkgs(args)
        if not pkgs:
            print("❌ Aucun paquet valide.")
            return 1
        return run(["apt-get", "-y", "--no-install-recommends", "remove"] + pkgs)
    elif action == "purge":
        pkgs = valid_pkgs(args)
        if not pkgs:
            print("❌ Aucun paquet valide.")
            return 1
        return run(["apt-get", "-y", "--purge", "purge"] + pkgs)
    elif action == "autoremove":
        return run(["apt-get", "-y", "--purge", "autoremove"])
    elif action == "autoclean":
        return run(["apt-get", "-y", "autoclean"])
    elif action == "clean":
        return run(["apt-get", "clean"])
    elif action == "purge-residual":
        # Trouver les paquets en état rc (config-files restants) et les purger
        print("▶ Recherche des résidus (état rc)…", flush=True)
        r = subprocess.run(["dpkg-query", "-W", "-f", "${Package} ${Status}\n"], capture_output=True, text=True)
        residual = []
        for line in r.stdout.splitlines():
            if "deinstall ok config-files" in line:
                residual.append(line.split()[0])
        if not residual:
            print("✅ Aucun fichier de configuration résiduel trouvé.", flush=True)
            return 0
        print(f"▶ {len(residual)} résidu(s) trouvé(s) : {', '.join(residual[:20])}{'…' if len(residual)>20 else ''}", flush=True)
        return run(["apt-get", "-y", "--purge", "purge"] + residual)
    else:
        print(f"❌ Action inconnue : {action}")
        return 2

if __name__ == "__main__":
    sys.exit(main())
