#!/usr/bin/python3
"""PaqLift — visualiser les retraits APT avant de décider."""
from __future__ import annotations

import argparse
import os
import sys
from functools import partial
from pathlib import Path

if sys.flags.isolated:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from PyQt5.QtCore import (Qt, QThread, QSize, QTimer, QSettings, QEvent, QPropertyAnimation,
                          QEasingCurve)
from PyQt5.QtGui import QPixmap, QIcon, QKeySequence, QColor, QPalette
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QFrame, QCheckBox,
                             QShortcut, QComboBox, QLineEdit, QDialog, QListView, QFileDialog,
                             QAbstractItemView, QProgressBar, QStackedWidget, QGraphicsOpacityEffect,
                             QButtonGroup)

import transaction as tr
from catalogue import GROUPS, demo_catalogue, scan, simulate, size
from dialogs import Options, Sheet, Review, message, clean_dialog, help_dialog, write_csv
from widgets import (layout, label, button, scroll, frame, rule, NavButton, FitLabel,
                     PackageDelegate, PackageModel)
from style import VERSION, LOGO, NAV, palette, css, icon, app_pixmap

EXPLANATION = (
    "Paquets qui fournissent un raccourci dans le menu des applications.",
    "Ensemble des paquets installés, y compris les dépendances.",
    "Paquets qui occupent au moins 50 Mio chacun.",
    "Paquets marqués comme manuels par APT, y compris certains logiciels préinstallés.",
    "Composants partagés par plusieurs logiciels.",
    "Composants d’administration, paquets protégés et noyaux.",
    "Dépendances proposées au retrait par APT. Vérifiez leur usage avant toute décision.",
    "Fichiers de configuration système de paquets déjà retirés."
)
TITLES = (*GROUPS[:6], "Dépendances inutilisées", "Configurations restantes")


class Worker(QThread):
    def __init__(self, task):
        super().__init__()
        self.task, self.error, self.result = task, "", None

    def run(self):
        try:
            self.result = self.task()
        except Exception as exc:
            self.error = str(exc) or type(exc).__name__


