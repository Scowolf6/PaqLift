"""Boîtes de dialogue et exports locaux. Aucun accès administrateur dans ce module."""
import csv
from pathlib import Path

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (QDialog, QWidget, QCheckBox, QPlainTextEdit, QComboBox,
                             QFileDialog, QListWidget, QFormLayout)

from catalogue import size
import lang
from lang import t
from style import LOGO, VERSION
from widgets import layout, label, button, frame, scroll, rule


def write_csv(path, rows):
    def safe(text):
        raw = str(text)
        return "'" + raw if raw.lstrip().startswith(("=", "+", "-", "@")) else raw
    with open(path, "w", encoding="utf-8-sig", newline="") as stream:
        out = csv.writer(stream, delimiter=";")
        out.writerow((t("Nom", "Name"), t("Paquet", "Package"), "Version", "Architecture", t("Taille (Kio)", "Size (KiB)"),
                      "Section", t("Marque", "APT mark"), "Protection", "Source", "Description"))
        for p in rows:
            out.writerow(safe(t) for t in (p.name, p.key, p.version, p.arch,
                         "" if p.kib is None else p.kib, p.section, p.flag,
                         t("Oui", "Yes") if p.safeguard else t("Non", "No"), p.origin, p.summary))


class Sheet(QDialog):
    def __init__(self, parent, title, width=600, height=500):
        super().__init__(parent)
        self.setWindowTitle(title + " — PaqLift")
        self.setModal(True)
        self.resize(min(width, max(330, parent.width()-24)), min(height, max(340, parent.height()-16)))
        outer = layout(self, margin=12 if self.width() < 490 else 15, spacing=10)
        card = frame("sheet")
        self.body = layout(card, margin=(21, 19, 21, 19), spacing=13)
        self.body.setAlignment(Qt.AlignTop)
        self.body.addWidget(label(title, "heading", wrap=True))
        outer.addWidget(scroll(card), 1)
        actions = QWidget()
        self.foot = layout(actions, True, spacing=8)
        self.foot.addStretch()
        outer.addWidget(actions)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "foot"):
            need = sum(self.foot.itemAt(i).widget().sizeHint().width()+12 for i in range(self.foot.count())
                       if self.foot.itemAt(i).widget())
            self.foot.setDirection(self.foot.TopToBottom if self.width() < need+32 else self.foot.LeftToRight)

    def add(self, text, role="muted"):
        obj = label(text, role, wrap=True)
        obj.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)
        self.body.addWidget(obj)
        return obj

    def finish(self, text=None):
        close = button(text or t("Fermer", "Close"), self.reject)
        self.foot.addWidget(close)
        close.setFocus()
        return close


