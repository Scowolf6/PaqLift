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

from PyQt5.QtCore import (Qt, QSize, QTimer, QSettings, QEvent, QPropertyAnimation,
                          QEasingCurve)
from PyQt5.QtGui import QPixmap, QIcon, QKeySequence, QColor, QPalette
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QFrame, QCheckBox,
                             QShortcut, QComboBox, QLineEdit, QDialog, QListView, QFileDialog,
                             QAbstractItemView, QProgressBar, QStackedWidget, QGraphicsOpacityEffect,
                             QButtonGroup)

import transaction as tr
import desktop
import lang
import insights
from lang import t
from catalogue import GROUPS, demo_catalogue, scan, simulate, size
from dialogs import Options, Sheet, Review, message, clean_dialog, help_dialog, write_csv
from widgets import (Worker, layout, label, button, scroll, frame, rule, NavButton, FitLabel,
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


class Details(QFrame):
    def __init__(self, win, popup=False):
        super().__init__()
        self.setObjectName("sheet")
        self.win, self.popup = win, popup
        box = layout(self, margin=(19, 17, 19, 17), spacing=10)
        cap = layout(None, True)
        self.kind = label(t("FICHE DU PAQUET", "PACKAGE DETAILS"), "legend")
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
        self.picked = button(t("Voir la sélection", "View selection"), win.show_marked, "link")
        box.addWidget(self.picked)
        box.addSpacing(4)
        box.addWidget(rule())
        self.fields = []
        for key in (t("Paquet", "Package"), "Version", "Architecture", t("Taille installée", "Installed size")):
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
        self.meter.setAccessibleName(t("Part de la taille cumulée des paquets installés", "Share of the total size of installed packages"))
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
        self.purge = QCheckBox(t("Purger les configurations", "Purge settings"))
        self.purge.setToolTip(t("Inclure les fichiers de configuration système gérés par dpkg.", "Include system configuration files managed by dpkg."))
        self.purge.toggled.connect(self.set_caption)
        box.addWidget(self.purge)
        self.preview = button(t("Simuler le retrait", "Preview removal"), self.begin, "primary")
        self.preview.setIcon(icon("eye", "#ffffff", 19))
        self.preview.setIconSize(QSize(19, 19))
        box.addWidget(self.preview)

    def set_caption(self):
        text = t("Simuler la purge", "Preview purge") if self.purge.isChecked() else t("Simuler le retrait", "Preview removal")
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
        self.kind.setText(t("SÉLECTION", "SELECTION") if many else t("FICHE DU PAQUET", "PACKAGE DETAILS"))
        self.flag.setText(t(f"{n} paquets", f"{n} packages") if many else (t("Protégé", "Protected") if p.safeguard else
                         t("Résidu", "Residual") if p.residual else p.flag))
        self.flag.setToolTip(p.reason if not many else t("Paquets cochés", "Checked packages"))
        px = round(76*z)
        pm = QPixmap(str(LOGO)) if many else app_pixmap(p.icon, p.section, p.name, px)
        self.pic.setPixmap(pm.scaled(px, px, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        self.pic.setAccessibleName(t("Sélection multiple", "Multiple selection") if many else p.name)
        self.title.set_value(t("Retrait groupé", "Batch removal") if many else p.name)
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
            portion = (f"{points/10:.1f}".replace(".", t(",", ".")) if points or not total else t("< 0,1", "< 0.1")) + " %"
            self.share_caption.set_value(portion + t(" du volume installé (", " of installed size (") + size(full) + ")")
            self.meter.setAccessibleDescription(self.share_caption.value)
            self.tween.stop()
            if self.win.reduced or not self.isVisible():
                self.meter.setValue(points)
            else:
                self.tween.setStartValue(self.meter.value())
                self.tween.setEndValue(points)
                self.tween.start()
        protected = any(x.safeguard for x in members)
        self.reason.setText((t("La sélection contient un composant protégé. Son retrait sera bloqué.", "The selection includes a protected component. Removal will be blocked.")
                             if protected else t("La simulation inclut toutes les cases cochées, "
                             "même celles masquées par le filtre.", "The preview includes all checked packages, even those hidden by the filter.")) if many else p.reason)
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
        lang.set_language(self.settings.value("language", "fr"))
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
        self.open_tools_on_load = False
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
        rail = layout(self.sidebar, margin=(13, 19, 13, 12), spacing=3)
        brand = layout(None, True, margin=(7, 0, 4, 10), spacing=9)
        logo = label()
        logo.setPixmap(QPixmap(str(LOGO)).scaled(43, 43, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        brand.addWidget(logo)
        brand.addWidget(label("PaqLift", "brand"))
        brand.addStretch()
        brand.addWidget(label("v5.0", "version"), 0, Qt.AlignVCenter)
        rail.addLayout(brand)
        self.tools_nav = []
        for text, key, page_id in [(t("Outils et stockage", "Tools & storage"), "drive", 0),
                                    ("Snap & Flatpak", "box", 1)]:
            item = NavButton(text, key, self, partial(self.tools, page_id), False)
            self.tools_nav.append(item)
            rail.addWidget(item)
        self.nav_group = QButtonGroup(self)
        for i, title in enumerate((*GROUPS, t("Cache APT", "APT cache"))):
            if i in (0, 6):
                rail.addSpacing(9)
                head = label(t("EXPLORER", "EXPLORE") if not i else t("NETTOYAGE", "CLEAN UP"), "section")
                head.setContentsMargins(12, 0, 0, 6)
                rail.addWidget(head)
            nav = NavButton(lang.caption(title), NAV[i], self, partial(self.activate_group, i), i != 8)
            nav.setToolTip(lang.caption(EXPLANATION[i]) if i < 8 else t("Examiner les archives téléchargées par APT", "Review downloaded APT archives"))
            if i < 8:
                self.nav_group.addButton(nav, i)
            self.nav.append(nav)
            rail.addWidget(nav)
        self.nav[0].setChecked(True)
        rail.addStretch()
        rail.addSpacing(12)
        rail.addWidget(frame("divider"))
        rail.addSpacing(7)
        for text, name, slot in ((t("Accessibilité", "Accessibility"), "access", self.preferences),
                               (t("Aide et raccourcis", "Help and shortcuts"), "help", lambda: help_dialog(self))):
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
        self.menu = button("", self.drawer_toggle, tip=t("Ouvrir ou fermer les catégories", "Toggle categories"))
        head.addWidget(self.menu)
        self.title = FitLabel("Applications", "big")
        head.addWidget(self.title, 1)
        self.mode = label(t("Démonstration", "Demo") if self.demo else t("Lecture seule", "Read only") if self.readonly else t("APT local", "Local APT"), "mint")
        head.addWidget(self.mode, 0, Qt.AlignVCenter)
        self.reload_btn = button("", self.reload, tip=t("Actualiser la liste (F5)", "Refresh list (F5)"))
        self.theme_btn = button("", self.toggle_theme, tip=t("Changer de thème", "Change theme"))
        self.export_btn = button(t("  Exporter", "  Export"), self.export, tip=t("Exporter les résultats au format CSV (Ctrl + E)", "Export results to CSV (Ctrl + E)"))
        for btn in (self.theme_btn, self.reload_btn, self.export_btn):
            head.addWidget(btn)
        self.main.addLayout(head)
        self.context = label(lang.caption(EXPLANATION[0]), "muted", wrap=True)
        self.main.addWidget(self.context)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setRange(0, 0)
        self.progress.setFixedHeight(4)
        self.progress.hide()
        self.main.addWidget(self.progress)
        self.warning = button(t("Voir les avertissements", "Show warnings"), self.warnings, "link")
        self.warning.hide()
        self.main.addWidget(self.warning, 0, Qt.AlignLeft)
        bar = layout(None, True, spacing=12)
        self.search = QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.search.setAccessibleName(t("Rechercher dans la catégorie", "Search category"))
        self.search.setPlaceholderText(t("Rechercher un logiciel, un paquet ou une description…", "Search for an application, package or description…"))
        self.magnify = self.search.addAction(QIcon(), QLineEdit.LeadingPosition)
        self.magnify.triggered.connect(self.focus_search)
        self.search.setMinimumWidth(80)
        self.search.setToolTip(t("Rechercher dans cette catégorie (Ctrl + F)", "Search this category (Ctrl + F)"))
        self.search.setTextMargins(5, 0, 0, 0)
        bar.addWidget(self.search, 1)
        self.sorter = QComboBox()
        self.sorter.setAccessibleName(t("Trier la liste", "Sort list"))
        self.sorter.addItems([t("Nom (A – Z)", "Name (A – Z)"), t("Taille décroissante", "Largest first"), t("Nom du paquet", "Package name")])
        bar.addWidget(self.sorter)
        self.main.addLayout(bar)
        content = layout(None, True, spacing=19)
        self.main.addLayout(content, 1)
        self.card = frame()
        results = layout(self.card, margin=(1, 1, 1, 2), spacing=0)
        count_row = layout(None, True, margin=(16, 8, 12, 8), spacing=5)
        self.counter = FitLabel(t("Lecture de l’inventaire…", "Reading inventory…"), "strong")
        count_row.addWidget(self.counter, 1)
        self.all = button(t("Tout cocher", "Check all"), self.toggle_marks, "link", t("Cocher tous les résultats (Ctrl + A)", "Check all results (Ctrl + A)"))
        count_row.addWidget(self.all)
        results.addLayout(count_row)
        results.addWidget(rule())
        self.stack = QStackedWidget()
        self.list = QListView()
        self.list.setModel(self.model)
        self.list.setAccessibleName(t("Paquets, Espace pour cocher et Entrée pour les détails", "Packages, Space to check and Enter for details"))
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
        self.recover = button(t("Effacer la recherche", "Clear search"), self.recover_list)
        empty.addWidget(self.recover, 0, Qt.AlignHCenter)
        empty.addStretch()
        self.stack.addWidget(blank)
        results.addWidget(self.stack, 1)
        results.addWidget(rule())
        self.sticky = layout(None, True, margin=(15, 7, 13, 7), spacing=4)
        self.foot_text = FitLabel("", "small")
        self.sticky.addWidget(self.foot_text, 1)
        self.unmark = button(t("Effacer", "Clear"), self.clear_marks, "link", t("Décocher toute la sélection", "Clear selection"))
        self.sticky.addWidget(self.unmark)
        self.more = button(t("Détails", "Details"), self.details_dialog, "primary")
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
        for n in self.nav+self.tools_nav:
            n.setIcon(icon(n.symbol, c["sidetext"], round(19*z)))
            n.setIconSize(QSize(round(19*z), round(19*z)))
            n.setMinimumHeight(round(38*z))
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
        for key, slot in [("Ctrl+T", self.tools), ("Ctrl+F", self.focus_search), ("F5", self.reload),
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
        self.search.setPlaceholderText(t("Rechercher…", "Search…") if width < 720 else
                                      t("Rechercher un logiciel, un paquet ou une description…", "Search for an application, package or description…"))
        self.export_btn.setText(t("  Exporter", "  Export") if width > 965 else "")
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

    def tools(self, page=0):
        if self.job:
            return
        self.drawer = False
        self.adapt()
        from workshop import Workshop
        dialog = Workshop(self, page)
        dialog.exec_()
        if dialog.changed:
            self.reload()
        dialog.deleteLater()

    def preferences(self):
        if self.job:
            return
        d = Options(self)
        if d.exec_():
            self.theme = d.theme.currentData()
            self.zoom = d.zoom.currentData()/100
            self.reduced = d.motion.isChecked()
            self.drawer = False
            self.save_settings()
            new_language = d.language.currentData()
            if new_language != lang.language:
                self.settings.setValue("language", new_language)
                self.settings.sync()
                QApplication.exit(55)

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
        self.title.set_value(lang.caption(TITLES[group]))
        self.title.setToolTip(lang.caption(EXPLANATION[group]))
        self.context.setText(lang.caption(EXPLANATION[group]))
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
        self.mode.setText(t("Démonstration", "Demo") if self.demo else t("Lecture seule", "Read only") if self.locked else t("APT local", "Local APT"))
        self.setWindowTitle("PaqLift" + (t(" — Démonstration", " — Demo") if self.demo else t(" — Lecture seule", " — Read only") if self.locked else ""))
        values = list(data.entries.values())
        self.full_kib = sum(p.kib or 0 for p in values if not p.residual)
        counts = [sum(p.matches(i) for p in values) for i in range(8)]
        for i, count in enumerate(counts):
            self.nav[i].set_count("?" if (i == 6 and not data.orphans_known or i == 3 and not data.marks_known)
                                  else count)
        self.warning.setVisible(bool(data.warnings))
        self.warning.setText(t(f"{len(data.warnings)} avertissement(s) sur l’inventaire  ·  Consulter", f"Inventory warnings ({len(data.warnings)})  ·  Review"))
        self.activate_group(1 if self.group == 0 and not counts[0] else self.group)
        self.adjust_controls()
        self.maybe_open_tools()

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
            self.no_rows.setText(t("Aucun résultat", "No results") if self.search.text() else t("Liste vide", "Empty list"))
            self.empty_help.setText(t("Essayez un autre terme ou élargissez la recherche à tous les paquets.", "Try another term or expand your search to all packages.")
                if self.search.text() else t("Aucun paquet trouvé pour cette catégorie.", "No packages found in this category."))
            if self.group == 6 and not self.data.orphans_known:
                self.empty_help.setText(t("APT n’a pas pu déterminer les dépendances inutilisées.", "APT could not identify unused dependencies."))
            if self.group == 3 and not self.data.marks_known:
                self.empty_help.setText(t("Les marques APT ne sont pas disponibles.", "APT marks are unavailable."))
            self.recover.setText(t("Effacer la recherche", "Clear search") if self.search.text() else t("Tous les paquets", "All packages"))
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
            noun = "application" if self.group == 0 else t("paquet", "package")
            self.counter.set_value(f"{count} {noun}" + ("s" if count != 1 else "") + extra)
        picked = t("1 paquet coché", "1 package checked") if n == 1 else t(f"{n} paquets cochés", f"{n} packages checked")
        self.foot_text.set_value(picked if n else t("Espace pour cocher   ·   Entrée pour les détails", "Space to check   ·   Enter for details"))
        self.unmark.setVisible(bool(n))
        self.all.setText(t("Tout décocher", "Uncheck all") if n else t("Tout cocher", "Check all"))
        self.all.setAccessibleName(self.all.text())
        self.more.setText(t("Sélection", "Selection") if n else t("Détails", "Details"))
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
        d = Sheet(self, t("Sélection en cours", "Current selection"), 550, 470)
        d.add(t("Les cases cochées restent sélectionnées dans la catégorie actuelle, "
              "même après une recherche.", "Checked items stay selected in this category, even after a search."))
        for p in items:
            d.add(p.key + "   ·   " + size(p.kib))
        d.finish()
        d.exec_()

    def details_dialog(self):
        if not self.targets() or self.job:
            return
        d = Sheet(self, t("Détails", "Details"), 510, 690)
        view = Details(self, True)
        view.purge.setChecked(self.detail.purge.isChecked())
        view.update_data()
        d.body.addWidget(view)
        d.finish()
        if d.exec_():
            self.preview(view.purge.isChecked())

    def warnings(self):
        if self.data:
            message(self, t("Inventaire partiel", "Partial inventory"), t("Certaines données n’ont pas pu être vérifiées.", "Some data could not be verified."),
                    "\n\n".join(self.data.warnings))

    def export(self):
        if self.debounce.isActive():
            self.filter_rows()
        if self.job or not self.model.rows:
            return
        name = "PaqLift-demo.csv" if self.demo else t("PaqLift-inventaire.csv", "PaqLift-inventory.csv")
        dest, _ = QFileDialog.getSaveFileName(self, t("Exporter les résultats", "Export results"), name, t("Fichier CSV (*.csv)", "CSV file (*.csv)"))
        if dest:
            try:
                write_csv(dest, self.model.rows)
                message(self, t("Export terminé", "Export complete"), t(f"{len(self.model.rows)} ligne(s) enregistrée(s) dans {dest}", f"Saved {len(self.model.rows)} row(s) to {dest}"))
            except OSError as exc:
                message(self, t("Export impossible", "Export failed"), str(exc))

    def adjust_controls(self):
        idle = not self.job
        for widget in [*self.nav[:10], *self.tools_nav, self.search, self.sorter, self.reload_btn, self.list,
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
        self.context.setText(lang.caption(EXPLANATION[self.group]))
        self.adapt()
        self.adjust_controls()
        job.deleteLater()
        if job.error:
            if self.fail:
                self.fail(job.error)
            else:
                message(self, t("Opération impossible", "Operation failed"), t("Voici le détail renvoyé par le système.", "The system returned these details."), job.error)
        else:
            self.then(job.result)

    def maybe_open_tools(self):
        if self.open_tools_on_load:
            self.open_tools_on_load = False
            QTimer.singleShot(0, self.tools)

    def reload(self):
        if self.job:
            return
        if self.demo:
            self.loaded(demo_catalogue())
        else:
            self.run(t("Lecture des paquets et des dépendances…", "Reading packages and dependencies…"), scan, self.loaded, self.unavailable)

    def unavailable(self, reason):
        self.data = None
        self.model.marked.clear()
        self.model.load([])
        self.stack.setCurrentIndex(1)
        self.warning.hide()
        for item in self.nav[:8]:
            item.set_count("?")
        self.no_rows.setText(t("Inventaire indisponible", "Inventory unavailable"))
        self.empty_help.setText(reason[:320])
        self.empty_help.setToolTip(reason)
        self.recover.setText(t("Découvrir la démonstration", "Try the demo"))
        self.counter.set_value(t("Échec de lecture", "Read failed"))
        self.adjust_controls()
        self.maybe_open_tools()

    def preview(self, purge):
        if self.debounce.isActive():
            self.filter_rows()
        if self.job or not self.targets():
            return
        data, keys = self.data, [p.key for p in self.targets()]
        purge = purge or self.group == 7
        self.run(t("Simulation des changements…", "Simulating changes…"), partial(simulate, data, keys, purge),
                 lambda plan:self.review(data, plan, purge))

    def review(self, data, plan, purge):
        dialog = Review(self, data, plan, purge, self.locked)
        if dialog.exec_() and dialog.approvable and dialog.agree.isChecked():
            action = "purge" if purge else "remove"
            affected = [insights.from_apt(data.entries[k]) for _, k in plan.changes]
            self.execute(action, tr.token(data, plan, action), plan.requested, affected)

    def show_cache(self):
        if self.job:
            return
        try:
            state = tr.CacheState(3, 86016, "") if self.demo else tr.cache_state()
        except tr.ReadError as exc:
            message(self, t("Cache APT", "APT cache"), str(exc))
            return
        if clean_dialog(self, state):
            self.execute("clean", state.signature, [])

    def execute(self, action, signature, keys, affected=None):
        if self.locked or not self.data or self.data.demo:
            return
        def result(text, ok=True):
            if affected:
                warning = insights.record(action, affected, ok)
                if warning:
                    text += "\n"+warning
            message(self, t("Opération terminée", "Operation completed") if ok else t("Opération interrompue", "Operation interrupted"),
                    t("APT a terminé. L’inventaire va être actualisé.", "APT has finished. The inventory will refresh.") if ok else
                    t("Consultez le détail et vérifiez l’inventaire après actualisation.", "Review the details and check the refreshed inventory."), text)
            self.reload()
        self.run(t("Authentification et exécution par APT. Gardez cette fenêtre ouverte.", "Authenticating and running APT. Keep this window open."),
                 partial(tr.apply, action, signature, keys, read_only=self.locked),
                 result, lambda error:result(error, False))

    def closeEvent(self, event):
        if self.job:
            event.ignore()
            self.context.setText(t("Une opération est en cours. Attendez la fin avant de fermer.", "An operation is running. Wait for it to finish before closing."))
            return
        super().closeEvent(event)


def application():
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps)
    app = QApplication(["paqlift"])
    app.setApplicationName("PaqLift")
    app.setApplicationVersion(VERSION)
    app.setDesktopFileName("paqlift")
    app.setStyle("Fusion")
    app.setWindowIcon(QIcon(str(LOGO)))
    QIcon.setThemeSearchPaths(list(dict.fromkeys(QIcon.themeSearchPaths()+["/usr/share/icons"])))
    if not QIcon.themeName():
        QIcon.setThemeName("breeze" if Path("/usr/share/icons/breeze").is_dir() else "hicolor")
    return app


def main():
    opts = argparse.ArgumentParser(description="Explorer les logiciels APT et vérifier les retraits.")
    opts.add_argument("--outils", "--tools", action="store_true", help="Open tools / ouvrir les outils")
    opts.add_argument("--lang", choices=("fr", "en"), help="Français ou anglais")
    opts.add_argument("--demo", action="store_true", help="Découvrir des paquets fictifs sans accès à APT")
    opts.add_argument("--lecture-seule", action="store_true", help="Désactiver toute modification")
    opts.add_argument("--version", action="version", version="PaqLift "+VERSION)
    args = opts.parse_args()
    if os.geteuid() == 0 and not args.demo:
        opts.error("Lancez PaqLift depuis votre session utilisateur, sans sudo.")
    app = application()
    settings = QSettings("PaqLift", "PaqLift")
    if args.lang:
        settings.setValue("language", args.lang)
    if not args.demo and not args.lecture_seule and Path(__file__).resolve().parent == tr.LIB:
        QTimer.singleShot(500, desktop.create_once)
    while True:
        gui = Window(args.demo, args.lecture_seule, settings)
        bounds = app.primaryScreen().availableGeometry()
        gui.resize(min(1240, bounds.width()-36), min(830, bounds.height()-62))
        gui.show()
        if args.outils:
            if args.demo:
                QTimer.singleShot(0, gui.tools)
            else:
                gui.open_tools_on_load = True
            args.outils = False
        state = app.exec_()
        if state != 55:
            return state
        gui.hide()
        gui.deleteLater()
        app.processEvents()


if __name__ == "__main__":
    sys.exit(main())
