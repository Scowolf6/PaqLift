"""Deux actions explicites pour les distributions GitHub de PaqLift."""
import os

from PyQt5.QtCore import Qt, QTimer, QSize, pyqtSignal
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import QFrame, QProgressBar

import releases
import transaction as tr
from lang import t
from style import VERSION, LOGO, icon
from widgets import button, label, layout, rule


class ReleaseCard(QFrame):
    stage = pyqtSignal(str)

    def __init__(self, dialog):
        super().__init__(dialog)
        self.setObjectName("card")
        self.dialog = dialog
        self.offer = None
        self.stage.connect(self.advance)
        content = layout(self, margin=18, spacing=13)
        header = layout(None, True, spacing=12)
        logo = label()
        px = round(46 * dialog.zoom)
        logo.setPixmap(QPixmap(str(LOGO)).scaled(px, px, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        logo.setAccessibleName("PaqLift")
        header.addWidget(logo)
        titles = layout(None, spacing=3)
        titles.addWidget(label("PaqLift", "heading"))
        titles.addWidget(label(t("Version installée", "Installed version") + "  ·  " + VERSION,
                               "muted", wrap=True))
        header.addLayout(titles, 1)
        content.addLayout(header)
        content.addWidget(rule())
        self.headline = label("", "strong", wrap=True)
        self.note = label("", "muted", wrap=True)
        self.note.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)
        content.addWidget(self.headline)
        content.addWidget(self.note)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(6)
        self.progress.hide()
        content.addWidget(self.progress)
        controls = layout(None, True, spacing=10)
        self.check_btn = button(t("Vérifier", "Check"), self.check)
        self.install_btn = button(t("Installer", "Install"), self.install, "primary")
        self.install_btn.setEnabled(False)
        self.check_btn.setEnabled(not dialog.demo)
        for btn, key in ((self.check_btn, "refresh"), (self.install_btn, "export")):
            tint = dialog.colors["text"] if btn is self.check_btn else "#ffffff"
            side = round(17 * dialog.zoom)
            btn.setIcon(icon(key, tint, side))
            btn.setIconSize(QSize(side, side))
            btn.setMinimumHeight(round(43 * dialog.zoom))
            controls.addWidget(btn, 1)
        dialog.adaptive.append((controls, 405))
        content.addLayout(controls)
        content.addWidget(label("GitHub   ·   Scowolf6/PaqLift", "small", wrap=True))
        if dialog.demo:
            self.state(t("Mode démonstration", "Demo mode"),
                       t("Aucune connexion à GitHub dans ce mode.", "This mode never connects to GitHub."))
        else:
            self.state(t("Rechercher une mise à jour", "Check for updates"),
                       t("Vérifiez si une nouvelle version est disponible sur GitHub.",
                         "Check GitHub for a newer version."))

    def state(self, title, message):
        self.headline.setText(title)
        self.note.setText(message)
        self.note.setAccessibleName(message)
        self.progress.setAccessibleName(title)
        self.install_btn.setAccessibleDescription(title)
        self.check_btn.setAccessibleDescription(title)

    def busy(self):
        self.offer = None
        self.install_btn.setEnabled(False)
        self.progress.setRange(0, 0)
        self.progress.show()

    def check(self):
        if self.dialog.demo or self.dialog.job or self.dialog.restarting:
            return
        self.busy()
        self.state(t("Vérification…", "Checking…"),
                   t("Consultation de la dernière version publiée.", "Looking up the latest release."))
        self.dialog.run(lambda: releases.check(VERSION), self.checked, self.check_failed)

    def checked(self, offer):
        self.progress.hide()
        self.offer = offer
        if not offer:
            self.state(t("PaqLift est à jour", "PaqLift is up to date"),
                       t("Aucune version plus récente sur GitHub.", "No newer release on GitHub."))
            return
        available = t("Version disponible", "New version") + "   ·   " + offer[0]
        if self.dialog.locked:
            self.state(available, t("Lecture seule. Ouvrez PaqLift installé en mode normal pour continuer.",
                                    "Read only. Open the installed app in normal mode to continue."))
            return
        self.state(available, t("Après votre autorisation, PaqLift téléchargera, vérifiera et installera la mise à jour, puis redémarrera.",
                                "Approve the system prompt. PaqLift will download and verify the package, install it and restart."))
        self.install_btn.setEnabled(True)
        self.install_btn.setFocus(Qt.OtherFocusReason)

    def check_failed(self, error):
        self.progress.hide()
        self.offer = None
        self.state(t("Vérification impossible", "Could not check for updates"),
                   t("Vérifiez votre connexion puis réessayez.", "Check your connection and try again.")
                   + "\n" + error[:260])
        self.check_btn.setFocus(Qt.OtherFocusReason)

    def install(self):
        if (self.dialog.locked or self.dialog.demo or self.dialog.job
                or self.dialog.restarting or not self.offer):
            return
        version, checksum = self.offer
        self.busy()
        self.state(t("Autorisation requise", "Waiting for approval"),
                   t("Validez la demande du système pour installer PaqLift ",
                     "Approve the system prompt to install PaqLift ") + version + ".")
        self.dialog.run(lambda: tr.apply("github-update", checksum, [VERSION, version],
                                         read_only=self.dialog.locked, progress=self.stage.emit),
                        lambda _: self.installed(version), self.install_failed)

    def advance(self, stage):
        steps = {
            "download": t("Téléchargement du paquet", "Downloading the package"),
            "verify": t("Vérification du paquet et du plan APT", "Verifying package and APT plan"),
            "install": t("Installation de la mise à jour", "Installing the update"),
            "confirm": t("Contrôle de la version installée", "Checking the installed version"),
        }
        if stage in steps:
            n = list(steps).index(stage) + 1
            self.progress.setRange(0, 5)
            self.progress.setValue(n)
            self.state(steps[stage], t(f"Étape {n} sur 4. Gardez cette fenêtre ouverte.",
                                       f"Step {n} of 4. Keep this window open."))

    def install_failed(self, error):
        self.progress.hide()
        self.offer = None
        self.state(t("Installation interrompue", "Installation stopped"),
                   error[-480:] + "\n" + t("Relancez la vérification avant de réessayer.",
                                           "Check for updates again before retrying."))
        self.check_btn.setFocus(Qt.OtherFocusReason)

    def installed(self, version):
        self.dialog.restarting = True
        self.dialog.setEnabled(False)
        self.progress.setRange(0, 5)
        self.progress.setValue(5)
        self.state("PaqLift " + version + t(" installé", " installed"),
                   t("Redémarrage de PaqLift…", "Restarting PaqLift…"))
        self.dialog.win.settings.sync()
        QTimer.singleShot(950, self.restart)

    def restart(self):
        # La relance se fait dans la session graphique initiale, jamais sous polkit.
        try:
            os.execv("/usr/bin/paqlift", ["/usr/bin/paqlift"])
        except OSError:
            self.dialog.restarting = False
            self.dialog.setEnabled(True)
            self.check_btn.setEnabled(False)
            self.state(t("Mise à jour installée", "Update installed"),
                       t("Fermez PaqLift et rouvrez-le depuis le menu des applications.",
                         "Close PaqLift and reopen it from your application menu."))