class Review(Sheet):
    def __init__(self, parent, content, plan, purge, locked):
        super().__init__(parent, t("Vérifier la purge", "Review purge") if purge else t("Vérifier le retrait", "Review removal"), 660, 655)
        self.plan = plan
        self.approvable = not (content.demo or locked or plan.caution)
        if content.demo:
            self.add(t("Démonstration  ·  Données fictives, aucune modification possible.", "Demo  ·  Sample data, changes disabled."), "mint")
        elif locked:
            self.add(t("Lecture seule  ·  Vous pouvez consulter ou enregistrer la simulation.", "Read only  ·  You can review or save this preview."), "tag")
        if plan.caution:
            self.add(t("Opération bloquée\n", "Operation blocked\n") + "\n".join(plan.caution), "warning")
        stripped = [(op, k) for op, k in plan.changes if op in ("Purg", "Remv")]
        info = str(len(stripped)) + (t(" paquet à retirer", " package to remove") if len(stripped) == 1 else t(" paquets à retirer", " packages to remove"))
        if plan.total is not None:
            if not plan.caution and plan.total and all(op in ("Purg","Remv") for op, _ in plan.changes):
                info += t("\nEspace récupérable estimé", "\nEstimated reclaimable space") + "  ≈  " + size(plan.total)
            else:
                info += "    •    " + size(plan.total) + t(" installés", " installed")
        self.add(info, "strong")
        self.add(t("La purge retire aussi les configurations système gérées par dpkg. Les données "
                 "personnelles peuvent rester sur le disque.", "Purging also removes system settings managed by dpkg. Personal data may remain on disk.") if purge else
                 t("APT conservera les configurations système enregistrées par dpkg. "
                 "La taille indiquée peut différer de l’espace récupéré.", "APT will keep system configuration files registered by dpkg. The actual space freed may differ."))
        if plan.extra:
            self.add(t("APT retirera aussi un autre paquet. Il figure en tête de liste.", "APT will also remove one other package. It is listed first.") if len(plan.extra) == 1
                     else t(f"APT retirera aussi {len(plan.extra)} autres paquets. Ils figurent en tête de liste.", f"APT will also remove {len(plan.extra)} other packages. They are listed first."), "warning")
        changes = QListWidget()
        changes.setAccessibleName(t("Modifications prévues, paquets supplémentaires en premier", "Planned changes, additional packages first"))
        changes.setMinimumHeight(132)
        order = sorted(plan.changes, key=lambda row: row[1] not in plan.extra)
        for op, key in order:
            flag = {"Inst":"Installation", "Conf":"Configuration"}.get(
                op, t("Supplémentaire", "Additional") if key in plan.extra else t("Sélection", "Selection"))
            p = content.entries.get(key)
            changes.addItem(flag + "   ·   " + key + ("   ·   " + p.version if p else ""))
        self.body.addWidget(changes, 1)
        tools = layout(None, self.width() > 360*getattr(parent, "zoom", 1))
        tools.addWidget(button(t("Sortie APT", "APT output"), lambda: message(self, t("Détail de la simulation", "Preview details"),
                               t("Sortie produite pour cette sélection.", "Output for this selection."), plan.raw), "link"))
        tools.addWidget(button(t("Enregistrer le plan", "Save plan"), self.save, "link"))
        tools.addStretch()
        self.body.addLayout(tools)
        if self.approvable:
            self.agree = QCheckBox(t("J’ai vérifié la liste complète des retraits.", "I have reviewed the full removal list."))
            self.body.addWidget(self.agree)
        self.finish(t("Annuler", "Cancel") if self.approvable else t("Fermer", "Close"))
        if self.approvable:
            self.confirm = button(t("Autoriser la purge", "Authorise purge") if purge else t("Autoriser le retrait", "Authorise removal"),
                                  self.accept, "destructive")
            self.confirm.setEnabled(False)
            self.foot.addWidget(self.confirm)
            self.agree.toggled.connect(self.confirm.setEnabled)

    def save(self):
        dest, _ = QFileDialog.getSaveFileName(self, t("Enregistrer le plan", "Save plan"), "PaqLift-simulation.txt",
                                              t("Texte (*.txt)", "Text (*.txt)"))
        if dest:
            try:
                Path(dest).write_text(t("Simulation PaqLift\n\n", "PaqLift simulation\n\n") + self.plan.raw + "\n", encoding="utf-8")
            except OSError as exc:
                message(self, t("Enregistrement impossible", "Could not save"), str(exc))


class Options(Sheet):
    def __init__(self, win):
        super().__init__(win, t("Accessibilité et affichage", "Accessibility and display"), 615, 510)
        self.add(t("Ces préférences s’appliquent à PaqLift sur ce compte utilisateur.", "These preferences apply to PaqLift for your user account."))
        self.theme = QComboBox()
        for key, text in [("clair", t("Clair", "Light")), ("sombre", t("Sombre", "Dark")), ("contraste", t("Contraste élevé", "High contrast"))]:
            self.theme.addItem(text, key)
        self.theme.setAccessibleName(t("Thème", "Theme"))
        self.theme.setCurrentIndex(max(0, self.theme.findData(win.theme)))
        self.accent = QComboBox()
        for key, text in (("mint", t("Menthe", "Mint")), ("iris", "Iris"), ("blue", t("Bleu", "Blue"))):
            self.accent.addItem(text, key)
        self.accent.setCurrentIndex(max(0, self.accent.findData(win.accent)))
        self.accent.setAccessibleName(t("Couleur d’accent", "Accent color"))
        self.accent.setEnabled(win.theme != "contraste")
        self.theme.currentIndexChanged.connect(lambda: self.accent.setEnabled(self.theme.currentData() != "contraste"))
        self.zoom = QComboBox()
        self.zoom.setAccessibleName(t("Taille du texte", "Text size"))
        for value in win.SCALES:
            self.zoom.addItem(f"{value} %", value)
        self.zoom.setCurrentIndex(self.zoom.findData(round(win.zoom*100)))
        form = QFormLayout()
        form.setSpacing(10)
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.language = QComboBox()
        self.language.addItem("Français", "fr")
        self.language.addItem("English", "en")
        self.language.setAccessibleName("Langue / Language")
        self.language.setCurrentIndex(max(0, self.language.findData(lang.language)))
        form.addRow("Langue / Language", self.language)
        form.addRow(t("Thème", "Theme"), self.theme)
        form.addRow(t("Couleur d’accent", "Accent color"), self.accent)
        form.addRow(t("Taille du texte", "Text size"), self.zoom)
        self.body.addLayout(form)
        self.motion = QCheckBox(t("Réduire les animations", "Reduce motion"))
        self.motion.setChecked(win.reduced)
        self.body.addWidget(self.motion)
        self.notifications = QCheckBox(t("Signaler les mises à jour de PaqLift","Notify me of PaqLift updates"))
        self.notifications.setChecked(win.notify_updates)
        self.notifications.setEnabled(not win.demo)
        self.body.addWidget(self.notifications)
        self.add(t("Au démarrage, consulte GitHub et affiche un avis dans PaqLift. Aucune installation automatique.",
                   "Checks GitHub at startup and displays an in-app notice. Nothing installs automatically."),"small")
        self.add(t("Ctrl et + agrandissent le texte. Ctrl et − le réduisent. "
                 "Ctrl et 0 rétablissent la taille d’origine.", "Ctrl and + enlarge the text. Ctrl and − reduce it. Ctrl and 0 restore the original size."), "small")
        self.finish(t("Annuler", "Cancel"))
        self.foot.addWidget(button(t("Appliquer", "Apply"), self.accept, "primary"))


