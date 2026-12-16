"""Boîtes de dialogue et exports locaux. Aucun accès administrateur dans ce module."""
import csv
from pathlib import Path

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (QDialog, QWidget, QCheckBox, QPlainTextEdit, QComboBox,
                             QFileDialog, QListWidget, QFormLayout)

from catalogue import size
from style import LOGO, VERSION
from widgets import layout, label, button, frame, scroll, rule


def write_csv(path, rows):
    def safe(text):
        raw = str(text)
        return "'" + raw if raw.lstrip().startswith(("=", "+", "-", "@")) else raw
    with open(path, "w", encoding="utf-8-sig", newline="") as stream:
        out = csv.writer(stream, delimiter=";")
        out.writerow(("Nom", "Paquet", "Version", "Architecture", "Taille (Kio)",
                      "Section", "Marque", "Protection", "Description"))
        for p in rows:
            out.writerow(safe(t) for t in (p.name, p.key, p.version, p.arch,
                         "" if p.kib is None else p.kib, p.section, p.flag,
                         "Oui" if p.safeguard else "Non", p.summary))


class Sheet(QDialog):
    def __init__(self, parent, title, width=600, height=500):
        super().__init__(parent)
        self.setWindowTitle(title + " — PaqLift")
        self.setModal(True)
        self.resize(min(width, max(330, parent.width()-24)), min(height, max(340, parent.height()-16)))
        outer = layout(self, margin=15, spacing=10)
        card = frame("sheet")
        self.body = layout(card, margin=(21, 19, 21, 19), spacing=13)
        self.body.setAlignment(Qt.AlignTop)
        self.body.addWidget(label(title, "heading", wrap=True))
        outer.addWidget(scroll(card), 1)
        actions = QWidget()
        self.foot = layout(actions, True, spacing=8)
        self.foot.addStretch()
        outer.addWidget(actions)

    def add(self, text, role="muted"):
        obj = label(text, role, wrap=True)
        obj.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)
        self.body.addWidget(obj)
        return obj

    def finish(self, text="Fermer"):
        close = button(text, self.reject)
        self.foot.addWidget(close)
        close.setFocus()
        return close


class Review(Sheet):
    def __init__(self, parent, content, plan, purge, locked):
        super().__init__(parent, "Vérifier la purge" if purge else "Vérifier le retrait", 660, 655)
        self.plan = plan
        self.approvable = not (content.demo or locked or plan.caution)
        if content.demo:
            self.add("Démonstration  ·  Données fictives, aucune modification possible.", "mint")
        elif locked:
            self.add("Lecture seule  ·  Vous pouvez consulter ou enregistrer la simulation.", "tag")
        if plan.caution:
            self.add("Opération bloquée\n" + "\n".join(plan.caution), "warning")
        stripped = [(op, k) for op, k in plan.changes if op in ("Purg", "Remv")]
        info = str(len(stripped)) + (" paquet à retirer" if len(stripped) == 1 else " paquets à retirer")
        if plan.total is not None:
            info += "    •    " + size(plan.total) + " installés"
        self.add(info, "strong")
        self.add("La purge retire aussi les configurations système gérées par dpkg. Les données "
                 "personnelles peuvent rester sur le disque." if purge else
                 "APT conservera les configurations système enregistrées par dpkg. "
                 "La taille indiquée peut différer de l’espace récupéré.")
        if plan.extra:
            self.add("APT retirera aussi un autre paquet. Il figure en tête de liste." if len(plan.extra) == 1
                     else f"APT retirera aussi {len(plan.extra)} autres paquets. Ils figurent en tête de liste.", "warning")
        changes = QListWidget()
        changes.setAccessibleName("Modifications prévues, paquets supplémentaires en premier")
        changes.setMinimumHeight(132)
        order = sorted(plan.changes, key=lambda row: row[1] not in plan.extra)
        for op, key in order:
            flag = {"Inst":"Installation", "Conf":"Configuration"}.get(
                op, "Supplémentaire" if key in plan.extra else "Sélection")
            p = content.entries.get(key)
            changes.addItem(flag + "   ·   " + key + ("   ·   " + p.version if p else ""))
        self.body.addWidget(changes, 1)
        tools = layout(None, True)
        tools.addWidget(button("Sortie APT", lambda: message(self, "Détail de la simulation",
                               "Sortie produite pour cette sélection.", plan.raw), "link"))
        tools.addWidget(button("Enregistrer le plan", self.save, "link"))
        tools.addStretch()
        self.body.addLayout(tools)
        if self.approvable:
            self.agree = QCheckBox("J’ai vérifié la liste complète des retraits.")
            self.body.addWidget(self.agree)
        self.finish("Annuler" if self.approvable else "Fermer")
        if self.approvable:
            self.confirm = button("Autoriser la purge" if purge else "Autoriser le retrait",
                                  self.accept, "destructive")
            self.confirm.setEnabled(False)
            self.foot.addWidget(self.confirm)
            self.agree.toggled.connect(self.confirm.setEnabled)

    def save(self):
        dest, _ = QFileDialog.getSaveFileName(self, "Enregistrer le plan", "PaqLift-simulation.txt",
                                              "Texte (*.txt)")
        if dest:
            try:
                Path(dest).write_text("Simulation PaqLift\n\n" + self.plan.raw + "\n", encoding="utf-8")
            except OSError as exc:
                message(self, "Enregistrement impossible", str(exc))


