"""Lecture locale et simulations. Aucune commande d'application ni élévation."""
from __future__ import annotations

from typing import TYPE_CHECKING
from lang import t
from datetime import datetime, timedelta
from chronology import ordering
import configparser
import re
import subprocess
import unicodedata
from dataclasses import dataclass, field

if TYPE_CHECKING:
    from localapps import LocalSource
    from sources import Source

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
        raise ReadError(t("Commande indisponible en lecture seule.", "Command unavailable in read-only mode."))
    try:
        if cmd[0] == APT:
            cmd = [APT, "-s", "-o", "APT::Get::Show-User-Simulation-Note=false", *cmd[2:]]
        result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                                errors="replace", timeout=50, stdin=subprocess.DEVNULL,
                                env={"PATH": "/usr/bin:/bin", "LC_ALL": "C.UTF-8"})
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ReadError(str(exc)) from exc
    if result.returncode:
        raise ReadError(result.stderr.strip() or result.stdout.strip() or t("Lecture impossible.", "Unable to read."))
    return result.stdout, result.stderr.strip()


def fold(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s.casefold())
                   if not unicodedata.combining(c))


def size(kib):
    if kib is None:
        return t("Inconnue", "Unknown")
    for unit in (t("Kio", "KiB"), t("Mio", "MiB"), t("Gio", "GiB"), t("Tio", "TiB")):
        if kib < 1024 or unit == t("Tio", "TiB"):
            return (f"{kib:.0f}" if kib >= 100 or kib == int(kib) else f"{kib:.1f}").replace(".", t(",", ".")) + " " + unit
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
    installed: datetime | None = None
    estimated: bool = False
    local: LocalSource | Source | None = None

    @property
    def name(self):
        return self.app or self.key

    @property
    def base(self):
        return self.key.partition(":")[0]

    @property
    def channel(self):
        return getattr(self.local, "kind", "local" if self.local else "apt")

    @property
    def origin(self):
        return getattr(self.local, "provider", t("Locale", "Local") if self.local else "APT")

    @property
    def flag(self):
        if self.local:
            return self.origin
        if self.residual:
            return t("Configuration restante", "Residual configuration")
        if self.manual is None:
            return t("Marque inconnue", "Mark unavailable")
        return t("Manuel", "Manual") if self.manual else t("Automatique", "Automatic")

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
        if self.local:
            if self.channel in ("snap", "flatpak"):
                if self.safeguard:
                    return t("Composant protégé. Retrait indisponible.", "Protected component. Removal unavailable.")
                return t("Vérifiez la source et la version avant de confirmer le retrait.",
                         "Check the source and version before confirming removal.")
            if self.channel in ("appimage","tool") and self.local.payload.kind in ("Local","AppImage"):
                return t("Seul le fichier sélectionné pourra être mis à la corbeille après confirmation.",
                         "Only the selected file can be moved to the trash after confirmation.")
            if self.channel != "local":
                return t("Inventaire en lecture seule. Utilisez le gestionnaire d’origine pour modifier cet élément.",
                         "Read-only inventory. Use its original package manager to make changes.")
            if self.local.installation:
                return t("Reçu d’installation trouvé. Examinez les fichiers avant le retrait. Votre profil sera conservé.",
                         "Install receipt found. Review files before removal. Your profile will be kept.")
            return t("Lanceur personnel. Consultez les fichiers du projet pour connaître la procédure de retrait.",
                     "Personal launcher. Check the project files for uninstall instructions.")
        if self.residual:
            return t("Le logiciel a déjà été retiré. dpkg signale des fichiers de configuration système restants.", "This package was removed. dpkg still reports system configuration files.")
        if self.protected:
            return t("dpkg classe ce paquet comme essentiel ou protégé. Son retrait peut empêcher le système de fonctionner.", "dpkg marks this package as essential or protected. Removing it may break the system.")
        if self.held:
            return t("Ce paquet est bloqué à sa version actuelle. Conservez-le tant que vous ignorez la raison du blocage.", "This package is held at its current version. Check why before making changes.")
        if self.safeguard:
            return t("PaqLift protège ce composant du système ou de la session graphique.", "PaqLift protects this system or desktop component.")
        if self.orphan:
            return t("APT le propose au nettoyage automatique. Vérifiez que vous ne l’utilisez plus avant toute décision.", "APT suggests automatic removal. Check that you no longer need this package.")
        if self.manual is True:
            return t("APT le marque comme manuel. Il peut aussi avoir été préinstallé par Ubuntu.", "APT marks this package as manual. Ubuntu may also have preinstalled it.")
        if self.manual is False:
            return t("APT le marque comme automatique. Un autre logiciel a pu l’installer comme dépendance.", "APT marks this package as automatic. Other software may have installed it as a dependency.")
        return t("APT n’a pas fourni sa marque d’installation.", "APT did not provide an installation mark.")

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
    local_apps: dict = field(default_factory=dict)
    auxiliary: dict = field(default_factory=dict)
    duplicates: set = field(default_factory=set)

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

    def filter(self, group, query="", sort=0, source="all"):
        words = fold(query).split()
        rows = [p for p in self.entries.values() if p.matches(group)
                and all(w in self.search[p.key] for w in words)]
        # L’onglet Applications et la recherche globale incluent le menu XDG.
        # Une clé locale ne doit jamais être résolue comme nom de paquet.
        if group == 0 or (group == 1 and (words or source not in ("all","apt"))):
            rows.extend(p for p in self.local_apps.values() if all(w in self.search[p.key] for w in words))
        if (group == 1 and words) or (group in (0, 1) and source in ("python", "npm", "tool")):
            rows.extend(p for p in self.auxiliary.values() if all(w in self.search[p.key] for w in words))
        if source == "duplicates":
            rows = [p for p in rows if p.key in self.duplicates]
        elif source != "all":
            rows = [p for p in rows if p.channel == source]
        if sort == 2:
            return sorted(rows, key=lambda p: p.key)
        rows.sort(key=lambda p: (fold(p.name), p.key), reverse=sort == 6)
        if sort in (1, 3, 4, 5):
            rows.sort(key=lambda p: ordering(p, sort))
        return rows


