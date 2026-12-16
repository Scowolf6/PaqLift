"""Lecture locale et simulations. Aucune commande d'application ni élévation."""
from __future__ import annotations

import configparser
import re
import subprocess
import unicodedata
from dataclasses import dataclass, field

DPKG = "/usr/bin/dpkg-query"
MARK = "/usr/bin/apt-mark"
APT = "/usr/bin/apt-get"
FIELDS = ("binary:Package", "Architecture", "db:Status-Status", "db:Status-Want",
          "Version", "Installed-Size", "Section", "Essential", "Protected", "binary:Summary")
FMT = r"\t".join("$" + "{" + x + "}" for x in FIELDS) + r"\n"
VALID = re.compile(r"[a-z0-9][a-z0-9+.-]+(?::[a-z0-9][a-z0-9-]*)?")
OPERATIONS = re.compile(r"^(Remv|Purg|Inst|Conf)[ \t]+(\S+)", re.M)
GROUPS = ("Applications", "Tous les paquets", "Volumineux", "Manuels",
          "Bibliothèques", "Système", "Dépendances", "Configurations")


class ReadError(RuntimeError):
    """Un résultat incomplet ne vaut jamais un inventaire vide."""


def run(cmd):
    if not (cmd in ([DPKG, "-W", "-f", FMT], [DPKG, "-S", "/usr/share/applications/*.desktop"],
                    [MARK, "showmanual"], [APT, "-s", "autoremove", "--purge"])
            or (len(cmd) > 4 and cmd[:2] == [APT, "-s"] and cmd[2] in ("remove", "purge")
                and cmd[3] == "--" and all(VALID.fullmatch(k) for k in cmd[4:]))):
        raise ReadError("Commande indisponible en lecture seule.")
    try:
        if cmd[0] == APT:
            cmd = [APT, "-s", "-o", "APT::Get::Show-User-Simulation-Note=false", *cmd[2:]]
        result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                                errors="replace", timeout=50, stdin=subprocess.DEVNULL,
                                env={"PATH": "/usr/bin:/bin", "LC_ALL": "C.UTF-8"})
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ReadError(str(exc)) from exc
    if result.returncode:
        raise ReadError(result.stderr.strip() or result.stdout.strip() or "Lecture impossible.")
    return result.stdout, result.stderr.strip()


def fold(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s.casefold())
                   if not unicodedata.combining(c))


def size(kib):
    if kib is None:
        return "Inconnue"
    for unit in ("Kio", "Mio", "Gio", "Tio"):
        if kib < 1024 or unit == "Tio":
            return (f"{kib:.0f}" if kib >= 100 or kib == int(kib) else f"{kib:.1f}").replace(".", ",") + " " + unit
        kib /= 1024


@dataclass
class Package:
    key: str
    version: str
    kib: int | None
    section: str
    summary: str
    arch: str = "amd64"
    app: str = ""
    icon: str = ""
    manual: bool | None = None
    residual: bool = False
    protected: bool = False
    held: bool = False
    orphan: bool = False

    @property
    def name(self):
        return self.app or self.key

    @property
    def base(self):
        return self.key.partition(":")[0]

    @property
    def flag(self):
        if self.residual:
            return "Configuration restante"
        if self.manual is None:
            return "Marque inconnue"
        return "Manuel" if self.manual else "Automatique"

    @property
    def safeguard(self):
        # Même un paquet non essentiel au sens de dpkg peut enlever le bureau.
        if self.protected or self.held:
            return True
        return self.base in {"apt", "dpkg", "sudo", "polkitd", "pkexec", "systemd",
                             "ubuntu-desktop", "ubuntu-desktop-minimal", "ubuntu-minimal",
                             "gnome-shell", "gdm3", "sddm", "lightdm", "plasma-desktop",
                             "kubuntu-desktop", "xubuntu-desktop", "lubuntu-desktop",
                             "uninstallpro", "ubuntu-session", "python3", "grub-common"} or (
            not self.residual and self.base.startswith(("linux-image-", "linux-modules-", "grub-")))

    @property
    def reason(self):
        if self.residual:
            return "Le logiciel a déjà été retiré. dpkg signale des fichiers de configuration système restants."
        if self.protected:
            return "dpkg classe ce paquet comme essentiel ou protégé. Son retrait peut empêcher le système de fonctionner."
        if self.held:
            return "Ce paquet est bloqué à sa version actuelle. Conservez-le tant que vous ignorez la raison du blocage."
        if self.safeguard:
            return "PaqLift protège ce composant du système ou de la session graphique."
        if self.orphan:
            return "APT le propose au nettoyage automatique. Vérifiez que vous ne l’utilisez plus avant toute décision."
        if self.manual is True:
            return "APT le marque comme manuel. Il peut aussi avoir été préinstallé par Ubuntu."
        if self.manual is False:
            return "APT le marque comme automatique. Un autre logiciel a pu l’installer comme dépendance."
        return "APT n’a pas fourni sa marque d’installation."

    def matches(self, group):
        if self.residual:
            return group == 7
        sec = self.section.split("/")[-1]
        return (bool(self.app), True, (self.kib or 0) >= 51200, self.manual is True,
                "lib" in sec, self.protected or sec in {"admin", "base", "system", "kernel"},
                self.orphan, False)[group]