def message(parent, title, text, raw=""):
    d = Sheet(parent, title, 635 if raw else 500, 468 if raw else 284)
    d.add(text)
    if raw:
        log = QPlainTextEdit()
        log.setReadOnly(True)
        log.setPlainText(raw)
        log.setAccessibleName(t("Détails techniques", "Technical details"))
        log.setMinimumHeight(195)
        d.body.addWidget(log, 1)
    d.finish()
    d.exec_()


def help_dialog(win):
    d = Sheet(win, t("Aide et raccourcis", "Help and shortcuts"), 590, 620)
    line = layout(None, True)
    art = label()
    art.setPixmap(QPixmap(str(LOGO)).scaled(48, 48, Qt.KeepAspectRatio, Qt.SmoothTransformation))
    line.addWidget(art)
    line.addWidget(label("PaqLift  " + VERSION + "   ·   GPL v3", "strong"))
    line.addStretch()
    d.body.addLayout(line)
    d.add(t("Choisissez une ligne pour afficher sa fiche. Cochez plusieurs lignes pour simuler "
          "un retrait groupé. La liste des paquets concernés apparaît avant l’authentification.", "Select a row to view its details. Check several rows to simulate a batch removal. The full list appears before authentication."))
    d.add(t("Raccourcis", "Shortcuts"), "strong")
    for keys, action in (("Alt + 0", t("Tableau de bord", "Dashboard")),
                         ("Ctrl + K", t("Chercher dans toutes les sources", "Search across all sources")),
                         (t("Flèches ← →", "Left / Right"), t("Parcourir la courbe d’activité", "Explore activity by day")),
                         ("Ctrl + T", t("Outils et stockage", "Tools and storage")), ("Ctrl + F", t("Rechercher", "Search")), (t("Flèches et Espace", "Arrows and Space"), t("Parcourir et cocher", "Browse and check")),
                         (t("Entrée", "Enter"), t("Afficher la fiche", "Show details")), ("Ctrl + A", t("Cocher les paquets APT", "Check APT packages")),
                         (t("Échap", "Escape"), t("Effacer la recherche ou les coches", "Clear search or selection")),
                         (t("Ctrl + Entrée", "Ctrl + Enter"), t("Simuler la sélection", "Preview selection")), ("Ctrl + E", t("Exporter la liste", "Export list")),
                         ("F5", t("Actualiser", "Refresh")), ("Ctrl + ,", t("Préférences", "Preferences")), ("F1", t("Ouvrir l’aide", "Open help"))):
        d.add(keys + "     ·     " + action)
    d.body.addWidget(rule())
    d.add(t("Périmètre", "Scope"), "strong")
    d.add(t("Le tableau de bord utilise les journaux dpkg locaux. Ctrl + T ouvre Snap, Flatpak, le stockage, l’historique, les indices d’usage, le démarrage et les mises à jour. Projets locaux comprend les AppImage.",
            "The dashboard uses local dpkg logs. Ctrl + T opens Snap, Flatpak, storage, history, activity, startup and updates. Local projects includes AppImages."))
    d.add(t("Une marque « Manuel » ne prouve pas que vous avez personnellement installé "
          "le paquet. Un paquet préinstallé peut aussi porter cette marque.", "A manual mark does not mean you installed the package yourself. Preinstalled packages can also carry this mark."))
    d.add(t("Avant un retrait, lisez les effets annexes et sauvegardez vos données. "
          "Une simulation ne constitue pas un point de restauration.", "Review side effects and back up your data before removal. A simulation does not create a restore point."))
    d.finish()
    d.exec_()


