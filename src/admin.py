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
        action, stamp, args = sys.argv[1], sys.argv[2], sys.argv[3:]
        env = dict(ENV, DEBIAN_FRONTEND="noninteractive")
        if action == "github-update":
            from selfupdate import install
            install(stamp, args)
            sys.exit(0)
        if action in ("snap-remove", "snap-install"):
            from market import snap_command
            cmd = snap_command(action, stamp, args)
        elif action in ("upgrade-apt", "upgrade-snap"):
            from software import checked_command as upgrade_command
            cmd, extra = upgrade_command(action, stamp, args)
            env.update(extra)
        elif action == "apt-install" and len(args) == 1:
            from market import apt_install_plan
            current, _, cmd = apt_install_plan(args[0])
            if current != stamp:
                raise ReadError("Plan APT modifié. / APT plan changed.")
        elif action in ("update", "timer-on", "timer-off"):
            from updates import action as update_command
            cmd = update_command(action, stamp, args)
        else:
            cmd, env = checked_command(action, stamp, args)
        sys.exit(subprocess.call(cmd, env=env, stdin=subprocess.DEVNULL))
    except (ReadError, ValueError, OSError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