class Options(Sheet):
    def __init__(self, win):
        super().__init__(win, "Accessibilité et affichage", 580, 445)
        self.add("Ces préférences s’appliquent à PaqLift sur ce compte utilisateur.")
        self.theme = QComboBox()
        for key, text in [("clair", "Clair"), ("sombre", "Sombre"), ("contraste", "Contraste élevé")]:
            self.theme.addItem(text, key)
        self.theme.setAccessibleName("Thème")
        self.theme.setCurrentIndex(max(0, self.theme.findData(win.theme)))
        self.zoom = QComboBox()
        self.zoom.setAccessibleName("Taille du texte")
        for value in win.SCALES:
            self.zoom.addItem(f"{value} %", value)
        self.zoom.setCurrentIndex(self.zoom.findData(round(win.zoom*100)))
        form = QFormLayout()
        form.setSpacing(10)
        form.addRow("Thème", self.theme)
        form.addRow("Taille du texte", self.zoom)
        self.body.addLayout(form)
        self.motion = QCheckBox("Réduire les animations")
        self.motion.setChecked(win.reduced)
        self.body.addWidget(self.motion)
        self.add("Ctrl et + agrandissent le texte. Ctrl et − le réduisent. "
                 "Ctrl et 0 rétablissent la taille d’origine.", "small")
        self.finish("Annuler")
        self.foot.addWidget(button("Appliquer", self.accept, "primary"))


def message(parent, title, text, raw=""):
    d = Sheet(parent, title, 635 if raw else 500, 468 if raw else 284)
    d.add(text)
    if raw:
        log = QPlainTextEdit()
        log.setReadOnly(True)
        log.setPlainText(raw)
        log.setAccessibleName("Détails techniques")
        log.setMinimumHeight(195)
        d.body.addWidget(log, 1)
    d.finish()
    d.exec_()


def help_dialog(win):
    d = Sheet(win, "Aide et raccourcis", 590, 620)
    line = layout(None, True)
    art = label()
    art.setPixmap(QPixmap(str(LOGO)).scaled(48, 48, Qt.KeepAspectRatio, Qt.SmoothTransformation))
    line.addWidget(art)
    line.addWidget(label("PaqLift  " + VERSION + "   ·   GPL v3", "strong"))
    line.addStretch()
    d.body.addLayout(line)
    d.add("Choisissez une ligne pour afficher sa fiche. Cochez plusieurs lignes pour simuler "
          "un retrait groupé. La liste des paquets concernés apparaît avant l’authentification.")
    d.add("Raccourcis", "strong")
    for keys, action in (("Ctrl + F", "Rechercher"), ("Flèches et Espace", "Parcourir et cocher"),
                         ("Entrée", "Afficher la fiche"), ("Ctrl + A", "Cocher les résultats"),
                         ("Échap", "Effacer la recherche ou les coches"),
                         ("Ctrl + Entrée", "Simuler la sélection"), ("Ctrl + E", "Exporter la liste"),
                         ("F5", "Actualiser"), ("Ctrl + ,", "Accessibilité"), ("F1", "Ouvrir l’aide")):
        d.add(keys + "     ·     " + action)
    d.body.addWidget(rule())
    d.add("Périmètre", "strong")
    d.add("PaqLift gère les paquets APT et dpkg. Les applications Snap, Flatpak et AppImage "
          "restent en dehors de cet inventaire. Les catégories peuvent se recouper.")
    d.add("Une marque « Manuel » ne prouve pas que vous avez personnellement installé "
          "le paquet. Un paquet préinstallé peut aussi porter cette marque.")
    d.add("Avant un retrait, lisez les effets annexes et sauvegardez vos données. "
          "Une simulation ne constitue pas un point de restauration.")
    d.finish()
    d.exec_()


def clean_dialog(win, state):
    d = Sheet(win, "Cache APT", 565, 430)
    d.add(f"{state.count} archive(s)  ·  {size(state.kib)}", "strong")
    d.add("APT videra son cache de téléchargements, y compris les fichiers partiels. "
          "Les logiciels installés seront conservés. Une réinstallation pourra nécessiter "
          "un nouveau téléchargement.")
    d.add("L’estimation couvre les archives .deb complètes de /var/cache/apt/archives.", "small")
    if win.locked:
        d.add("Aperçu uniquement en démonstration ou en lecture seule.", "mint")
    d.finish()
    if state.count and not win.locked:
        d.foot.addWidget(button("Vider le cache", d.accept, "destructive"))
    return d.exec_() == QDialog.Accepted and not win.locked and state.count > 0
