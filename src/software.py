"""Offres par logiciel. Les commandes sont reconstruites à partir de l'inventaire courant."""
from __future__ import annotations

from dataclasses import dataclass
import os
import re
import subprocess

from catalogue import APT, DPKG, FMT, VALID, Catalogue, parse_inventory, ReadError
from lang import t
import market
from transaction import digest, ENV, GATE
from updates import OPTIONS

INSTALL = re.compile(r"^Inst (\S+) \[([^\]]+)\] \(([^\s)]+)",re.M)
VERSION = re.compile(r"[0-9a-zA-Z.+:~-]{1,240}")
REVISION = re.compile(r"[1-9][0-9]{0,11}")
COMMIT = re.compile(r"[0-9a-f]{64}")


@dataclass(frozen=True)
class Offer:
    app: market.App
    target: str
    revision: str = ""
    architecture: str = ""

    @property
    def stamp(self):
        return digest(["upgrade",self.app.stamp,self.target,self.revision,self.architecture])


def changed():
    return ReadError(t("Offre modifiée, protégée ou non prise en charge. Actualisez la liste.",
                       "Changed, protected or unsupported update. Refresh the list."))


def apt_key(key):
    return VALID.fullmatch(key) and not key.split(":")[0].endswith(("-","+"))


def apt_candidates(data, report):
    for key, old, new in INSTALL.findall(report):
        row = data.entries.get(data.resolve(key))
        if (row and not row.residual and not row.safeguard and apt_key(row.key)
                and row.version == old and VERSION.fullmatch(new) and new != old):
            yield Offer(market.App("apt",row.key,row.name,old),new,architecture=row.arch)


def apt_plan(key, runner=market.invoke):
    # Les deux processus relisent dpkg et refont la simulation. Le client ne transmet pas la version à installer.
    if not apt_key(key):
        raise changed()
    data = Catalogue(parse_inventory(runner([DPKG, "-W", "-f", FMT, "--", key])))
    if set(data.entries)!={key} or data.entries[key].safeguard or data.entries[key].residual:
        raise changed()
    args = [*OPTIONS, "install", "--", key]
    report = runner([APT, "-s", "-o", "APT::Get::Show-User-Simulation-Note=false", *args])
    ops = [line for line in report.splitlines() if line.startswith(("Inst ","Remv ","Purg ","Conf "))]
    offers = list(apt_candidates(data,report))
    if (len(offers)!=1 or len(ops)!=2 or not ops[0].startswith("Inst ")
            or not ops[1].startswith("Conf ") or len(ops[1].split())<3
            or ops[1].split()[1]!=ops[0].split()[1]
            or data.resolve(ops[1].split()[1]) != key):
        raise ReadError(t("Cette opération modifierait d’autres paquets ou le plan est incomplet. Utilisez le gestionnaire système.",
                          "This operation would change other packages or the plan is incomplete. Use the system updater."))
    offer = offers[0]
    if ops[1].split()[2].lstrip("(").rstrip(")") != offer.target:
        raise changed()
    if subprocess.run(["/usr/bin/dpkg","--compare-versions",offer.target,"gt",offer.app.version],
                      timeout=5,env=ENV,capture_output=True).returncode:
        raise changed()
    signature = digest([offer.stamp,ops])
    cmd = [APT,"-y",*args[:-1],key+"="+offer.target]
    return offer, signature, report, cmd


def snap_candidates(installed, report):
    known = {app.key:app for app in installed if not app.protected and app.kind=="snap"}
    for line in report.splitlines():
        parts = line.split()
        if len(parts)<3:
            continue
        name,version,rev = parts[:3]
        app = known.get(name)
        if (app and market.SNAP_ID.fullmatch(name) and REVISION.fullmatch(rev)
                and len(version)<=240 and version.isprintable()
                and app.version.rsplit(" · ",1)[-1]!=rev):
            yield Offer(app,version+" · "+rev,rev)


def snap_scan():
    return list(snap_candidates(market.list_snaps(),
                market.invoke([market.SNAP,"refresh","--list"],user=os.geteuid()!=0)))