@dataclass
class Catalogue:
    entries: dict
    demo: bool = False
    warnings: list = field(default_factory=list)
    orphans_known: bool = True
    marks_known: bool = True

    def __post_init__(self):
        self.alias = {}
        self.search = {}
        for p in self.entries.values():
            for k in (p.key, p.base + ":" + p.arch):
                self.alias[k] = p.key
            self.search[p.key] = fold(" ".join((p.key, p.app, p.summary, p.arch)))
        # Ne jamais confondre i386 et amd64 dans une installation multiarchitecture.
        by_base = {}
        for p in self.entries.values():
            by_base.setdefault(p.base, []).append(p.key)
        for name, keys in by_base.items():
            if len(keys) == 1:
                self.alias.setdefault(name, keys[0])

    def resolve(self, name):
        return self.alias.get(name, name)

    def filter(self, group, query="", sort=0):
        words = fold(query).split()
        rows = [p for p in self.entries.values() if p.matches(group)
                and all(w in self.search[p.key] for w in words)]
        order = (lambda p: fold(p.name), lambda p: -(p.kib or 0), lambda p: p.key)[sort]
        return sorted(rows, key=order)


def parse_inventory(text):
    table = {}
    for line in text.splitlines():
        pieces = line.split("\t", len(FIELDS) - 1)
        if len(pieces) != len(FIELDS):
            raise ReadError("Le format des données de dpkg est incomplet.")
        key, arch, state, want, ver, kb, sec, essential, protected, summary = pieces
        if state not in ("installed", "config-files"):
            continue
        residual = state == "config-files"
        if not VALID.fullmatch(key):
            raise ReadError("Identifiant de paquet inattendu.")
        table[key] = Package(key, ver, int(kb) if kb.isdigit() and not residual else None,
                             sec, summary, arch, residual=residual, held=want == "hold",
                             protected="yes" in (essential, protected))
    if not table:
        raise ReadError("Aucun inventaire dpkg lisible. Vérifiez la disponibilité de dpkg ou choisissez la démonstration.")
    return table


def attach_apps(data, owners):
    for line in owners.splitlines():
        owner, sep, path = line.rpartition(": ")
        if not sep or not path.startswith("/usr/share/applications/") or not path.endswith(".desktop"):
            continue
        try:
            parser = configparser.ConfigParser(interpolation=None, strict=False)
            parser.read(path, encoding="utf-8")
            d = parser["Desktop Entry"]
            if (d.get("Type") != "Application" or d.getboolean("Hidden", fallback=False)
                    or d.getboolean("NoDisplay", fallback=False)):
                continue
            for name in owner.split(", "):
                p = data.entries.get(data.resolve(name))
                if p and not p.residual and not p.app:
                    p.app = d.get("Name[fr]") or d.get("Name") or ""
                    p.icon = d.get("Icon") or ""
                    data.search[p.key] += " " + fold(p.app)
        except (configparser.Error, ValueError, OSError, KeyError):
            continue


def scan(reader=run):
    text, warn = reader([DPKG, "-W", "-f", FMT])
    data = Catalogue(parse_inventory(text))
    if warn:
        data.warnings.append(warn)
    try:
        text, warning = reader([MARK, "showmanual"])
        if warning:
            data.warnings.append(warning)
        manual = {data.resolve(name) for name in text.splitlines()}
        for p in data.entries.values():
            if not p.residual:
                p.manual = p.key in manual
    except ReadError as exc:
        data.marks_known = False
        data.warnings.append("Marques APT indisponibles. " + str(exc))
    try:
        text, warning = reader([DPKG, "-S", "/usr/share/applications/*.desktop"])
        attach_apps(data, text)
        if warning:
            data.warnings.append(warning)
    except ReadError as exc:
        data.warnings.append("Raccourcis indisponibles. " + str(exc))
    try:
        text, warning = reader([APT, "-s", "autoremove", "--purge"])
        if warning:
            data.warnings.append(warning)
        for op, name in OPERATIONS.findall(text):
            if op not in ("Purg", "Remv"):
                continue
            p = data.entries.get(data.resolve(name))
            if p is None:
                raise ReadError("Paquet de nettoyage non identifié. " + name)
            if not p.residual:
                p.orphan = True
    except ReadError as exc:
        for p in data.entries.values():
            p.orphan = False
        data.orphans_known = False
        data.warnings.append("Dépendances inutiles non évaluées. " + str(exc))
    return data


@dataclass
class Plan:
    requested: list
    changes: list
    extra: list
    total: int | None
    caution: list
    raw: str