def clean_dialog(win, state):
    d = Sheet(win, t("Cache APT", "APT cache"), 565, 430)
    d.add(f"{state.count} archive(s)  ·  {size(state.kib)}", "strong")
    d.add(t("APT videra son cache de téléchargements, y compris les fichiers partiels. "
          "Les logiciels installés seront conservés. Une réinstallation pourra nécessiter "
          "un nouveau téléchargement.", "APT will clear cached downloads, including partial files. Installed applications will stay in place. Reinstallation may require a download."))
    d.add(t("L’estimation couvre les archives .deb complètes de /var/cache/apt/archives.", "This estimate includes complete .deb archives in /var/cache/apt/archives."), "small")
    if win.locked:
        d.add(t("Aperçu uniquement en démonstration ou en lecture seule.", "Preview only in demo or read-only mode."), "mint")
    d.finish()
    if state.count and not win.locked:
        d.foot.addWidget(button(t("Vider le cache", "Clear cache"), d.accept, "destructive"))
    return d.exec_() == QDialog.Accepted and not win.locked and state.count > 0


def local_review(parent, plan, locked):
    """Aperçu du reçu et confirmation positive, sans privilèges APT."""
    app = plan.installation
    d = Sheet(parent, t("Retirer CyberBot", "Remove CyberBot") + " " + app.version, 670, 625)
    d.add(t("Fermez CyberBot avant de confirmer. Les fichiers indiqués seront supprimés définitivement.",
            "Quit CyberBot before confirming. The listed files will be permanently removed."), "warning")
    d.add(t("Le profil, les modèles personnels et les fichiers isolés restent sur le disque.",
            "The profile, personal models and quarantined files stay on disk."))
    d.add(str(app.folder), "strong")
    d.add(t(f"{len(plan.files)} fichiers vérifiés · {size(plan.size//1024)}",
            f"{len(plan.files)} verified files · {size(plan.size//1024)}"), "mint")
    d.add(t("Retrait du reçu et du raccourci du menu.", "The receipt and menu shortcut will be removed.")
          if plan.launcher else t("Retrait du reçu. Raccourci absent ou modifié, laissé en l’état.",
                                  "The receipt will be removed. Missing or modified menu shortcut left unchanged."))
    if plan.kept:
        d.add(t("Fichiers modifiés conservés", "Modified files kept") + " · " + str(len(plan.kept)), "warning")
    details = QPlainTextEdit()
    details.setMinimumHeight(132)
    details.setAccessibleName(t("Détail du retrait", "Removal details"))
    details.setReadOnly(True)
    lines = ([t("CONSERVÉS", "KEPT"), *plan.kept, ""] if plan.kept else [])
    lines.extend([t("RETRAIT", "REMOVAL"), ".cyberbot-linux.json", *(name for name, _ in plan.files)])
    if plan.launcher:
        lines.append(str(app.launcher))
    details.setPlainText("\n".join(lines))
    d.body.addWidget(details, 1)
    d.finish(t("Annuler", "Cancel"))
    if locked:
        d.add(t("Lecture seule. Aucune modification possible.", "Read only. Changes disabled."), "tag")
        d.exec_()
        return False
    agree = QCheckBox(t("J’ai fermé CyberBot et vérifié la liste.", "I closed CyberBot and reviewed the list."))
    d.body.addWidget(agree)
    confirm = button(t("Désinstaller CyberBot", "Uninstall CyberBot"), d.accept, "destructive")
    confirm.setEnabled(False)
    agree.toggled.connect(confirm.setEnabled)
    d.foot.addWidget(confirm)
    return d.exec_() == QDialog.Accepted and agree.isChecked()
