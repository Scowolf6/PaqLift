"""Outils du bureau PaqLift. Les opérations longues sont hors du fil Qt."""
from __future__ import annotations

import time
import subprocess
from pathlib import Path

from PyQt5.QtCore import Qt, QSize, QUrl, QRectF
from PyQt5.QtGui import QColor, QFont, QPainter, QPen, QDesktopServices
from PyQt5.QtWidgets import (QDialog, QFileDialog, QComboBox, QTreeWidget, QTreeWidgetItem, QHeaderView,
                             QWidget, QCheckBox, QLineEdit, QPlainTextEdit, QButtonGroup,
                             QAbstractItemView, QProgressBar)

import backup
import desktop
import insights as stats
import market
import startup
import software
import transaction as tr
import updates
from updateview import ReleaseCard
import projects
from chronology import date_text, ordering
from catalogue import Catalogue, size, fold, ReadError
from dialogs import Sheet, message
from lang import t
from style import icon
from widgets import Worker, frame, layout, scroll, label, rule, button, FitLabel, NavButton


def pages():
    return [(t("Stockage", "Storage"), "drive"),
            ("Snap & Flatpak", "box"),
            (t("Historique", "History"), "refresh"),
            (t("Dossiers restants", "Leftover folders"), "file"),
            (t("Peu utilisés", "Rarely used"), "eye"),
            (t("Démarrage", "Startup"), "layers"),
            (t("Mises à jour", "Updates"), "export"),
            (t("Icône du bureau", "Desktop icon"), "grid"),
            (t("Projets locaux", "Local projects"), "box"),
            (t("Sauvegardes", "Backups"), "file"),
            (t("Mise à jour des applis", "App updates"), "layers")]


class Ring(QWidget):
    def __init__(self, win, usage):
        super().__init__()
        self.colors = win.colors
        self.amount = max(0, min(1, usage))
        self.setFixedSize(round(138*win.zoom), round(138*win.zoom))
        self.setAccessibleName(t("Volume occupé", "Space used")+" "+f"{usage:.0%}")

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.scale(self.width()/138, self.height()/138)
        area = QRectF(10, 10, 118, 118)
        for portion, key in ((1, "stroke"), (self.amount, "purple")):
            painter.setPen(QPen(QColor(self.colors[key]), 14, Qt.SolidLine, Qt.RoundCap))
            painter.drawArc(area, 90*16, -round(16*360*portion))
        font = QFont(self.font())
        font.setPixelSize(25)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor(self.colors["text"]))
        painter.drawText(QRectF(0, 40, 138, 38), Qt.AlignCenter, f"{self.amount:.0%}")
        font.setPixelSize(13)
        font.setBold(False)
        painter.setFont(font)
        painter.setPen(QColor(self.colors["quiet"]))
        painter.drawText(QRectF(0, 75, 138, 20), Qt.AlignCenter, t("occupés", "used"))
        painter.end()


class Table(QTreeWidget):
    def __init__(self, headers, rows, height=260):
        super().__init__()
        self.setColumnCount(len(headers))
        self.setHeaderLabels(headers)
        self.setRootIsDecorated(False)
        self.setUniformRowHeights(True)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setAccessibleName(" · ".join(headers))
        self.setMinimumHeight(height)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.header().setStretchLastSection(False)
        self.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.header().setMinimumSectionSize(106)
        self.setTextElideMode(Qt.ElideMiddle)
        self.populate(rows)

    def populate(self, rows):
        self.clear()
        for text, payload in rows:
            item = QTreeWidgetItem([str(v) for v in text])
            item.setData(0, Qt.UserRole, payload)
            for col, value in enumerate(text):
                item.setToolTip(col, str(value))
            self.addTopLevelItem(item)
        for i in range(1, self.columnCount()):
            self.resizeColumnToContents(i)
            self.setColumnWidth(i, min(190, max(96, self.columnWidth(i)+10)))
        if rows:
            self.setCurrentItem(self.topLevelItem(0))

    def filter(self, text):
        first = None
        for i in range(self.topLevelItemCount()):
            row = self.topLevelItem(i)
            match = fold(text) in fold(" ".join(row.text(col) for col in range(self.columnCount())))
            row.setHidden(not match)
            if match and first is None:
                first = row
        self.setCurrentItem(first)

    def chosen(self):
        current = self.currentItem()
        return current.data(0, Qt.UserRole) if current and not current.isHidden() else None


def ask(parent, title, explanation, action, details="", danger=False):
    d = Sheet(parent, title, 650, 535 if details else 355)
    d.add(explanation)
    if details:
        raw = QPlainTextEdit()
        raw.setPlainText(details)
        raw.setReadOnly(True)
        raw.setAccessibleName(t("Opération proposée", "Proposed operation"))
        raw.setMinimumHeight(155)
        d.body.addWidget(raw, 1)
    d.finish(t("Annuler", "Cancel"))
    run = button(action, d.accept, "destructive" if danger else "primary")
    if danger:
        check = QCheckBox(t("J’ai vérifié cette opération.", "I have reviewed this operation."))
        check.toggled.connect(run.setEnabled)
        run.setEnabled(False)
        d.body.addWidget(check)
    d.foot.addWidget(run)
    return d.exec_() == QDialog.Accepted