class Details(QFrame):
    def __init__(self, win, popup=False):
        super().__init__()
        self.setObjectName("sheet")
        self.win, self.popup = win, popup
        box = layout(self, margin=(19, 17, 19, 17), spacing=10)
        cap = layout(None, True)
        self.kind = label("FICHE DU PAQUET", "legend")
        cap.addWidget(self.kind)
        cap.addStretch()
        self.flag = label("", "mint")
        cap.addWidget(self.flag)
        box.addLayout(cap)
        box.addSpacing(6)
        self.pic = label(center=True)
        box.addWidget(self.pic)
        self.title = FitLabel(role="heading", center=True)
        box.addWidget(self.title)
        self.description = label("", "muted", wrap=True, center=True)
        box.addWidget(self.description)
        self.picked = button("Voir la sélection", win.show_marked, "link")
        box.addWidget(self.picked)
        box.addSpacing(4)
        box.addWidget(rule())
        self.fields = []
        for key in ("Paquet", "Version", "Architecture", "Taille installée"):
            row = layout(None, True, spacing=8)
            field = label(key, "muted")
            row.addWidget(field)
            value = FitLabel(role="strong")
            value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            value.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)
            row.addWidget(value, 1)
            box.addLayout(row)
            self.fields.append((row, field, value))
        box.addWidget(rule())
        self.share = QWidget()
        section = layout(self.share, spacing=7)
        self.share_caption = FitLabel(role="small")
        section.addWidget(self.share_caption)
        self.meter = QProgressBar()
        self.meter.setAccessibleName("Part de la taille cumulée des paquets installés")
        self.meter.setRange(0, 1000)
        self.meter.setValue(0)
        self.meter.setTextVisible(False)
        self.meter.setFixedHeight(6)
        self.tween = QPropertyAnimation(self.meter, b"value", self)
        self.tween.setDuration(220)
        self.tween.setEasingCurve(QEasingCurve.OutCubic)
        section.addWidget(self.meter)
        box.addWidget(self.share)
        self.reason = label("", "small", wrap=True)
        box.addWidget(self.reason)
        box.addStretch(1)
        self.purge = QCheckBox("Purger les configurations")
        self.purge.setToolTip("Inclure les fichiers de configuration système gérés par dpkg.")
        self.purge.toggled.connect(self.set_caption)
        box.addWidget(self.purge)
        self.preview = button("Simuler le retrait", self.begin, "primary")
        self.preview.setIcon(icon("eye", "#ffffff", 19))
        self.preview.setIconSize(QSize(19, 19))
        box.addWidget(self.preview)

    def set_caption(self):
        text = "Simuler la purge" if self.purge.isChecked() else "Simuler le retrait"
        self.preview.setText("  " + text)
        self.preview.setAccessibleName(text)

    def begin(self):
        if self.popup:
            self.window().accept()
        else:
            self.win.preview(self.purge.isChecked())

    def update_data(self):
        members = self.win.targets()
        if not members:
            return
        p, n = members[0], len(members)
        z = self.win.zoom
        many = n > 1
        self.kind.setText("SÉLECTION" if many else "FICHE DU PAQUET")
        self.flag.setText(f"{n} paquets" if many else ("Protégé" if p.safeguard else
                         "Résidu" if p.residual else p.flag))
        self.flag.setToolTip(p.reason if not many else "Paquets cochés")
        px = round(76*z)
        pm = QPixmap(str(LOGO)) if many else app_pixmap(p.icon, p.section, p.name, px)
        self.pic.setPixmap(pm.scaled(px, px, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        self.pic.setAccessibleName("Sélection multiple" if many else p.name)
        self.title.set_value("Retrait groupé" if many else p.name)
        des = ", ".join(x.name for x in members[:3]) + ("…" if n > 3 else "") if many else p.summary
        self.description.setText(des[:180] + ("…" if len(des) > 180 else ""))
        self.description.setToolTip(des)
        self.picked.setVisible(bool(self.win.model.marked))
        total = sum(x.kib for x in members) if all(x.kib is not None for x in members) else None
        values = [p.key, p.version, p.arch, size(total)]
        for i, (_, k, v) in enumerate(self.fields):
            v.set_value(values[i])
            v.setVisible(not many or i == 3)
            k.setVisible(not many or i == 3)
        full = self.win.full_kib
        self.share.setVisible(bool(full and total is not None))
        if full and total is not None:
            points = round(total*1000/full)
            portion = (f"{points/10:.1f}".replace(".", ",") if points or not total else "< 0,1") + " %"
            self.share_caption.set_value(portion + " du volume installé (" + size(full) + ")")
            self.meter.setAccessibleDescription(self.share_caption.value)
            self.tween.stop()
            if self.win.reduced or not self.isVisible():
                self.meter.setValue(points)
            else:
                self.tween.setStartValue(self.meter.value())
                self.tween.setEndValue(points)
                self.tween.start()
        protected = any(x.safeguard for x in members)
        self.reason.setText(("La sélection contient un composant protégé. Son retrait sera bloqué."
                             if protected else "La simulation inclut toutes les cases cochées, "
                             "même celles masquées par le filtre.") if many else p.reason)
        self.purge.setEnabled(not p.residual)
        if p.residual:
            self.purge.setChecked(True)
        self.set_caption()


class Window(QMainWindow):
    SCALES = [100, 110, 125, 150, 175, 200]

    def __init__(self, demo=False, read_only=False, settings=None, auto=True):
        super().__init__()
        self.setWindowTitle("PaqLift")
        self.setWindowIcon(QIcon(str(LOGO)))
        self.settings = settings or QSettings("PaqLift", "PaqLift")
        self.theme = str(self.settings.value("theme", "clair"))
        if self.theme not in ("clair", "sombre", "contraste"):
            self.theme = "clair"
        percent = self.settings.value("zoom", 100, type=int)
        self.zoom = percent/100 if percent in self.SCALES else 1.0
        self.reduced = self.settings.value("reduced", False, type=bool)
        self.demo, self.readonly = demo, read_only or not tr.installed()
        self.locked = self.demo or self.readonly
        self.job, self.data, self.group, self.compact, self.drawer = None, None, 0, False, False
        self.anim = None
        self.full_kib = 0
        self.colors = palette(self.theme)
        self.model = PackageModel()
        self.nav = []
        self.setMinimumSize(560, 395)
        self.resize(1230, 800)
        self.build()
        self.design()
        self.bindings()
        if auto:
            if demo:
                self.loaded(demo_catalogue())
            else:
                QTimer.singleShot(0, self.reload)

    def build(self):
        base = QWidget()
        base.setObjectName("body")
        self.setCentralWidget(base)
        page = layout(base, True, spacing=0)
        self.sidebar = frame("sidebar")
        rail = layout(self.sidebar, margin=(13, 25, 13, 16), spacing=4)
        brand = layout(None, True, margin=(7, 0, 4, 10), spacing=9)
        logo = label()
        logo.setPixmap(QPixmap(str(LOGO)).scaled(43, 43, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        brand.addWidget(logo)
        brand.addWidget(label("PaqLift", "brand"))
        brand.addStretch()
        brand.addWidget(label("v4.0", "version"), 0, Qt.AlignVCenter)
        rail.addLayout(brand)
        self.nav_group = QButtonGroup(self)
        for i, title in enumerate((*GROUPS, "Cache APT")):
            if i in (0, 6):
                rail.addSpacing(14)
                head = label("EXPLORER" if not i else "NETTOYAGE", "section")
                head.setContentsMargins(12, 0, 0, 6)
                rail.addWidget(head)
            nav = NavButton(title, NAV[i], self, partial(self.activate_group, i), i != 8)
            nav.setToolTip(EXPLANATION[i] if i < 8 else "Examiner les archives téléchargées par APT")
            if i < 8:
                self.nav_group.addButton(nav, i)
            self.nav.append(nav)
            rail.addWidget(nav)
        self.nav[0].setChecked(True)
        rail.addStretch()
        rail.addSpacing(12)
        rail.addWidget(frame("divider"))
        rail.addSpacing(7)
        for text, name, slot in (("Accessibilité", "access", self.preferences),
                               ("Aide et raccourcis", "help", lambda: help_dialog(self))):
            nav = NavButton(text, name, self, slot, False)
            rail.addWidget(nav)
            self.nav.append(nav)
        self.rail = scroll(self.sidebar, "nav", False)
        self.rail.setFocusPolicy(Qt.NoFocus)
        page.addWidget(self.rail)
        self.work = QWidget()
        self.main = layout(self.work, margin=(29, 26, 29, 23), spacing=18)
        page.addWidget(self.work, 1)
        head = layout(None, True, spacing=10)
        self.menu = button("", self.drawer_toggle, tip="Ouvrir ou fermer les catégories")
        head.addWidget(self.menu)
        self.title = FitLabel("Applications", "big")
        head.addWidget(self.title, 1)
        self.mode = label("Démonstration" if self.demo else "Lecture seule" if self.readonly else "APT local", "mint")
        head.addWidget(self.mode, 0, Qt.AlignVCenter)
        self.reload_btn = button("", self.reload, tip="Actualiser la liste (F5)")
        self.theme_btn = button("", self.toggle_theme, tip="Changer de thème")
        self.export_btn = button("  Exporter", self.export, tip="Exporter les résultats au format CSV (Ctrl + E)")
        for btn in (self.theme_btn, self.reload_btn, self.export_btn):
            head.addWidget(btn)
        self.main.addLayout(head)
        self.context = label(EXPLANATION[0], "muted", wrap=True)
        self.main.addWidget(self.context)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setRange(0, 0)
        self.progress.setFixedHeight(4)
        self.progress.hide()
        self.main.addWidget(self.progress)
        self.warning = button("Voir les avertissements", self.warnings, "link")
        self.warning.hide()
        self.main.addWidget(self.warning, 0, Qt.AlignLeft)
        bar = layout(None, True, spacing=12)
        self.search = QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.search.setAccessibleName("Rechercher dans la catégorie")
        self.search.setPlaceholderText("Rechercher un logiciel, un paquet ou une description…")
        self.magnify = self.search.addAction(QIcon(), QLineEdit.LeadingPosition)
        self.magnify.triggered.connect(self.focus_search)
        self.search.setMinimumWidth(80)
        self.search.setToolTip("Rechercher dans cette catégorie (Ctrl + F)")
        self.search.setTextMargins(5, 0, 0, 0)
        bar.addWidget(self.search, 1)
        self.sorter = QComboBox()
        self.sorter.setAccessibleName("Trier la liste")
        self.sorter.addItems(["Nom (A – Z)", "Taille décroissante", "Nom du paquet"])
        bar.addWidget(self.sorter)
        self.main.addLayout(bar)
        content = layout(None, True, spacing=19)
        self.main.addLayout(content, 1)
        self.card = frame()
        results = layout(self.card, margin=(1, 1, 1, 2), spacing=0)
        count_row = layout(None, True, margin=(16, 8, 12, 8), spacing=5)
        self.counter = FitLabel("Lecture de l’inventaire…", "strong")
        count_row.addWidget(self.counter, 1)
        self.all = button("Tout cocher", self.toggle_marks, "link", "Cocher tous les résultats (Ctrl + A)")
        count_row.addWidget(self.all)
        results.addLayout(count_row)
        results.addWidget(rule())
        self.stack = QStackedWidget()
        self.list = QListView()
        self.list.setModel(self.model)
        self.list.setAccessibleName("Paquets, Espace pour cocher et Entrée pour les détails")
        self.list.setItemDelegate(PackageDelegate(self))
        self.list.setUniformItemSizes(True)
        self.list.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.list.setMouseTracking(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.list.setSelectionMode(QAbstractItemView.SingleSelection)
        self.list.installEventFilter(self)
        self.stack.addWidget(self.list)
        blank = QWidget()
        empty = layout(blank, margin=16)
        empty.addStretch()
        self.no_rows = label("", "strong", wrap=True, center=True)
        empty.addWidget(self.no_rows)
        self.empty_help = label("", "muted", wrap=True, center=True)
        empty.addWidget(self.empty_help)
        self.recover = button("Effacer la recherche", self.recover_list)
        empty.addWidget(self.recover, 0, Qt.AlignHCenter)
        empty.addStretch()
        self.stack.addWidget(blank)
        results.addWidget(self.stack, 1)
        results.addWidget(rule())
        self.sticky = layout(None, True, margin=(15, 7, 13, 7), spacing=4)
        self.foot_text = FitLabel("", "small")
        self.sticky.addWidget(self.foot_text, 1)
        self.unmark = button("Effacer", self.clear_marks, "link", "Décocher toute la sélection")
        self.sticky.addWidget(self.unmark)
        self.more = button("Détails", self.details_dialog, "primary")
        self.sticky.addWidget(self.more)
        results.addLayout(self.sticky)
        content.addWidget(self.card, 1)
        self.detail = Details(self)
        self.panel = scroll(self.detail, horizontal=False)
        self.panel.setMinimumWidth(310)
        content.addWidget(self.panel)
        self.debounce = QTimer(self)
        self.debounce.setSingleShot(True)
        self.debounce.timeout.connect(self.filter_rows)
        self.search.textChanged.connect(lambda: self.debounce.start(115))
        self.sorter.currentIndexChanged.connect(self.filter_rows)
        self.list.selectionModel().currentChanged.connect(self.selected)
        self.list.doubleClicked.connect(lambda _idx:self.details_dialog())
        self.model.changed.connect(self.selected)
        self.adjust_controls()

    def design(self):
        self.colors = c = palette(self.theme)
        z = self.zoom
        pal = QApplication.palette()
        for group, name in ((QPalette.Text, "text"), (QPalette.WindowText, "text"),
                            (QPalette.Base, "surface"), (QPalette.Window, "bg"),
                            (QPalette.ButtonText, "text"), (QPalette.Button, "surface"),
                            (QPalette.PlaceholderText, "quiet"), (QPalette.Highlight, "active")):
            pal.setColor(group, QColor(c[name]))
        pal.setColor(QPalette.HighlightedText, Qt.white)
        QApplication.setPalette(pal)
        QApplication.instance().setStyleSheet(css(c, z))
        for n in self.nav:
            n.setIcon(icon(n.symbol, c["sidetext"], round(19*z)))
            n.setIconSize(QSize(round(19*z), round(19*z)))
            n.setMinimumHeight(round(43*z))
        self.rail.setFixedWidth(round(238*z))
        self.panel.setFixedWidth(round(323*z))
        for btn, symbol in ((self.menu, "menu"), (self.theme_btn, "sun" if self.theme != "clair" else "moon"),
                           (self.export_btn, "export"), (self.reload_btn, "refresh")):
            btn.setIcon(icon(symbol, c["text"], round(18*z)))
            btn.setIconSize(QSize(round(18*z), round(18*z)))
            btn.setFixedHeight(round(42*z))
            if not btn.text().strip():
                btn.setFixedWidth(round(43*z))
        self.magnify.setIcon(icon("search", c["quiet"], 20))
        self.sorter.setMinimumHeight(round(45*z))
        self.search.setMinimumHeight(round(45*z))
        self.list.doItemsLayout()
        self.adapt()
        self.selected()

    def bindings(self):
        for key, slot in [("Ctrl+F", self.focus_search), ("F5", self.reload),
                         ("Ctrl+E", self.export), ("Ctrl+,", self.preferences),
                         ("Ctrl+Return", lambda:self.preview(self.detail.purge.isChecked())),
                         ("Ctrl+Enter", lambda:self.preview(self.detail.purge.isChecked())),
                         ("Ctrl++", partial(self.scale, 1)), ("Ctrl+=", partial(self.scale, 1)),
                         ("Ctrl+-", partial(self.scale, -1)), ("Ctrl+0", partial(self.scale, 0)),
                         ("F1", lambda:help_dialog(self)), ("Escape", self.escape),
                         ("Ctrl+M", self.drawer_toggle)]:
            QShortcut(QKeySequence(key), self, activated=slot)
        for i in range(8):
            QShortcut(QKeySequence("Alt+"+str(i+1)), self, activated=partial(self.activate_group, i))

    def eventFilter(self, watched, ev):
        if watched is self.list and ev.type() == QEvent.KeyPress:
            if ev.key() in (Qt.Key_Enter, Qt.Key_Return) and not ev.modifiers():
                self.details_dialog()
                return True
            if ev.key() == Qt.Key_A and ev.modifiers() & Qt.ControlModifier:
                self.model.mark_all()
                return True
            if ev.key() == Qt.Key_Space:
                idx = self.list.currentIndex()
                if idx.isValid():
                    self.model.setData(idx, Qt.Unchecked if idx.data(Qt.CheckStateRole) else Qt.Checked,
                                       Qt.CheckStateRole)
                return True
        return super().eventFilter(watched, ev)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "panel"):
            self.adapt()

    def adapt(self):
        width = self.width()/self.zoom
        narrow = width < 875
        self.compact = width < 1030
        self.rail.setVisible(not narrow or self.drawer)
        self.menu.setVisible(narrow)
        if not narrow:
            self.drawer = False
        self.panel.setVisible(not self.compact and bool(self.targets()))
        self.more.setVisible(self.compact)
        self.mode.setVisible(width >= 720)
        self.search.setPlaceholderText("Rechercher…" if width < 720 else
                                      "Rechercher un logiciel, un paquet ou une description…")
        self.export_btn.setText("  Exporter" if width > 965 else "")
        self.export_btn.setMaximumWidth(16777215 if width > 965 else round(43*self.zoom))
        self.export_btn.setMinimumWidth(round((112 if width > 965 else 43)*self.zoom))
        self.theme_btn.setVisible(width > 445)
        self.export_btn.setVisible(width > 390)
        self.sorter.setVisible(width > 485)
        self.context.setVisible(width > 480 or self.job is not None)
        if narrow and self.drawer:
            self.work.hide()
            self.rail.setFixedWidth(self.width())
        else:
            self.work.show()
            self.rail.setFixedWidth(round(238*self.zoom))
        short = self.height()/self.zoom < 640
        pad = 11 if self.compact or short else 26
        self.main.setContentsMargins(pad, pad, pad, pad)
        self.main.setSpacing(8 if short else 15)

    def drawer_toggle(self):
        if self.width()/self.zoom >= 875:
            self.drawer = False
            return
        self.drawer = not self.drawer
        self.adapt()
        (self.nav[self.group] if self.drawer else self.search).setFocus()

    def escape(self):
        if self.drawer:
            self.drawer_toggle()
        elif self.search.text():
            self.search.clear()
        else:
            self.clear_marks()

    def focus_search(self):
        self.drawer = False
        self.adapt()
        self.search.setFocus()
        self.search.selectAll()

    def save_settings(self):
        self.settings.setValue("theme", self.theme)
        self.settings.setValue("zoom", round(self.zoom * 100))
        self.settings.setValue("reduced", self.reduced)
        self.design()

    def preferences(self):
        d = Options(self)
        if d.exec_():
            self.theme = d.theme.currentData()
            self.zoom = d.zoom.currentData()/100
            self.reduced = d.motion.isChecked()
            self.drawer = False
            self.save_settings()

    def toggle_theme(self):
        self.theme = "sombre" if self.theme == "clair" else "clair"
        self.save_settings()

    def scale(self, increment):
        idx = self.SCALES.index(round(self.zoom*100))
        self.zoom = self.SCALES[max(0, min(idx+increment, len(self.SCALES)-1))]/100 if increment else 1
        self.save_settings()

    def activate_group(self, group):
        if self.job:
            return
        self.drawer = False
        if group == 8:
            self.adapt()
            self.show_cache()
            return
        self.group = group
        self.nav[group].setChecked(True)
        self.title.set_value(TITLES[group])
        self.title.setToolTip(EXPLANATION[group])
        self.context.setText(EXPLANATION[group])
        self.search.clear()
        self.model.marked.clear()
        self.detail.purge.setChecked(group == 7)
        self.panel.verticalScrollBar().setValue(0)
        self.sorter.blockSignals(True)
        self.sorter.setCurrentIndex(1 if group == 2 else 0)
        self.sorter.blockSignals(False)
        self.filter_rows()
        self.adapt()
        if not self.reduced and self.isVisible():
            if self.anim is not None:
                self.anim.stop()
                self.clear_effect()
            effect = QGraphicsOpacityEffect(self.stack)
            self.stack.setGraphicsEffect(effect)
            self.anim = QPropertyAnimation(effect, b"opacity", self)
            self.anim.setStartValue(.32)
            self.anim.setEndValue(1.)
            self.anim.setDuration(145)
            self.anim.setEasingCurve(QEasingCurve.OutCubic)
            self.anim.finished.connect(self.clear_effect)
            self.anim.start()

    def clear_effect(self):
        self.stack.setGraphicsEffect(None)
        if self.anim:
            self.anim.deleteLater()
            self.anim = None

    def loaded(self, data):
        self.data = data
        self.demo = data.demo
        self.locked = self.demo or self.readonly
        self.mode.setText("Démonstration" if self.demo else "Lecture seule" if self.locked else "APT local")
        self.setWindowTitle("PaqLift" + (" — Démonstration" if self.demo else " — Lecture seule" if self.locked else ""))
        values = list(data.entries.values())
        self.full_kib = sum(p.kib or 0 for p in values if not p.residual)
        counts = [sum(p.matches(i) for p in values) for i in range(8)]
        for i, count in enumerate(counts):
            self.nav[i].set_count("?" if (i == 6 and not data.orphans_known or i == 3 and not data.marks_known)
                                  else count)
        self.warning.setVisible(bool(data.warnings))
        self.warning.setText(f"{len(data.warnings)} avertissement(s) sur l’inventaire  ·  Consulter")
        self.activate_group(1 if self.group == 0 and not counts[0] else self.group)
        self.adjust_controls()

    def filter_rows(self):
        self.debounce.stop()
        if not self.data:
            return
        old = self.current()
        rows = self.data.filter(self.group, self.search.text(), self.sorter.currentIndex())
        self.model.load(rows)
        self.stack.setCurrentIndex(0 if rows else 1)
        if rows:
            i = next((i for i, p in enumerate(rows) if old and p.key == old.key), 0)
            self.list.setCurrentIndex(self.model.index(i))
            self.list.scrollTo(self.model.index(i), QAbstractItemView.EnsureVisible)
        else:
            self.no_rows.setText("Aucun résultat" if self.search.text() else "Liste vide")
            self.empty_help.setText("Essayez un autre terme ou élargissez la recherche à tous les paquets."
                if self.search.text() else "Aucun paquet trouvé pour cette catégorie.")
            if self.group == 6 and not self.data.orphans_known:
                self.empty_help.setText("APT n’a pas pu déterminer les dépendances inutilisées.")
            if self.group == 3 and not self.data.marks_known:
                self.empty_help.setText("Les marques APT ne sont pas disponibles.")
            self.recover.setText("Effacer la recherche" if self.search.text() else "Tous les paquets")
        self.selected()
        self.adjust_controls()

    def recover_list(self):
        if not self.data:
            self.loaded(demo_catalogue())
        elif self.search.text():
            self.search.clear()
        else:
            self.activate_group(1)

    def current(self):
        idx = self.list.currentIndex()
        if idx.isValid() and idx.row() < len(self.model.rows):
            return self.model.rows[idx.row()]
        return None

    def targets(self):
        if not self.data:
            return []
        if self.model.marked:
            return [self.data.entries[k] for k in sorted(self.model.marked) if k in self.data.entries]
        p = self.current()
        return [p] if p else []

    def selected(self):
        if not hasattr(self, "panel"):
            return
        n = len(self.model.marked)
        count = len(self.model.rows)
        if self.data:
            total = sum(p.kib or 0 for p in self.model.rows)
            extra = "   ·   " + size(total) if count and all(p.kib is not None for p in self.model.rows) else ""
            noun = "application" if self.group == 0 else "paquet"
            self.counter.set_value(f"{count} {noun}" + ("s" if count != 1 else "") + extra)
        picked = "1 paquet coché" if n == 1 else f"{n} paquets cochés"
        self.foot_text.set_value(picked if n else "Espace pour cocher   ·   Entrée pour les détails")
        self.unmark.setVisible(bool(n))
        self.all.setText("Tout décocher" if n else "Tout cocher")
        self.all.setAccessibleName(self.all.text())
        self.more.setText("Sélection" if n else "Détails")
        self.more.setAccessibleName(self.more.text())
        has = bool(self.targets())
        self.more.setEnabled(has and not self.job)
        self.panel.setVisible(not self.compact and has)
        if has:
            self.detail.update_data()

    def toggle_marks(self):
        self.model.mark_all(bool(self.model.marked))

    def clear_marks(self):
        self.model.mark_all(True)

    def show_marked(self):
        items = self.targets()
        d = Sheet(self, "Sélection en cours", 550, 470)
        d.add("Les cases cochées restent sélectionnées dans la catégorie actuelle, "
              "même après une recherche.")
        for p in items:
            d.add(p.key + "   ·   " + size(p.kib))
        d.finish()
        d.exec_()

    def details_dialog(self):
        if not self.targets() or self.job:
            return
        d = Sheet(self, "Détails", 510, 690)
        view = Details(self, True)
        view.purge.setChecked(self.detail.purge.isChecked())
        view.update_data()
        d.body.addWidget(view)
        d.finish()
        if d.exec_():
            self.preview(view.purge.isChecked())

    def warnings(self):
        if self.data:
            message(self, "Inventaire partiel", "Certaines données n’ont pas pu être vérifiées.",
                    "\n\n".join(self.data.warnings))

    def export(self):
        if self.debounce.isActive():
            self.filter_rows()
        if self.job or not self.model.rows:
            return
        name = "PaqLift-demo.csv" if self.demo else "PaqLift-inventaire.csv"
        dest, _ = QFileDialog.getSaveFileName(self, "Exporter les résultats", name, "Fichier CSV (*.csv)")
        if dest:
            try:
                write_csv(dest, self.model.rows)
                message(self, "Export terminé", f"{len(self.model.rows)} ligne(s) enregistrée(s) dans {dest}")
            except OSError as exc:
                message(self, "Export impossible", str(exc))

    def adjust_controls(self):
        idle = not self.job
        for widget in [*self.nav[:9], self.search, self.sorter, self.reload_btn, self.list,
                       self.detail.preview, self.unmark, self.more, self.detail.purge]:
            widget.setEnabled(idle)
        self.export_btn.setEnabled(idle and bool(self.model.rows))
        self.all.setEnabled(idle and bool(self.model.rows or self.model.marked))
        if idle:
            self.selected()

    def run(self, title, task, done, failed=None):
        if self.job:
            return
        self.job = Worker(task)
        self.then, self.fail = done, failed
        self.context.setText(title)
        self.context.show()
        self.progress.setVisible(not self.reduced)
        self.adjust_controls()
        self.job.finished.connect(self.completed)
        self.job.start()

    def completed(self):
        job, self.job = self.job, None
        self.progress.hide()
        self.context.setText(EXPLANATION[self.group])
        self.adapt()
        self.adjust_controls()
        job.deleteLater()
        if job.error:
            if self.fail:
                self.fail(job.error)
            else:
                message(self, "Opération impossible", "Voici le détail renvoyé par le système.", job.error)
        else:
            self.then(job.result)

    def reload(self):
        if self.job:
            return
        if self.demo:
            self.loaded(demo_catalogue())
        else:
            self.run("Lecture des paquets et des dépendances…", scan, self.loaded, self.unavailable)

    def unavailable(self, reason):
        self.data = None
        self.model.marked.clear()
        self.model.load([])
        self.stack.setCurrentIndex(1)
        self.warning.hide()
        for item in self.nav[:8]:
            item.set_count("?")
        self.no_rows.setText("Inventaire indisponible")
        self.empty_help.setText(reason[:320])
        self.empty_help.setToolTip(reason)
        self.recover.setText("Découvrir la démonstration")
        self.counter.set_value("Échec de lecture")
        self.adjust_controls()

    def preview(self, purge):
        if self.debounce.isActive():
            self.filter_rows()
        if self.job or not self.targets():
            return
        data, keys = self.data, [p.key for p in self.targets()]
        purge = purge or self.group == 7
        self.run("Simulation des changements…", partial(simulate, data, keys, purge),
                 lambda plan:self.review(data, plan, purge))

    def review(self, data, plan, purge):
        dialog = Review(self, data, plan, purge, self.locked)
        if dialog.exec_() and dialog.approvable and dialog.agree.isChecked():
            action = "purge" if purge else "remove"
            self.execute(action, tr.token(data, plan, action), plan.requested)

    def show_cache(self):
        if self.job:
            return
        try:
            state = tr.CacheState(3, 86016, "") if self.demo else tr.cache_state()
        except tr.ReadError as exc:
            message(self, "Cache APT", str(exc))
            return
        if clean_dialog(self, state):
            self.execute("clean", state.signature, [])

    def execute(self, action, signature, keys):
        if self.locked or not self.data or self.data.demo:
            return
        def result(text, ok=True):
            message(self, "Opération terminée" if ok else "Opération interrompue",
                    "APT a terminé. L’inventaire va être actualisé." if ok else
                    "Consultez le détail et vérifiez l’inventaire après actualisation.", text)
            self.reload()
        self.run("Authentification et exécution par APT. Gardez cette fenêtre ouverte.",
                 partial(tr.apply, action, signature, keys, read_only=self.locked),
                 result, lambda error:result(error, False))

    def closeEvent(self, event):
        if self.job:
            event.ignore()
            self.context.setText("Une opération est en cours. Attendez la fin avant de fermer.")
            return
        super().closeEvent(event)


def application():
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps)
    app = QApplication(["paqlift"])
    app.setApplicationName("PaqLift")
    app.setApplicationVersion(VERSION)
    app.setDesktopFileName("uninstallpro")
    app.setStyle("Fusion")
    app.setWindowIcon(QIcon(str(LOGO)))
    QIcon.setThemeSearchPaths(list(dict.fromkeys(QIcon.themeSearchPaths()+["/usr/share/icons"])))
    if not QIcon.themeName():
        QIcon.setThemeName("breeze" if Path("/usr/share/icons/breeze").is_dir() else "hicolor")
    return app


def main():
    opts = argparse.ArgumentParser(description="Explorer les logiciels APT et vérifier les retraits.")
    opts.add_argument("--demo", action="store_true", help="Découvrir des paquets fictifs sans accès à APT")
    opts.add_argument("--lecture-seule", action="store_true", help="Désactiver toute modification")
    opts.add_argument("--version", action="version", version="PaqLift "+VERSION)
    args = opts.parse_args()
    if os.geteuid() == 0 and not args.demo:
        opts.error("Lancez PaqLift depuis votre session utilisateur, sans sudo.")
    app = application()
    gui = Window(args.demo, args.lecture_seule)
    bounds = app.primaryScreen().availableGeometry()
    gui.resize(min(1240, bounds.width()-36), min(830, bounds.height()-62))
    gui.show()
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