def flat_candidates(installed, scope, report):
    if scope not in market.SCOPES:
        raise changed()
    known = {app.key:app for app in installed if not app.protected and app.kind=="flatpak" and app.scope==scope}
    for line in report.splitlines():
        parts = [field.strip() for field in line.split("\t")]
        if len(parts)!=6:
            continue
        appid, arch, branch, version, origin, commit = parts
        app = known.get("/".join((appid,arch,branch)))
        if (app and market.FLAT_ID.fullmatch(appid) and all(market.PART.fullmatch(p) for p in (arch,branch,origin))
                and origin==app.origin and re.fullmatch(r"[0-9a-f]{6,64}",commit)
                and len(version)<=240 and version.isprintable()):
            yield Offer(app,(version+" · " if version else "")+commit[:10],commit)


def flat_scan(scope):
    installed = market.list_flatpaks(scope)
    if not installed:
        return []
    raw = market.invoke([market.FLAT,"remote-ls","--app","--updates","--"+scope,
                         "--columns=application,arch,branch,version,origin,commit"],user=True)
    return list(flat_candidates(installed,scope,raw))


def flat_command(offer):
    app = offer.app
    if app.scope not in market.SCOPES or offer not in flat_scan(app.scope):
        raise changed()
    ref = "app/"+app.key
    commit = market.invoke([market.FLAT,"remote-info","--"+app.scope,"--show-commit",
                            app.origin,ref],user=True).strip()
    if not COMMIT.fullmatch(commit) or not commit.startswith(offer.revision):
        raise changed()
    return [market.FLAT,"update","--app","--"+app.scope,"--no-related","--no-deps",
            "--noninteractive","--assumeyes","--commit="+commit,ref]


def scan(data):
    offers, notes = [], []
    def collect(name, callback):
        try:
            offers.extend(callback())
        except (ReadError,OSError,ValueError,subprocess.SubprocessError) as error:
            notes.append(name+" · "+str(error)[:175])
    collect("APT", lambda:apt_candidates(data,market.invoke(
            [APT,"-s","--no-remove","--no-install-recommends","upgrade"])))
    if os.access(market.SNAP,os.X_OK):
        collect("Snap",snap_scan)
    if os.access(market.FLAT,os.X_OK):
        for scope in market.SCOPES:
            collect("Flatpak · "+scope,lambda:flat_scan(scope))
    return sorted(offers,key=lambda o:o.app.title.casefold()),notes


def prepare(offer):
    app = offer.app
    if app.kind=="apt":
        current,stamp,report,_ = apt_plan(app.key)
        if offer.stamp!=current.stamp:
            raise changed()
        return stamp,report
    if app.kind=="snap" and offer in snap_scan():
        return offer.stamp,app.origin+" · "+app.key
    if app.kind=="flatpak":
        cmd = flat_command(offer)
        return digest(cmd),app.origin+" · "+app.key+"\n"+cmd[-2]
    raise changed()


def activate(offer, stamp, locked):
    from transaction import apply
    if locked:
        raise ReadError("Read only")
    if offer.app.kind=="flatpak":
        cmd = flat_command(offer)
        if digest(cmd)!=stamp:
            raise changed()
        return market.invoke(cmd,change=True,user=True)
    if offer.app.kind not in ("apt","snap"):
        raise changed()
    return apply("upgrade-"+offer.app.kind,stamp,[offer.app.key],read_only=locked)


def checked_command(action, stamp, args):
    if len(args)!=1:
        raise changed()
    key = args[0]
    if action=="upgrade-apt":
        offer, fresh, _, cmd = apt_plan(key)
        if fresh==stamp:
            expected = digest([offer.app.base,offer.app.version,offer.architecture,offer.target])
            cmd[1:1] = ["-o","DPkg::Pre-Install-Pkgs::="+GATE,
                        "-o","DPkg::Tools::options::"+GATE+"::Version=3"]
            return cmd, {"PAQLIFT_SOFTWARE":expected}
    if action=="upgrade-snap" and market.SNAP_ID.fullmatch(key):
        for offer in snap_scan():
            if offer.app.key==key and offer.stamp==stamp:
                return [market.SNAP,"refresh",key,"--revision="+offer.revision], {}
    raise changed()