def simulate(data, keys, purge=False, reader=run):
    keys = list(dict.fromkeys(keys))
    if len(keys) > 512:
        raise ReadError("Sélectionnez au maximum 512 paquets par opération.")
    if not keys or not all(VALID.fullmatch(k) and k in data.entries for k in keys):
        raise ReadError("La sélection est vide ou contient un paquet inconnu.")
    if any(k.endswith(("+", "-")) for k in keys):
        raise ReadError("Nom ambigu pour APT (suffixe + ou −). Opération refusée.")
    remaining = [k for k in keys if data.entries[k].residual]
    if remaining and (len(remaining) != len(keys) or not purge):
        raise ReadError("Simulez séparément la purge des configurations restantes.")
    if data.demo:
        demo_keys = keys[:]
        for parent, children in EXAMPLES.items():
            if parent in keys:
                demo_keys.extend(k for k in children if k not in demo_keys)
        raw = "\n".join(("Purg " if purge else "Remv ") + k + " [" + data.entries[k].version + "]"
                        for k in demo_keys)
        raw = "Données fictives pour découvrir l’interface.\n\n" + raw
        warning = ""
    else:
        raw, warning = reader([APT, "-s", "purge" if purge else "remove", "--", *keys])
    changes = [(op, data.resolve(name)) for op, name in OPERATIONS.findall(raw)]
    removed = list(dict.fromkeys(name for op, name in changes if op in ("Remv", "Purg")))
    extra = [k for k in removed if k not in keys]
    caution = [warning] if warning else []
    if any(op in ("Inst", "Conf") for op, _ in changes):
        caution.append("APT prévoit aussi des installations ou des configurations.")
    if set(keys) - set(removed):
        caution.append("Le plan ne confirme pas le retrait de toute la sélection.")
    if any(data.entries.get(k) is None for k in removed):
        caution.append("Certains paquets ne figurent pas dans l’inventaire. Actualisez la liste.")
    if any(op in ("Remv", "Purg") and op != ("Purg" if purge else "Remv") for op, _ in changes):
        caution.append("APT prévoit un type de retrait différent de celui demandé.")
    if remaining and extra:
        caution.append("Cette purge de configurations aurait des effets sur d’autres paquets.")
    protected = [k for k in removed if k in data.entries and data.entries[k].safeguard]
    if protected:
        caution.append("Paquets protégés ou bloqués à conserver — " + ", ".join(protected))
    amounts = [data.entries[k].kib if k in data.entries else None for k in removed]
    total = sum(amounts) if amounts and None not in amounts else None
    return Plan(keys, changes, extra, total, caution, raw + ("\n\n" + warning if warning else ""))


# Relations strictement illustratives. Elles ne sont jamais consultées en mode PC.
EXAMPLES = {
    "blender": ["atelier-rendu", "atelier-modeles"],
    "libatelier3d": ["blender", "atelier-rendu", "atelier-modeles"],
    "gimp": ["atelier-photos"],
}


def demo_catalogue():
    rows = [
        ("blender", "Blender", "4.2.1", 374, "graphics", "Créez des modèles, des animations et des rendus en 3D.", "blender"),
        ("gimp", "GIMP", "3.0.2", 118, "graphics", "Retouche photo et création d’images.", "gimp"),
        ("inkscape", "Inkscape", "1.4", 142, "graphics", "Éditeur de dessins vectoriels.", "org.inkscape.Inkscape"),
        ("kdenlive", "Kdenlive", "24.12", 93, "video", "Montage et mixage de séquences vidéo.", "kdenlive"),
        ("libreoffice-writer", "LibreOffice Writer", "24.2.7", 74, "editors", "Traitement de texte et mise en page.", "libreoffice-writer"),
        ("clementine", "Clementine", "1.4", 12, "sound", "Bibliothèque et lecteur de musique.", "clementine"),
        ("qbittorrent", "qBittorrent", "4.6.5", 6, "net", "Client de partage de fichiers BitTorrent.", "qbittorrent"),
        ("vlc", "VLC", "3.0.20", 39, "video", "Lecteur de fichiers multimédias.", "vlc"),
    ]
    table = {k: Package(k, ver, mb * 1024, sec, summary, app=title, icon=icon, manual=True)
             for k, title, ver, mb, sec, summary, icon in rows}
    for key, sec, mb, summary in [
        ("atelier-rendu", "graphics", 21, "Extension fictive de rendu pour Blender."),
        ("atelier-modeles", "graphics", 16, "Collection fictive de modèles 3D pour Blender."),
        ("atelier-photos", "graphics", 25, "Module fictif de traitement photo pour GIMP."),
        ("libatelier3d", "libs", 51, "Bibliothèque fictive partagée par des outils de création 3D."),
        ("libarchive-exemple", "libs", 4, "Bibliothèque de démonstration devenue inutile."),
        ("libaudio-exemple", "libs", 17, "Ancienne bibliothèque de lecture audio."),
        ("base-exemple", "admin", 7, "Composant système essentiel de démonstration."),
        ("outil-exemple", "utils", 0, "Ancien outil supprimé."),
    ]:
        table[key] = Package(key, "1.0", 1024 * mb if mb else None, sec, summary,
                             manual=False, protected=sec == "admin", residual=not mb,
                             orphan=key in ("libarchive-exemple", "libaudio-exemple"))
    return Catalogue(table, demo=True)
