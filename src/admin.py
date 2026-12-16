#!/usr/bin/python3 -ISB
"""Point d'entrée installé par dpkg. Exécuté via polkit."""
import os
import subprocess
import sys

if __name__ == "__main__":
    if (os.geteuid() != 0 or not sys.flags.isolated or not sys.flags.no_site
            or os.path.realpath(__file__) != "/usr/lib/paqlift/admin.py" or len(sys.argv) < 3):
        sys.exit("Exécutez l’application PaqLift installée.")
    sys.path.insert(0, "/usr/lib/paqlift")
    from transaction import ENV, ReadError, checked_command
    try:
        os.chdir("/")
        if sys.argv[1] == "clean":
            out = subprocess.check_output(
                ["/usr/bin/apt-config", "shell", "archives", "Dir::Cache::archives/d"],
                text=True, env=ENV).strip()
            if out != "archives='/var/cache/apt/archives/'":
                raise ReadError("Le répertoire du cache APT n’est pas le répertoire standard.")
        cmd, env = checked_command(sys.argv[1], sys.argv[2], sys.argv[3:])
        sys.exit(subprocess.call(cmd, env=env, stdin=subprocess.DEVNULL))
    except (ReadError, OSError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