def parse_inventory(text):
    table = {}
    for line in text.splitlines():
        pieces = line.split("\t", len(FIELDS) - 1)
        if len(pieces) != len(FIELDS):
            raise ReadError(t("Le format des données de dpkg est incomplet.", "Incomplete dpkg output."))
        key, arch, state, want, ver, kb, sec, essential, protected, summary = pieces
        if state not in ("installed", "config-files"):
            continue
        residual = state == "config-files"
        if not VALID.fullmatch(key):
            raise ReadError(t("Identifiant de paquet inattendu.", "Unexpected package identifier."))
        table[key] = Package(key, ver, int(kb) if kb.isdigit() and not residual else None,
                             sec, summary, arch, residual=residual, held=want == "hold",
                             protected="yes" in (essential, protected))
    if not table:
        raise ReadError(t("Aucun inventaire dpkg lisible. Vérifiez la disponibilité de dpkg ou choisissez la démonstration.", "No readable dpkg inventory. Check dpkg or open the demo."))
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
                    p.app = d.get(t("Name[fr]", "Name[en]")) or d.get("Name") or ""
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
        data.warnings.append(t("Marques APT indisponibles. ", "APT marks unavailable. ") + str(exc))
    try:
        text, warning = reader([DPKG, "-S", "/usr/share/applications/*.desktop"])
        attach_apps(data, text)
        if warning:
            data.warnings.append(warning)
    except ReadError as exc:
        data.warnings.append(t("Raccourcis indisponibles. ", "Shortcuts unavailable. ") + str(exc))
    try:
        text, warning = reader([APT, "-s", "autoremove", "--purge"])
        if warning:
            data.warnings.append(warning)
        for op, name in OPERATIONS.findall(text):
            if op not in ("Purg", "Remv"):
                continue
            p = data.entries.get(data.resolve(name))
            if p is None:
                raise ReadError(t("Paquet de nettoyage non identifié. ", "Unidentified cleanup item. ") + name)
            if not p.residual:
                p.orphan = True
    except ReadError as exc:
        for p in data.entries.values():
            p.orphan = False
        data.orphans_known = False
        data.warnings.append(t("Dépendances inutiles non évaluées. ", "Unused dependencies not assessed. ") + str(exc))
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
        raise ReadError(t("Sélectionnez au maximum 512 paquets par opération.", "Select up to 512 packages per operation."))
    if not keys or not all(VALID.fullmatch(k) and k in data.entries for k in keys):
        raise ReadError(t("La sélection est vide ou contient un paquet inconnu.", "The selection is empty or includes an unknown package."))
    if any(k.partition(":")[0].endswith(("+", "-")) for k in keys):
        raise ReadError(t("Nom ambigu pour APT (suffixe + ou −). Opération refusée.", "Ambiguous APT name (+ or − suffix). Operation denied."))
    remaining = [k for k in keys if data.entries[k].residual]
    if remaining and (len(remaining) != len(keys) or not purge):
        raise ReadError(t("Simulez séparément la purge des configurations restantes.", "Purge remaining settings separately."))
    if data.demo:
        demo_keys = keys[:]
        for parent, children in EXAMPLES.items():
            if parent in keys:
                demo_keys.extend(k for k in children if k not in demo_keys)
        raw = "\n".join(("Purg " if purge else "Remv ") + k + " [" + data.entries[k].version + "]"
                        for k in demo_keys)
        raw = t("Données fictives pour découvrir l’interface.\n\n", "Sample data to explore the interface.\n\n") + raw
        warning = ""
    else:
        raw, warning = reader([APT, "-s", "purge" if purge else "remove", "--", *keys])
    changes = [(op, data.resolve(name)) for op, name in OPERATIONS.findall(raw)]
    removed = list(dict.fromkeys(name for op, name in changes if op in ("Remv", "Purg")))
    extra = [k for k in removed if k not in keys]
    caution = [warning] if warning else []
    if any(op in ("Inst", "Conf") for op, _ in changes):
        caution.append(t("APT prévoit aussi des installations ou des configurations.", "APT also plans to install or configure packages."))
    if set(keys) - set(removed):
        caution.append(t("Le plan ne confirme pas le retrait de toute la sélection.", "The plan does not confirm removal of the whole selection."))
    if any(data.entries.get(k) is None for k in removed):
        caution.append(t("Certains paquets ne figurent pas dans l’inventaire. Actualisez la liste.", "Some packages are missing from the inventory. Refresh the list."))
    if any(op in ("Remv", "Purg") and op != ("Purg" if purge else "Remv") for op, _ in changes):
        caution.append(t("APT prévoit un type de retrait différent de celui demandé.", "APT plans a different type of removal."))
    if remaining and extra:
        caution.append(t("Cette purge de configurations aurait des effets sur d’autres paquets.", "Purging settings would affect other packages."))
    protected = [k for k in removed if k in data.entries and data.entries[k].safeguard]
    if protected:
        caution.append(t("Paquets protégés ou bloqués à conserver — ", "Protected or held packages to keep — ") + ", ".join(protected))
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
        ("blender", "Blender", "4.2.1", 374, "graphics", t("Créez des modèles, des animations et des rendus en 3D.", "Create 3D models, animations and renders."), "blender"),
        ("gimp", "GIMP", "3.0.2", 118, "graphics", t("Retouche photo et création d’images.", "Photo editing and image creation."), "gimp"),
        ("inkscape", "Inkscape", "1.4", 142, "graphics", t("Éditeur de dessins vectoriels.", "Vector graphics editor."), "org.inkscape.Inkscape"),
        ("kdenlive", "Kdenlive", "24.12", 93, "video", t("Montage et mixage de séquences vidéo.", "Video editing and mixing."), "kdenlive"),
        ("libreoffice-writer", "LibreOffice Writer", "24.2.7", 74, "editors", t("Traitement de texte et mise en page.", "Word processing and page layout."), "libreoffice-writer"),
        ("clementine", "Clementine", "1.4", 12, "sound", t("Bibliothèque et lecteur de musique.", "Music library and player."), "clementine"),
        ("qbittorrent", "qBittorrent", "4.6.5", 6, "net", t("Client de partage de fichiers BitTorrent.", "BitTorrent file sharing client."), "qbittorrent"),
        ("vlc", "VLC", "3.0.20", 39, "video", t("Lecteur de fichiers multimédias.", "Media player."), "vlc"),
    ]
    table = {k: Package(k, ver, mb * 1024, sec, summary, app=title, icon=icon, manual=True)
             for k, title, ver, mb, sec, summary, icon in rows}
    for key, sec, mb, summary in [
        ("atelier-rendu", "graphics", 21, t("Extension fictive de rendu pour Blender.", "Sample rendering plug-in for Blender.")),
        ("atelier-modeles", "graphics", 16, t("Collection fictive de modèles 3D pour Blender.", "Sample 3D models for Blender.")),
        ("atelier-photos", "graphics", 25, t("Module fictif de traitement photo pour GIMP.", "Sample photo processing module for GIMP.")),
        ("libatelier3d", "libs", 51, t("Bibliothèque fictive partagée par des outils de création 3D.", "Sample shared library for 3D creation tools.")),
        ("libarchive-exemple", "libs", 4, t("Bibliothèque de démonstration devenue inutile.", "Unused sample library.")),
        ("libaudio-exemple", "libs", 17, t("Ancienne bibliothèque de lecture audio.", "Old audio library.")),
        ("base-exemple", "admin", 7, t("Composant système essentiel de démonstration.", "Sample essential system component.")),
        ("outil-exemple", "utils", 0, t("Ancien outil supprimé.", "Previously removed tool.")),
    ]:
        table[key] = Package(key, "1.0", 1024 * mb if mb else None, sec, summary,
                             manual=False, protected=sec == "admin", residual=not mb,
                             orphan=key in ("libarchive-exemple", "libaudio-exemple"))
    today = datetime.now().replace(hour=9, minute=30, second=0, microsecond=0)
    for i, pkg in enumerate(table.values()):
        if not pkg.residual and i % 5 != 4:
            pkg.installed = today - timedelta(days=1 + (i * 11) % 28)
    return Catalogue(table, demo=True)
