"""Mises à jour volontaires, limitées au paquet PaqLift et aux sources APT configurées."""
import os
import re
import sys
import subprocess

if __name__ == "__main__" and sys.flags.isolated:
    sys.path.insert(0, "/usr/lib/paqlift")

from catalogue import APT, ReadError
from transaction import ENV, digest
from market import invoke
from lang import t

CTL = "/usr/bin/systemctl"
TIMER = "paqlift-update.timer"
TARGET = "uninstallpro"
OPTIONS = ["--no-remove", "--only-upgrade", "--no-install-recommends",
           "-o", "APT::Get::AllowUnauthenticated=false",
           "-o", "APT::Get::allow-downgrades=false",
           "-o", "APT::Get::allow-change-held-packages=false"]


def check(runner=invoke):
    report = runner([APT, "-s", "-o", "APT::Get::Show-User-Simulation-Note=false",
                     *OPTIONS, "install", "--", TARGET])
    return parse_plan(report)


def parse_plan(report):
    ops = [s for s in report.splitlines() if s.startswith(("Remv ", "Purg ", "Inst ", "Conf "))]
    if not ops:
        return None
    if any(x.split()[:2] not in (["Inst", TARGET], ["Conf", TARGET]) for x in ops):
        raise ReadError(t("La mise à jour modifierait d’autres paquets. Utilisez le gestionnaire système.",
                          "Other packages would change. Use the system updater."))
    matches = re.findall(r"^Inst uninstallpro \[([^\]]+)\] \(([^\s)]+)", report, re.M)
    if len(matches) != 1 or not all(re.fullmatch(r"[a-zA-Z0-9.:+~-]+", word) for word in matches[0]):
        raise ReadError(t("Plan de mise à jour non reconnu.", "Unrecognised update plan."))
    current, latest = matches[0]
    compare = subprocess.run(["/usr/bin/dpkg", "--compare-versions", latest, "gt", current],
                             timeout=5, env=ENV, capture_output=True)
    if compare.returncode != 0:
        raise ReadError(t("La version proposée doit être plus récente.", "The proposed version must be newer."))
    return current, latest, digest(ops)


def action(name, stamp, args, runner=invoke):
    if args:
        raise ReadError("Invalid arguments")
    if name in ("timer-on", "timer-off") and digest([name, TIMER]) == stamp:
        return [CTL, "enable" if name == "timer-on" else "disable", "--now", TIMER]
    if name == "update":
        plan = check(runner)
        if plan and stamp == plan[2]:
            return [APT, "-y", *OPTIONS, "install", "--", TARGET+"="+plan[1]]
    raise ReadError(t("La mise à jour a changé. Relancez la recherche.", "Update changed. Check again."))


def timer_state():
    if not os.path.isdir("/run/systemd/system"):
        return None
    try:
        state = subprocess.run([CTL, "is-enabled", TIMER], env=ENV, timeout=5,
                              capture_output=True, text=True).stdout.strip()
        return {"enabled":True, "disabled":False}.get(state)
    except (OSError, subprocess.SubprocessError):
        return None


if __name__ == "__main__":
    if (os.geteuid() != 0 or not sys.flags.isolated or not sys.flags.no_site or
            os.path.realpath(__file__) != "/usr/lib/paqlift/updates.py"):
        sys.exit("Installed service only")
    proposal = check()
    if proposal:
        cmd = action("update", proposal[2], [])
        os.execve(APT, cmd, dict(ENV, DEBIAN_FRONTEND="noninteractive"))