class Workshop(QDialog):
    def __init__(self, win, page=0):
        super().__init__(win)
        self.win = win
        self.package_key = None
        self.local_package = None
        self.restarting = False
        self.extra_dirs = set()
        self.colors = win.colors
        self.zoom = win.zoom
        self.locked = win.locked
        self.demo = win.demo
        self.data = win.data or Catalogue({})
        self.changed = False
        self.removed = False
        self.imported = None
        self.job = None
        self.days = 30
        self.setWindowTitle(t("Outils de PaqLift", "PaqLift tools"))
        self.resize(min(win.width(), 1110), min(win.height(), 750))
        self.setMinimumSize(408, 322)
        outer = layout(self, True, spacing=0)
        side = frame("sidebar")
        nav = layout(side, margin=(12, 24, 12, 16), spacing=6)
        cap = label(t("OUTILS", "TOOLS"), "section")
        cap.setContentsMargins(12, 0, 0, 9)
        nav.addWidget(cap)
        self.combo = QComboBox()
        self.combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.combo.setMinimumContentsLength(1)
        self.combo.setAccessibleName(t("Outil", "Tool"))
        group = QButtonGroup(self)
        self.buttons = []
        for index, (title, key) in enumerate(pages()):
            b = NavButton(title, key, self, lambda i=index:self.open_page(i))
            side_px = round(17*self.zoom)
            b.setIcon(icon(key, self.colors["sidetext"], side_px))
            b.setIconSize(QSize(side_px, side_px))
            b.setMinimumHeight(round(37*self.zoom))
            self.buttons.append(b)
            group.addButton(b)
            nav.addWidget(b)
            self.combo.addItem(title)
        nav.addStretch()
        self.side = scroll(side, "nav", False)
        self.side.setFixedWidth(round(236*win.zoom))
        outer.addWidget(self.side)
        area = QWidget()
        out = self.page_layout = layout(area, margin=18, spacing=12)
        outer.addWidget(area, 1)
        self.combo.currentIndexChanged.connect(self.open_page)
        head = layout(None, True, spacing=8)
        head.addWidget(self.combo, 1)
        self.title = FitLabel(role="big")
        head.addWidget(self.title, 1)
        self.mode = label(t("Démonstration", "Demo") if self.demo else
                        t("Lecture seule", "Read only") if self.locked else "PaqLift 7", "mint")
        head.addWidget(self.mode)
        self.refresh = button("", lambda:self.open_page(self.page), "plain", tip=t("Actualiser", "Refresh"))
        self.refresh.setIcon(icon("refresh", self.colors["text"], round(18*self.zoom)))
        self.refresh.setIconSize(QSize(round(18*self.zoom), round(18*self.zoom)))
        self.refresh.setFixedSize(round(37*self.zoom), round(37*self.zoom))
        head.addWidget(self.refresh)
        out.addLayout(head)
        self.host = scroll(QWidget())
        out.addWidget(self.host, 1)
        tail = layout(None, True)
        self.status = FitLabel("", "small")
        tail.addWidget(self.status, 1)
        tail.addWidget(button(t("Fermer", "Close"), self.reject))
        out.addLayout(tail)
        self.open_page(page)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "side"):
            compact = self.width() < 885*self.zoom
            self.side.setVisible(not compact)
            self.combo.setVisible(compact)
            self.title.setVisible(not compact)
            self.mode.setVisible(self.width() > 490*self.zoom)
            short = self.height() < 630*self.zoom
            edge = 11 if short else 18
            self.page_layout.setContentsMargins(edge, edge, edge, edge)
            self.page_layout.setSpacing(8 if short else 12)
            self.reflow()

    def reflow(self):
        if not hasattr(self, "body"):
            return
        available = self.width()/self.zoom - (236 if self.side.isVisible() else 0)
        short = self.height() < 630*self.zoom
        self.body.setSpacing(9 if short else 14)
        if self.table is not None:
            self.table.setMinimumHeight(round((146 if short else (186 if self.page == 0 else 240))*self.zoom))
        for box, bound in self.adaptive:
            box.setDirection(box.TopToBottom if available < bound else box.LeftToRight)
        for btn, title, short_title in self.responsive_actions:
            btn.setText(short_title if available < 336 else title)
            btn.setToolTip(title)
            btn.setAccessibleName(title)

    def reject(self):
        if not self.job and not self.restarting:
            super().reject()

    def closeEvent(self, event):
        if self.job or self.restarting:
            event.ignore()
        else:
            super().closeEvent(event)

    def reset(self):
        self.adaptive = []
        self.responsive_actions = []
        obj = QWidget()
        self.body = layout(obj, margin=(1, 2, 7, 3), spacing=14)
        self.body.setAlignment(Qt.AlignTop)
        previous = self.host.takeWidget()
        if previous:
            previous.hide()
            previous.deleteLater()
        self.host.setWidget(obj)
        self.host.verticalScrollBar().setValue(0)
        self.table = None

    def info(self, text, role="muted"):
        self.body.addWidget(label(text, role, wrap=True))

    def run(self, task, callback, fail=None):
        if self.job:
            return
        self.job = Worker(task)
        self.callback = callback
        self.fail = fail
        self.status.set_value(t("Traitement en cours…", "Working…"))
        for x in (self.side, self.combo, self.refresh, self.host):
            x.setEnabled(False)
        self.job.finished.connect(self.finish)
        self.job.start()

    def finish(self):
        job, self.job = self.job, None
        job.deleteLater()
        for x in (self.side, self.combo, self.refresh, self.host):
            x.setEnabled(True)
        self.status.set_value("")
        try:
            if not job.error:
                self.callback(job.result)
            elif self.fail:
                self.fail(job.error)
            else:
                self.reset()
                self.info(job.error, "warning")
        except Exception as error:
            self.reset()
            self.info(str(error), "warning")

    def open_page(self, page):
        if self.job or self.restarting or not 0 <= page < len(self.buttons):
            return
        self.page = page
        self.buttons[page].setChecked(True)
        self.combo.blockSignals(True)
        self.combo.setCurrentIndex(page)
        self.combo.blockSignals(False)
        self.title.set_value(pages()[page][0])
        self.reset()
        self.info(t("Lecture des données…", "Reading data…"))
        self.run(self.obtain, self.render)

    def obtain(self):
        demo = self.demo
        if self.page == 10:
            return None
        if self.page == 9:
            return backup.compare(self.imported,self.data) if self.imported is not None else None
        if self.page == 8:
            if demo:
                return [projects.Project("Atelier", "APT", "atelier-rendu")]
            return projects.inventory(self.data, extra=self.extra_dirs)
        if self.page == 2:
            return stats.history(demo)
        if self.page == 5:
            return startup.entries() if not demo else [
                startup.Entry(t("Calendrier", "Calendar"), Path("calendar.desktop"), True, True, False, ""),
                startup.Entry("Notes", Path("notes.desktop"), False, True, False, ""),
                startup.Entry("Polkit", Path("polkit.desktop"), True, False, True, "")]
        if self.page == 6:
            return None  # Aucune requête réseau ou APT à l'ouverture.
        if self.page == 7:
            return None if demo else desktop.location()
        apps, notes = market.inventory(demo)
        if self.page == 0:
            return stats.volumes(self.data, apps), notes
        if self.page == 1:
            return apps, notes
        if self.page == 3:
            if demo:
                return [(Path("~/.cache/outil-exemple"), 22740, False), (Path("~/.var/app/org.demo.Photo"), 60416, True)], []
            items, limited = stats.residues(self.data, apps, stats.history())
            if limited:
                notes.append(t("Analyse partielle", "Partial scan"))
            return items, notes
        apps = [a for a in apps if not a.protected]
        apps.extend(stats.from_apt(p) for p in self.data.entries.values() if p.app and not p.residual)
        apps.extend(market.App(p.channel,p.name,p.name,p.version,protected=True)
                    for p in self.data.local_apps.values() if p.channel in ("local","appimage"))
        evidence = stats.last_seen() if not demo else {
            "blender":int(time.time()-75*86400), "gimp":int(time.time()-45*86400),
            "inkscape":int(time.time()-6*86400), "vlc":int(time.time()-12*86400)}
        return stats.usage(apps, evidence, self.days), notes

    def render(self, data):
        self.reset()
        names = (self.storage, self.apps, self.history, self.residues, self.usage,
               self.startup, self.updates, self.shortcut, self.projects, self.backups, self.software_page)
        names[self.page](data)
        self.reflow()

    def notes(self, items):
        if items:
            self.info("  ·  ".join(items), "warning")

    def rows(self, headers, items, search=True, height=240):
        if not items:
            self.info(t("Aucun élément à afficher.", "Nothing to display."), "tag")
            return False
        self.table = Table(headers, items, height)
        if search:
            find = self.find_box = QLineEdit()
            find.setPlaceholderText(t("Filtrer la liste…", "Filter the list…"))
            find.setAccessibleName(t("Filtrer", "Filter"))
            find.textChanged.connect(self.table.filter)
            find.textChanged.connect(self.show_count)
            self.body.addWidget(find)
        self.body.addWidget(self.table, 1)
        self.status.set_value(t("Éléments", "Items")+" · "+str(len(items)))
        return True

    def show_count(self):
        if self.table:
            total = self.table.topLevelItemCount()
            count = sum(not self.table.topLevelItem(i).isHidden() for i in range(total))
            self.status.set_value(t("Éléments", "Items")+" · "+str(count)+" / "+str(total))

    def action(self, text, handler, enabled=True, role="primary", short_text=None):
        obj = button(text, handler, role)
        obj.setEnabled(enabled)
        if short_text:
            self.responsive_actions.append((obj, text, short_text))
        self.body.addWidget(obj, 0, Qt.AlignRight)
        return obj

    def storage(self, value):
        ((total, used, free), totals, largest), notes = value
        card = frame()
        top = layout(card, True, margin=(20, 14, 20, 14), spacing=22)
        top.addWidget(Ring(self.win, used/total if total else 0), 0, Qt.AlignCenter)
        self.adaptive.append((top, 520))
        statsbox = layout(None, spacing=7)
        statsbox.addWidget(label(t("Partition système", "System partition")+"  /", "legend", wrap=True))
        statsbox.addWidget(label(size(free)+t(" disponibles", " available"), "heading", wrap=True))
        statsbox.addWidget(label(size(used)+t(" utilisés sur ", " used out of ")+size(total), "muted", wrap=True))
        statsbox.addWidget(label(t("Les réserves du système peuvent réduire l’espace disponible.",
                                    "Reserved space can reduce available capacity."), "small", wrap=True))
        top.addLayout(statsbox, 1)
        self.body.addWidget(card)
        cards = layout(None, True, spacing=10)
        self.adaptive.append((cards, 476))
        denom = max([amount or 0 for _, amount, _ in totals]+[1])
        for i, (name, amount, missing) in enumerate(totals):
            pane = frame()
            inner = layout(pane, margin=14, spacing=6)
            title = {"apt":"APT", "snap":"Snap", "flatpak":"Flatpak"}[name]
            inner.addWidget(label(title, "legend"))
            inner.addWidget(label((size(amount)+(" *" if missing else "")) if amount is not None else "—", "heading"))
            bar = QProgressBar()
            bar.setAccessibleName(title)
            bar.setTextVisible(False)
            bar.setRange(0, 1000)
            bar.setValue(round(1000*(amount or 0)/denom))
            bar.setFixedHeight(6)
            bar.setStyleSheet("QProgressBar::chunk {background:"+[self.colors["purple"], "#078573", "#b86918"][i]+";}")
            inner.addWidget(bar)
            cards.addWidget(pane, 1)
        self.body.addLayout(cards)
        self.info(t("Volumes indicatifs, comparés au plus grand groupe. Les fichiers partagés peuvent être comptés plusieurs fois. * Total partiel.",
                    "Estimates relative to the largest group. Shared files can appear more than once. * Partial total."), "small")
        self.notes(notes)
        self.info(t("Les plus volumineux", "Largest items"), "strong")
        self.rows([t("Nom", "Name"), t("Source", "Source"), t("Taille", "Size")],
                  [((x.title, x.provider, size(x.kib)), x) for x in largest], False, 186)

    def apps(self, value):
        apps, notes = value
        self.info(t("Choisissez une application pour examiner son retrait. Les composants Snap de base restent protégés.",
                    "Choose an app to review its removal. Base snaps are protected."))
        self.notes(notes)
        if self.rows([t("Application", "Application"), "Source", "Version", t("Taille", "Size")],
                     [((a.title+("  •  "+t("Protégé", "Protected") if a.protected else ""),
                        a.provider, a.version, size(a.kib)), a) for a in apps]):
            self.action(t("Examiner le retrait", "Review removal"), lambda:self.propose(False), short_text=t("Examiner", "Review"))

    def history(self, events):
        self.info(t("Opérations PaqLift et retraits récents signalés par dpkg. La réinstallation récupère la version disponible, sans restaurer les données.",
                    "PaqLift actions and recent dpkg removals. Reinstallation uses the available version and does not restore personal data."))
        names = {"upgrade":t("Mise à jour","Upgrade"), "remove":t("Retrait", "Removal"), "purge":t("Purge", "Purge"), "install":t("Installation", "Install")}
        if self.rows([t("Paquet", "Package"), "Action", "Source", "Date"],
           [((e.app.key, names.get(e.action, e.action)+("" if e.ok else t(" · échec", " · failed")),
              e.app.provider+" / "+e.source, e.when[:16]), e) for e in events]):
            self.action(t("Préparer la réinstallation", "Review reinstall"), lambda:self.propose(True), short_text=t("Réinstaller…", "Reinstall…"))

    def residues(self, value):
        items, notes = value
        self.info(t("Correspondances de nom avec des logiciels retirés. Ces dossiers peuvent contenir vos données. Vérifiez-les dans le gestionnaire de fichiers. Aucun effacement automatique.",
                    "Name matches with removed applications. These folders may contain personal data. Inspect them in your file manager. Nothing is deleted automatically."))
        if items:
            estimate = sum(kib for _,kib,_ in items)
            self.info(t("Taille des dossiers repérés", "Size of matching folders")+"  "+
                      ("≥ " if any(row[2] for row in items) else "≈ ")+size(estimate), "strong")
        self.notes(notes)
        if self.rows([t("Dossier", "Folder"), t("Taille estimée", "Estimated size")],
             [((str(path).replace(str(Path.home()), "~", 1), ("≥ " if partial else "")+size(kib)), path)
               for path, kib, partial in items]):
            self.action(t("Afficher le dossier", "Open folder"), self.open_folder, not self.demo, short_text=t("Ouvrir", "Open"))

    def open_folder(self):
        path = self.table.chosen()
        if self.demo or not path:
            return
        try:
            good = path.is_dir() and path.resolve() == path.absolute() and Path.home() in path.parents
            if not good or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
                raise OSError(t("Dossier inaccessible.", "Folder unavailable."))
        except OSError as error:
            self.problem(str(error))

    def usage(self, value):
        result, notes = value
        self.info(t("Estimation fondée sur le dernier indice d’utilisation disponible dans GNOME ou la liste XBEL. L’absence de trace ne signifie pas qu’un logiciel est inutilisé.",
                    "Estimated from the most recent GNOME or XBEL activity. Missing evidence does not mean an application is unused."))
        row = layout(None, True)
        self.adaptive.append((row, 328))
        row.addWidget(label(t("Seuil d’inactivité", "Inactivity threshold"), "strong"))
        row.addStretch()
        combo = QComboBox()
        combo.setAccessibleName(t("Seuil en jours", "Threshold in days"))
        for days in (30, 60, 90, 180):
            combo.addItem(str(days)+t(" jours", " days"), days)
        combo.setCurrentIndex(combo.findData(self.days))
        def change(index):
            self.days = combo.itemData(index)
            self.open_page(4)
        combo.currentIndexChanged.connect(change)
        row.addWidget(combo)
        self.body.addLayout(row)
        self.notes(notes)
        state = {"rare":t("Peu utilisé", "Rarely used"), "recent":t("Récent", "Recent"), "unknown":t("Inconnu", "Unknown")}
        self.rows([t("Application", "Application"), "Source", t("Dernier indice", "Last evidence"), t("État", "Status")],
          [((a.title, a.provider, t("Il y a ", "")+str(age)+t(" j", " days ago") if age is not None else "—", state[kind]), a)
            for a, age, kind in result])

    def startup(self, items):
        self.info(t("Lanceurs XDG de votre session. Seules les préférences de votre compte changent, à la prochaine connexion. Les services système ne sont pas inclus.",
                    "XDG launchers for your session. Changes only affect your account at next login. System services are not included."))
        if self.rows([t("Programme", "Application"), t("Origine", "Origin"), t("État", "Status")],
              [((x.name, t("Mon compte", "My account") if x.local else t("Système", "System"),
                t("Protégé", "Protected") if x.protected else t("Activé", "Enabled") if x.enabled else t("Désactivé", "Disabled")), x)
                for x in items]):
            self.details = FitLabel(role="small")
            self.body.addWidget(self.details)
            self.switch = self.action(t("Modifier", "Change"), self.toggle, not self.locked)
            self.table.currentItemChanged.connect(self.switch_text)
            self.switch_text()

    def switch_text(self):
        item = self.table.chosen()
        if item:
            text = t("Désactiver", "Disable") if item.enabled else t("Réactiver", "Enable")
            self.switch.setText(text)
            self.switch.setAccessibleName(text)
            self.details.set_value(item.path.name+"   "+item.detail)
        else:
            self.details.set_value("")
        self.switch.setEnabled(bool(item and not self.locked and not item.protected and
                                    (item.enabled or item.local)))

    def toggle(self):
        item = self.table.chosen()
        if not item or self.locked:
            return
        if ask(self, self.switch.text()+" · "+item.name, t("La modification sera effective à votre prochaine connexion.",
                    "This change takes effect on next login."), self.switch.text(), str(item.path)+"\n"+item.detail):
            try:
                startup.toggle(item, self.locked)
                self.open_page(5)
            except (OSError, ReadError, ValueError) as exc:
                self.problem(str(exc))

    def projects(self, items):
        self.info(t("Installation par script ou make install ? Choisissez le dossier source pour repérer la procédure de désinstallation.",
                    "Installed via script or make install? Inspect the source folder for uninstall instructions."))
        self.action(t("Identifier un fichier .deb", "Identify a .deb"), self.choose_deb, not self.demo)
        self.action(t("Examiner un dossier", "Inspect a folder"), self.choose_folder, not self.demo)
        self.action(t("Désinstaller depuis les sources", "Uninstall from sources"),
                    self.choose_uninstaller, not self.locked, short_text=t("Désinstaller…", "Uninstall…"))
        order = QComboBox()
        order.setAccessibleName(t("Trier les projets", "Sort projects"))
        order.addItems([t("Installés récemment", "Newest installs"), t("Plus anciens", "Oldest installs"),
                        t("Nom (A – Z)", "Name (A – Z)")])
        self.body.addWidget(order)
        self.info(t("≈ Date estimée du reçu ou du fichier.", "≈ Estimated from the receipt or file."))
        def ordered(index):
            rows = sorted(items, key=lambda item: fold(item.title))
            if index < 2:
                rows.sort(key=lambda item: ordering(item, 3 + index))
            return [((a.title, a.kind, date_text(a, short=True), a.target), a) for a in rows]

        if self.rows([t("Nom", "Name"), "Type", "Installation", t("Paquet ou chemin", "Package or path")],
                     ordered(0), height=165):
            def reorder(index):
                self.table.populate(ordered(index))
                self.table.filter(self.find_box.text())
                self.show_count()
            order.currentIndexChanged.connect(reorder)
            self.action(t("Examiner la sélection", "Review selection"), self.inspect_project)

    def choose_uninstaller(self):
        if self.locked:
            return
        path, _ = QFileDialog.getOpenFileName(self, t("Choisir le fichier du projet", "Select project file"),
                                               "", "Makefile / uninstall.sh (Makefile uninstall.sh)")
        if path:
            self.run(lambda: projects.prepare_uninstall(path), self.confirm_uninstall, self.problem)

    def confirm_uninstall(self, plan):
        path, _, content, command = plan
        details = str(path) + "\n" + " ".join(command) + "\n\n" + content
        if ask(self, t("Désinstallation du projet", "Project uninstall"),
               t("Exécute le code du projet avec vos droits. Il peut supprimer des données ou appeler d’autres fichiers. Continuez uniquement si vous connaissez et vérifiez ces sources. Le résultat dépend du projet.",
                 "Runs project code as you. It may delete data or call other files. Only proceed with trusted, reviewed sources. Results depend on the project."),
               t("Exécuter", "Run"), details, True):
            self.run(lambda: projects.uninstall(plan), self.uninstall_done, self.problem)

    def uninstall_done(self, output):
        self.changed = True
        message(self, "PaqLift", t("La commande s’est terminée sans erreur. Vérifiez les fichiers restants.",
                                   "The command exited successfully. Check remaining files."), output)
        self.open_page(8)

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, t("Dossier des applications", "Application folder"))
        if folder:
            self.extra_dirs.add(Path(folder))
            self.open_page(8)

    def choose_deb(self):
        path, _ = QFileDialog.getOpenFileName(self, "Debian", "", "Debian (*.deb)")
        if path:
            self.run(lambda: projects.identify(path, self.data), self.go_package, self.problem)

    def go_package(self, key):
        self.package_key = key
        self.accept()

    def inspect_project(self):
        item = self.table.chosen()
        if not item:
            return
        if item.application:
            self.local_package = item.application
            self.accept()
        elif item.kind == "APT":
            self.go_package(item.target)
        elif item.kind in ("Local", "Link", "AppImage") and not self.locked:
            if ask(self, item.kind, t("Mettre uniquement ce fichier à la corbeille ? Pour un lien, sa cible est conservée. Les autres fichiers restent sur le disque.",
                                       "Move this file to trash? Data and shortcuts remain on disk."),
                   t("Mettre à la corbeille", "Move to trash"), item.target, True):
                self.run(lambda: projects.trash(item), lambda _: self.open_page(8), self.problem)
        elif item.kind == "Projet":
            root = Path(item.target)
            hints = projects.instructions(root)
            details = "\n".join([item.target, *hints])
            if ask(self, item.title,
                   t("Vérifiez ces pistes dans les sources d’origine avant toute exécution. Un manifeste CMake liste les fichiers installés.",
                     "Check these hints against the original sources before running anything. A CMake manifest lists installed files.")
                   if hints else t("Aucune procédure reconnue. Consultez le README ou sélectionnez le dossier de compilation.",
                                   "No known procedure found. Check the README or select the build folder."),
                   t("Ouvrir le dossier", "Open folder"), details):
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(root)))
        elif ask(self, item.kind, t("Vérifiez la méthode d’installation du projet. Aucun fichier ne sera effacé.",
                                    "Check how the project was installed. No files will be deleted."),
                 t("Ouvrir le dossier", "Open folder"), item.target):
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(item.target).parent)))

    def backups(self, comparison):
        self.info(t("Enregistrez une liste JSON des applications et paquets APT manuels. Les fichiers personnels et les réglages restent sur ce PC.",
                    "Save a JSON list of applications and manually marked APT packages. Personal files and preferences stay on this computer."))
        self.action(t("Enregistrer la liste", "Save list"), self.save_list, not self.demo, "plain")
        self.action(t("Ouvrir une liste", "Open list"), self.open_list, not self.demo)
        if comparison is None:
            self.info(t("Ouvrez une liste pour voir ce qui manque. Chaque réinstallation est à confirmer séparément. Les projets locaux et AppImage restent à installer manuellement.",
                        "Open a list to see what is missing. Confirm each reinstall separately. Local projects and AppImages require manual setup."))
            return
        names = {"present":t("Présent","Installed"), "missing":t("Absent","Missing"),
                 "manual":t("Manuel","Manual"), "origin":t("Autre dépôt","Other remote")}
        self.info(t("Vérifiez les identifiants et les dépôts. Seules les versions disponibles actuellement sont proposées.",
                    "Check package IDs and remotes. Only currently available versions are offered."),"warning")
        if self.rows([t("Identifiant","Identifier"),"Source",t("État","Status")],
                     [((app.key,app.provider+(" · "+app.origin if app.origin else ""),names[state]),(state,app))
                      for state,app in comparison],height=185):
            restore = self.action(t("Préparer la réinstallation","Review reinstall"),self.restore_one,
                                  False,short_text=t("Réinstaller…","Reinstall…"))
            def enable():
                row = self.table.chosen()
                restore.setEnabled(bool(not self.locked and row and row[0]=="missing"))
            self.table.itemSelectionChanged.connect(enable)
            enable()

    def save_list(self):
        if self.demo or self.job:
            return
        path, _ = QFileDialog.getSaveFileName(self, t("Enregistrer la liste", "Save list"),
                                              "PaqLift.json", "PaqLift (*.json)")
        if path:
            def done(count):
                self.status.set_value(t("Éléments enregistrés", "Saved items")+" · "+str(count))
            self.run(lambda:backup.save(path,self.data),done,self.problem)

    def open_list(self):
        if self.demo or self.job:
            return
        path, _ = QFileDialog.getOpenFileName(self, t("Ouvrir une liste","Open list"), "", "PaqLift (*.json)")
        if path:
            def done(items):
                self.imported = items
                self.open_page(9)
            self.run(lambda:backup.load(path),done,self.problem)

    def restore_one(self):
        if self.locked or self.demo or self.job or not self.table:
            return
        row = self.table.chosen()
        if row and row[0]=="missing" and not row[1].protected:
            self.propose(True, stats.Event("", "remove", row[1]))

    def updates(self, _value):
        self.release = ReleaseCard(self)
        self.body.addWidget(self.release)
        self.action(t("Mise à jour des applications", "Application updates"),lambda:self.open_page(10),
                    not self.demo,"plain",t("Autres applis", "Other apps"))
        self.apt_toggle = button(t("Afficher les options APT", "Show APT options"),
                                 lambda: None, "link")
        self.apt_toggle.setCheckable(True)
        self.apt_toggle.setEnabled(not self.demo)
        self.body.addWidget(self.apt_toggle, 0, Qt.AlignLeft)
        self.apt_panel = QWidget()
        self.apt_panel.hide()
        self.body.addWidget(self.apt_panel)
        self.apt_toggle.toggled.connect(self.show_apt)

    def software_page(self, result):
        self.info(t("APT utilise les index locaux. La recherche interroge aussi Snap et Flatpak s’ils sont installés. Pour les mises à jour système ou groupées, utilisez le gestionnaire de votre distribution.",
                    "APT uses local indexes. The check also contacts Snap and Flatpak if installed. Use your system updater for system or grouped changes."))
        self.scan_btn = self.action(t("Rechercher les mises à jour", "Check for updates"),
                                    self.scan_software,not self.demo,short_text=t("Rechercher", "Check"))
        if result is None:
            return
        offers, notes = result
        self.notes(notes)
        if not offers:
            self.info(t("Aucune mise à jour proposée par les sources consultées.",
                        "No updates offered by the sources checked."),"tag")
            return
        self.rows([t("Logiciel","Software"), "Source", t("Installée","Installed"), t("Disponible","Available")],
                  [((o.app.title,o.app.provider,o.app.version,o.target),o) for o in offers],height=188)
        self.action(t("Vérifier la sélection","Review selection"),self.review_software,
                    not self.locked,short_text=t("Vérifier","Review"))

    def scan_software(self):
        if not self.demo and not self.job:
            self.run(lambda:software.scan(self.data),self.render,self.problem)

    def review_software(self):
        if self.job or self.locked or self.demo or not self.table:
            return
        selected = self.table.chosen()
        if not selected:
            return
        app = selected.app
        def ready(plan):
            stamp, details = plan
            note = app.provider+" · "+app.key+"\n"+app.version+"  →  "+selected.target
            if app.kind=="snap":
                note += t("\nSnap peut aussi actualiser des composants partagés.",
                          "\nSnap may also refresh shared components.")
            if not ask(self, t("Mettre à jour","Update")+" · "+app.title, note,
                       t("Installer","Install"),details):
                return
            def finished(output,ok=True):
                warning = stats.record("upgrade",[app],ok)
                self.changed = True
                message(self,app.title,(t("Mise à jour terminée.","Update completed.") if ok else
                        t("Mise à jour interrompue.","Update interrupted."))+warning,output)
                self.accept()
            self.run(lambda:software.activate(selected,stamp,self.locked),finished,lambda err:finished(err,False))
        self.run(lambda:software.prepare(selected),ready,self.problem)

    def show_apt(self, visible):
        if self.demo or self.job:
            return
        name = (t("Masquer les options APT", "Hide APT options") if visible
                else t("Afficher les options APT", "Show APT options"))
        self.apt_toggle.setText(name)
        self.apt_toggle.setAccessibleName(name)
        if not visible or self.apt_panel.layout():
            self.apt_panel.setVisible(visible)
            return

        def read():
            try:
                return updates.check(), updates.timer_state(), ""
            except (OSError, ReadError, subprocess.SubprocessError) as exc:
                return None, updates.timer_state(), str(exc)
        self.run(read, self.show_apt_options)

    def show_apt_options(self, value):
        plan, enabled, error = value
        panel = layout(self.apt_panel, spacing=10)
        panel.addWidget(label(t("Dépôts APT de cet ordinateur", "This computer’s APT repositories"), "strong", wrap=True))
        if error:
            panel.addWidget(label(error[:350], "warning", wrap=True))
        elif plan:
            panel.addWidget(label(plan[0]+"  →  "+plan[1], "mint", wrap=True))
            action = button(t("Installer via APT", "Install via APT"),
                            lambda:self.run_admin("update", plan[2], t("Mettre à jour PaqLift", "Update PaqLift")))
            action.setEnabled(not self.locked)
            panel.addWidget(action, 0, Qt.AlignRight)
        else:
            panel.addWidget(label(t("Aucune version plus récente dans l’index APT local.",
                                    "No newer version in the local APT index."), "muted", wrap=True))
        panel.addWidget(rule())
        panel.addWidget(label(t("Le minuteur vérifie uniquement les dépôts APT configurés. Il n’installe aucune version depuis GitHub.",
                                "The timer only checks configured APT repositories. It never installs releases from GitHub."),
                              "muted", wrap=True))
        state = t("Activé", "Enabled") if enabled else t("Désactivé", "Disabled") if enabled is False else t("Indisponible", "Unavailable")
        panel.addWidget(label(t("Minuteur", "Timer") + "   ·   " + state, "tag", wrap=True))
        name = "timer-off" if enabled else "timer-on"
        text = t("Désactiver le minuteur", "Disable timer") if enabled else t("Activer le minuteur", "Enable timer")
        switch = button(text, lambda:self.run_admin(name, tr.digest([name, updates.TIMER]), text))
        switch.setEnabled(not self.locked and enabled is not None)
        panel.addWidget(switch, 0, Qt.AlignRight)
        self.apt_panel.show()

    def run_admin(self, action, stamp, title):
        if self.locked:
            return
        detail = t("Autoriser cette opération système pour PaqLift ?", "Allow this system action for PaqLift?")
        if ask(self, title, detail, t("Autoriser", "Authorise")):
            def done(output):
                message(self, t("Opération terminée", "Done"), t("Rouvrez PaqLift si sa version a changé.", "Reopen PaqLift if its version changed."), output)
                self.open_page(6)
            self.run(lambda:tr.apply(action, stamp, [], read_only=self.locked), done, self.problem)

    def shortcut(self, path):
        self.info(t("PaqLift figure dans le menu Applications. Vous pouvez créer ou réparer une copie du lanceur sur le bureau de votre compte.",
                    "PaqLift appears in the Applications menu. Create or repair a launcher on your desktop."))
        if path:
            self.info(str(path/"PaqLift.desktop"), "tag")
        self.info(t("Si le bureau le demande, faites un clic droit sur l’icône puis choisissez « Autoriser le lancement ». Certains bureaux GNOME masquent les fichiers. Utilisez alors la recherche du menu Applications.",
                    "If prompted, right-click the icon and choose Allow Launching. Some GNOME desktops hide files. You can also search the Applications menu."))
        self.action(t("Créer ou réparer l’icône", "Create or repair icon"), self.make_icon, not self.locked, short_text=t("Créer l’icône", "Create icon"))
        self.body.addWidget(rule())
        self.info(t("En cas d’erreur, ouvrez un terminal et lancez la commande suivante.",
                    "If launching fails, open a terminal and run the following command."))
        diagnostic = label("paqlift --diagnostic", "strong")
        diagnostic.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)
        self.body.addWidget(diagnostic)

    def make_icon(self):
        if self.locked:
            return
        def done(value):
            target, trusted = value
            message(self, t("Icône créée", "Shortcut created"), str(target)+("" if trusted else
                    t("\nAutorisez le lancement par clic droit.", "\nRight-click to allow launching.")))
        self.run(desktop.install, done, self.problem)

    def problem(self, info):
        message(self, t("Opération interrompue", "Action stopped"),
                t("Vérifiez les informations avant de réessayer.", "Check the details before retrying."), info)

    def propose(self, install, selected=None):
        selected = selected or self.table.chosen()
        if not selected:
            return
        if install and (not selected.ok or selected.action not in ("purge", "remove")):
            self.problem(t("Choisissez un retrait réussi.", "Choose a successful removal."))
            return
        app = selected.app if install else selected
        if app.protected:
            self.problem(t("Composant protégé.", "Protected component."))
            return
        if app.kind == "apt":
            if self.demo:
                self.review(app, True, t("Exemple de plan APT.", "Example APT plan."), "")
                return
            def prepared(result):
                self.review(app, True, result[1], result[0])
            self.run(lambda:market.apt_install_plan(app.key), prepared, self.problem)
            return
        lines = [app.provider, app.key, app.version, app.origin]
        if app.kind == "snap" and install:
            lines.append(t("Canal stable par défaut. Aucun mode classique forcé.",
                           "Default stable channel. Classic mode is never forced."))
        if app.kind == "snap" and not install:
            lines.append(t("Snap peut retirer les données associées. Sauvegardez-les avant de continuer.",
                           "Snap may remove associated data. Back it up before continuing."))
        if app.kind == "flatpak":
            lines.append(t("Les données personnelles ne sont pas ciblées. Les fichiers partagés peuvent rester.",
                           "Personal data is not targeted. Shared files may remain."))
        self.review(app, install, "\n".join(lines), app.stamp)

    def review(self, app, install, details, stamp):
        title = t("Réinstaller", "Reinstall") if install else t("Désinstaller", "Uninstall")
        title += " · "+app.title
        if self.locked:
            message(self, title, t("Aperçu uniquement. Aucune modification possible.",
                                 "Preview only. No changes can be applied."), details)
            return
        note = t("Vérifiez la source et le nom de l’application. La réinstallation ne restaure pas les données.",
               "Check the source and app name. Reinstallation does not restore data.") if install else t(
              "Vérifiez la cible exacte. Cet aperçu ne simule pas une transaction APT.",
              "Check the exact target. This preview is not an APT simulation.")
        if not ask(self, title, note, t("Confirmer", "Confirm"), details, True):
            return
        def change():
            if app.kind == "flatpak":
                return market.change_flatpak(app, install, self.locked)
            if app.kind == "snap":
                action = "snap-install" if install else "snap-remove"
                sig = tr.digest([action, app.key]) if install else stamp
            else:
                action, sig = "apt-install", stamp
            return tr.apply(action, sig, [app.key], read_only=self.locked)
        def complete(output, ok=True):
            warning = stats.record("install" if install else "remove", [app], ok)
            self.changed = True
            message(self, title, t("Terminé.", "Completed.")+warning if ok else
                    t("L’opération a échoué.", "Action failed.")+warning, output)
            if ok and (not install or self.page==9):
                self.removed = not install
                self.accept()
            else:
                self.open_page(self.page)
        self.run(change, complete, lambda error:complete(error, False))
