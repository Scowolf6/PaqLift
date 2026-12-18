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
                             QShortcut, QComboBox, QLineEdit, QDialog, QListView, QFileDialog, QMenu,
                             QAbstractItemView, QProgressBar, QStackedWidget, QGraphicsOpacityEffect,
                             QButtonGroup, QSizePolicy)

import transaction as tr
import desktop
import lang
import insights
import metrics
import receipts
import sources
from dashboard import Dashboard
from lang import t
from chronology import date_text
from catalogue import GROUPS, demo_catalogue, simulate, size
from dialogs import local_review, Options, Sheet, Review, message, clean_dialog, help_dialog, write_csv
from widgets import (Worker, layout, label, button, scroll, frame, rule, NavButton, FitLabel,
                     PackageDelegate, PackageModel)
from style import VERSION, LOGO, palette, css, icon, app_pixmap

EXPLANATION = (
    "Toutes les sources. Le signe ≈ indique une date estimée.",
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
        if popup:
            self.setMinimumHeight(max(300, min(540, win.height()-210)))
        outer = layout(self, margin=(1, 1, 1, 12), spacing=6)
        info = QWidget()
        box = layout(info, margin=(16, 13, 16, 7), spacing=8)
        self.scroller = scroll(info, horizontal=False)
        self.scroller.setMinimumHeight(45)
        outer.addWidget(self.scroller, 1)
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
        self.local_item = None
        for key in (t("Paquet", "Package"), "Version", "Architecture", t("Taille installée", "Installed size"),
                    t("Installation", "Installed")):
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
        outer.addWidget(rule())
        controls = layout(None, margin=(13, 0, 13, 0), spacing=6)
        outer.addLayout(controls)
        controls.addWidget(self.purge)
        self.preview = button(t("Simuler le retrait", "Preview removal"), self.begin, "primary")
        self.preview.setIcon(icon("eye", "#ffffff", 19))
        self.preview.setIconSize(QSize(19, 19))
        controls.addWidget(self.preview)

    def set_caption(self):
        text = t("Simuler la purge", "Preview purge") if self.purge.isChecked() else t("Simuler le retrait", "Preview removal")
        if self.local_item:
            text = (t("Examiner le retrait", "Review removal") if self.local_item.installation
                    else t("Voir le lanceur", "View launcher"))
            if isinstance(self.local_item, sources.Source):
                source = self.local_item
                text = t("Voir les détails", "View details")
                if source.kind in ("snap", "flatpak") and not source.payload.protected:
                    text = t("Examiner le retrait", "Review removal")
                if source.kind in ("appimage","tool") and source.payload.kind in ("AppImage","Local"):
                    text = t("Examiner le fichier", "Review file")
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
        self.local_item = p.local if not many else None
        self.kind.setText(t("SÉLECTION", "SELECTION") if many else t("FICHE DU PAQUET", "PACKAGE DETAILS"))
        if self.local_item:
            self.kind.setText(t("APPLICATION", "APPLICATION"))
        self.flag.setText(t(f"{n} paquets", f"{n} packages") if many else (t("Protégé", "Protected") if p.safeguard else
                         t("Résidu", "Residual") if p.residual else p.flag))
        if self.local_item:
            self.flag.setText(p.origin.split(" · ")[0])
        self.flag.setToolTip(p.reason if not many else t("Paquets cochés", "Checked packages"))
        px = round((52 if self.win.height()/z < 750 else 68)*z)
        pm = QPixmap(str(LOGO)) if many else app_pixmap(p.icon, p.section, p.name, px)
        self.pic.setPixmap(pm.scaled(px, px, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        self.pic.setAccessibleName(t("Sélection multiple", "Multiple selection") if many else p.name)
        self.title.set_value(t("Retrait groupé", "Batch removal") if many else p.name)
        des = ", ".join(x.name for x in members[:3]) + ("…" if n > 3 else "") if many else p.summary
        self.description.setText(des[:180] + ("…" if len(des) > 180 else ""))
        self.description.setToolTip(des)
        self.picked.setVisible(bool(self.win.model.marked))
        total = sum(x.kib for x in members) if all(x.kib is not None for x in members) else None
        values = [p.key, p.version, p.arch, size(total), date_text(p)]
        self.fields[0][1].setText(t("Source", "Source") if self.local_item else t("Paquet", "Package"))
        self.fields[2][1].setText(t("Dossier", "Folder") if self.local_item else "Architecture")
        if isinstance(self.local_item, sources.Source):
            values[0] = p.origin
            values[2] = self.local_item.identity
            self.fields[2][1].setText(t("Identifiant", "Identifier") if p.channel in ("snap","flatpak") else t("Chemin", "Path"))
        elif self.local_item:
            values[0] = (t("Reçu local", "Local receipt") if self.local_item.installation
                         else t("Lanceur personnel", "User launcher"))
            values[2] = str(self.local_item.folder)
        for i, (_, k, v) in enumerate(self.fields):
            v.set_value(values[i])
            v.setVisible(not many or i == 3)
            k.setVisible(not many or i == 3)
        self.fields[4][2].setToolTip(date_text(p) if not p.installed else date_text(p) + " · " + (
            t("Date estimée du fichier local", "Estimated from local file") if p.estimated else
            t("Dernière installation dans les journaux dpkg", "Last install in dpkg logs")))
        full = self.win.full_kib
        self.share.setVisible(bool(full and total is not None and not self.local_item))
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
        if not many and p.key in self.win.data.duplicates:
            self.reason.setText(t("Plusieurs installations possibles. Vérifiez la source. ",
                                  "Possible duplicate. Check the source. ") + self.reason.text())
        self.purge.setVisible(not self.local_item)
        self.purge.setEnabled(not p.residual and not self.local_item)
        if p.residual:
            self.purge.setChecked(True)
        self.set_caption()


class Window(QMainWindow):
    SCALES = [100, 110, 125, 150, 175, 200]

    def __init__(self, demo=False, read_only=False, settings=None, auto=True, overview=True):
        super().__init__()
        self.setWindowTitle("PaqLift")
        self.setWindowIcon(QIcon(str(LOGO)))
        self.settings = settings or QSettings("PaqLift", "PaqLift")
        lang.set_language(self.settings.value("language", "fr"))
        self.theme = str(self.settings.value("theme", "sombre"))
        if self.theme not in ("clair", "sombre", "contraste"):
            self.theme = "sombre"
        percent = self.settings.value("zoom", 100, type=int)
        self.zoom = percent/100 if percent in self.SCALES else 1.0
        self.reduced = self.settings.value("reduced", False, type=bool)
        self.demo, self.readonly = demo, read_only or not tr.installed()
        self.locked = self.demo or self.readonly
        self.job, self.data, self.group, self.compact, self.drawer = None, None, 0, False, False
        self.anim = None
        self.notify_updates = self.settings.value("notify_updates",False,type=bool)
        self.checked_once = False
        self.open_tools_on_load = False
        self.on_home = overview
        self.collapsed = False
        self.full_kib = 0
        self.accent = self.settings.value("accent", "mint")
        self.colors = palette(self.theme, self.accent)
        self.has_local = False
        self.source = "all"
        self.grid = self.settings.value("grid", False, type=bool)
        self.grid_showing = False
        self.model = PackageModel()
        self.nav = {}
        self.setMinimumSize(420, 340)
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
        rail = layout(self.sidebar, margin=(13, 17, 13, 13), spacing=4)
        brand = layout(None, True, margin=(6, 0, 0, 12), spacing=8)
        self.logo = label()
        brand.addWidget(self.logo)
        brand.addWidget(label("PaqLift", "brand"))
        brand.addStretch()
        self.collapse_btn = button("", self.drawer_toggle, "plain", t("Réduire le menu", "Collapse menu"))
        brand.addWidget(self.collapse_btn)
        rail.addLayout(brand)
        self.quick = NavButton(t("Rechercher…", "Search…"), "search", self, self.search_all, False)
        self.quick.setProperty("role", "find")
        self.quick.set_count("Ctrl K")
        self.quick.setToolTip(t("Rechercher un paquet ou une application locale (Ctrl + K)",
                                "Search packages and local apps (Ctrl + K)"))
        rail.addWidget(self.quick)
        self.nav_group = QButtonGroup(self)
        self.tools_nav = []
        def section(title):
            head = label(title, "section")
            head.setContentsMargins(10, 17, 0, 5)
            rail.addWidget(head)

        def tool(text, key, page_id):
            item = NavButton(text, key, self, partial(self.tools, page_id), False)
            self.tools_nav.append(item)
            rail.addWidget(item)
            return item

        for i, title, symbol in [(0, "Applications", "apps"), (1, t("Paquets APT", "APT packages"), "box"),
                               (6, t("Nettoyage", "Clean up"), "brush")]:
            nav = NavButton(title, symbol, self, partial(self.activate_group, i))
            nav.setToolTip(lang.caption(EXPLANATION[i]) if i != 6 else
                            t("Dépendances, configurations et cache APT", "Dependencies, settings and APT cache"))
            self.nav_group.addButton(nav, i)
            self.nav[i] = nav
        section(t("Catalogue", "Catalog"))
        self.home_button = NavButton(t("Tableau de bord", "Dashboard"), "overview", self, self.home)
        self.nav_group.addButton(self.home_button, 10)
        rail.addWidget(self.home_button)
        rail.addWidget(self.nav[0])
        rail.addWidget(self.nav[1])
        section(t("Gestion", "Management"))
        tool(t("Stockage", "Storage"), "drive", 0)
        tool(t("Historique", "History"), "history", 2)
        rail.addWidget(self.nav[6])
        tool(t("Tous les outils", "All tools"), "tools", 0)
        rail.addStretch()
        rail.addSpacing(12)
        self.update_nav = tool(t("Mises à jour", "Updates"), "export", 6)
        self.update_nav.set_count("v"+VERSION.rsplit(".", 1)[0])
        rail.addSpacing(6)
        rail.addWidget(frame("divider"))
        rail.addSpacing(6)
        for text, name, slot in [(t("Préférences", "Preferences"), "gear", self.preferences),
                               (t("Aide et raccourcis", "Help and shortcuts"), "help", lambda:help_dialog(self))]:
            item = NavButton(text, name, self, slot, False)
            rail.addWidget(item)
            self.tools_nav.append(item)
        self.home_button.setChecked(self.on_home)
        self.nav[0].setChecked(not self.on_home)
        self.rail = scroll(self.sidebar, "nav", False)
        self.rail.setFocusPolicy(Qt.NoFocus)
        page.addWidget(self.rail)
        self.work = QWidget()
        self.work.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.main = layout(self.work, margin=(29, 26, 29, 23), spacing=18)
        page.addWidget(self.work, 1)
        head = layout(None, True, spacing=10)
        self.menu = button("", self.drawer_toggle, "plain", tip=t("Ouvrir ou fermer les catégories", "Toggle categories"))
        head.addWidget(self.menu)
        self.title = FitLabel(t("Tableau de bord", "Dashboard") if self.on_home else "Applications", "big")
        head.addWidget(self.title, 1)
        self.mode = label(t("Démonstration", "Demo") if self.demo else t("Lecture seule", "Read only") if self.readonly else t("Session locale", "Local session"), "demo")
        head.addWidget(self.mode, 0, Qt.AlignVCenter)
        self.search_btn = button("", self.search_all, "plain", t("Rechercher (Ctrl + K)", "Search (Ctrl + K)"))
        head.addWidget(self.search_btn)
        self.reload_btn = button("", self.reload, "plain", tip=t("Actualiser la liste (F5)", "Refresh list (F5)"))
        self.theme_btn = button("", self.toggle_theme, "plain", tip=t("Changer de thème", "Change theme"))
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
        self.followup = button(t("Examiner les dossiers restants", "Review leftover folders"),
                               self.inspect_leftovers,"link")
        self.followup.hide()
        self.main.addWidget(self.followup, 0, Qt.AlignLeft)
        self.notice = button("",self.open_update,"link")
        self.notice.hide()
        self.main.addWidget(self.notice,0,Qt.AlignLeft)
        self.pages = QStackedWidget()
        self.pages.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.dashboard = Dashboard(self)
        self.pages.addWidget(self.dashboard)
        self.catalogue_view = QWidget()
        listing = layout(self.catalogue_view, spacing=13)
        self.pages.addWidget(self.catalogue_view)
        self.main.addWidget(self.pages, 1)
        self.pages.setCurrentIndex(0 if self.on_home else 1)
        self.filters = layout(None, True, spacing=9)
        bar = self.filters
        self.categories = QComboBox()
        self.categories.setAccessibleName(t("Filtrer les paquets", "Package category"))
        self.categories.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.categories.setMinimumContentsLength(1)
        self.categories.addItems([lang.caption(title) for title in GROUPS]+[t("Vider le cache APT…", "Clear APT cache…")])
        self.categories.activated.connect(self.change_category)
        bar.addWidget(self.categories)

        self.search = QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.search.setAccessibleName(t("Rechercher dans la catégorie", "Search category"))
        self.search.setPlaceholderText(t("Rechercher un logiciel, un paquet ou une description…", "Search for an application, package or description…"))
        self.magnify = self.search.addAction(QIcon(), QLineEdit.LeadingPosition)
        self.magnify.triggered.connect(self.focus_search)
        self.search.setMinimumWidth(56)
        self.search.setToolTip(t("Rechercher dans cette catégorie (Ctrl + F)", "Search this category (Ctrl + F)"))
        self.search.setTextMargins(5, 0, 0, 0)
        bar.addWidget(self.search, 1)
        self.sorter = QComboBox()
        self.sorter.setAccessibleName(t("Trier la liste", "Sort list"))
        self.sorter.addItems([t("Nom (A – Z)", "Name (A – Z)"), t("Taille décroissante", "Largest first"), t("Nom du paquet", "Package name"),
                              t("Installés récemment", "Newest installs"), t("Plus anciens", "Oldest installs"),
                              t("Taille croissante", "Smallest first"), t("Nom (Z – A)", "Name (Z – A)")])
        bar.addWidget(self.sorter)
        self.sort_button = button("", self.sort_menu, "plain", t("Trier la liste", "Sort list"))
        bar.addWidget(self.sort_button)
        listing.addLayout(bar)
        content = layout(None, True, spacing=19)
        listing.addLayout(content, 1)
        self.card = frame()
        results = layout(self.card, margin=(1, 1, 1, 2), spacing=0)
        count_row = layout(None, True, margin=(16, 8, 12, 8), spacing=5)
        self.counter = FitLabel(t("Lecture de l’inventaire…", "Reading inventory…"), "strong")
        count_row.addWidget(self.counter, 1)
        self.source_btn = button("", self.source_menu, "mini")
        count_row.addWidget(self.source_btn)
        self.view_btn = button("", self.toggle_grid, "plain")
        count_row.addWidget(self.view_btn)
        self.all = button(t("Tout cocher", "Check all"), self.toggle_marks, "link", t("Cocher tous les résultats (Ctrl + A)", "Check all results (Ctrl + A)"))
        count_row.addWidget(self.all)
        results.addLayout(count_row)
        results.addWidget(rule())
        self.stack = QStackedWidget()
        self.list = QListView()
        self.list.setModel(self.model)
        self.list.setResizeMode(QListView.Adjust)
        self.list.setMovement(QListView.Static)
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
        self.panel = self.detail
        self.panel.setMinimumWidth(310)
        content.addWidget(self.panel)
        self.debounce = QTimer(self)
        self.debounce.setSingleShot(True)
        self.debounce.timeout.connect(self.filter_rows)
        self.search.textChanged.connect(lambda: self.debounce.start(115))
        self.sorter.currentIndexChanged.connect(self.change_order)
        self.list.selectionModel().currentChanged.connect(self.selection_change)
        self.list.doubleClicked.connect(lambda _idx:self.details_dialog())
        self.model.changed.connect(self.selected)
        self.adjust_controls()
        self.setFocus(Qt.OtherFocusReason)

    def design(self):
        self.colors = c = palette(self.theme, self.accent)
        z = self.zoom
        pal = QApplication.palette()
        for group, name in ((QPalette.Text, "text"), (QPalette.WindowText, "text"),
                            (QPalette.Base, "surface"), (QPalette.Window, "bg"),
                            (QPalette.ButtonText, "text"), (QPalette.Button, "surface"),
                            (QPalette.PlaceholderText, "quiet"), (QPalette.Highlight, "active")):
            pal.setColor(group, QColor(c[name]))
        pal.setColor(QPalette.HighlightedText, Qt.white)
        # Éviter un restylage global des fenêtres en cours de fermeture.
        if QApplication.palette() != pal:
            QApplication.setPalette(pal)
        sheet = css(c, z)
        if QApplication.instance().styleSheet() != sheet:
            QApplication.instance().setStyleSheet(sheet)
        logo_px = round(32*z)
        self.logo.setPixmap(QPixmap(str(LOGO)).scaled(logo_px, logo_px, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        for n in [*self.nav.values(), *self.tools_nav, self.quick, self.home_button]:
            n.setIcon(icon(n.symbol, c["sidetext"], round(17*z)))
            n.setIconSize(QSize(round(17*z), round(17*z)))
            n.setMinimumHeight(round(37*z))
        self.rail.setFixedWidth(round(232*z))
        self.panel.setFixedWidth(round(323*z))
        for btn, symbol in ((self.menu, "menu"), (self.sort_button, "sort"), (self.collapse_btn, "panel"), (self.search_btn, "search"), (self.theme_btn, "sun" if self.theme != "clair" else "moon"),
                           (self.export_btn, "export"), (self.reload_btn, "refresh")):
            btn.setIcon(icon(symbol, c["text"], round(18*z)))
            btn.setIconSize(QSize(round(18*z), round(18*z)))
            btn.setFixedHeight(round(35*z))
            if btn is not self.export_btn:
                btn.setFixedWidth(round(35*z))
        self.magnify.setIcon(icon("search", c["quiet"], 20))
        self.sorter.setMinimumHeight(round(42*z))
        self.categories.setMinimumHeight(round(42*z))
        self.search.setMinimumHeight(round(42*z))
        self.dashboard.scale()
        self.update_layout_mode()
        self.adapt()
        self.selected()

    def bindings(self):
        for key, slot in [("Ctrl+K", self.search_all), ("Alt+0", self.home), ("Ctrl+T", self.tools), ("Ctrl+F", self.focus_search), ("F5", self.reload),
                         ("Ctrl+E", self.export), ("Ctrl+,", self.preferences),
                         ("Ctrl+Return", self.preview_shortcut),
                         ("Ctrl+Enter", self.preview_shortcut),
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
        z = self.zoom
        width = self.width()/z
        narrow = width < 926
        rail_shown = self.drawer if narrow else not self.collapsed
        if not narrow:
            self.drawer = False
        self.rail.setVisible(rail_shown)
        self.menu.setVisible(not rail_shown)
        rail_px = self.width() if narrow else round(232*z)
        self.rail.setFixedWidth(rail_px)
        self.work.setVisible(not (narrow and self.drawer))
        self.collapse_btn.setToolTip(t("Fermer le menu", "Close menu") if narrow else
                                     t("Réduire le menu", "Collapse menu"))
        self.collapse_btn.setAccessibleName(self.collapse_btn.toolTip())
        avail = width - (232 if rail_shown and not narrow else 0)
        if self.on_home:
            self.title.set_value(t("Accueil", "Home") if avail < 340 else t("Tableau de bord", "Dashboard"))
        self.compact = avail < 803
        self.panel.setVisible(not self.compact and bool(self.targets()))
        self.more.setVisible(self.compact)
        self.mode.setVisible(avail >= 605)
        self.search.setPlaceholderText(t("Rechercher…", "Search…") if avail < 850 else
                                       t("Rechercher un nom ou une description…", "Search for a name or description…"))
        expanded = avail >= 790
        self.export_btn.setText(t("  Exporter", "  Export") if expanded else "")
        self.export_btn.setFixedWidth(round((116 if expanded else 44)*z))
        self.export_btn.setVisible(not self.on_home and avail >= 360)
        self.search_btn.setVisible(self.on_home and not rail_shown and avail >= 320)
        self.theme_btn.setVisible(avail >= 283)
        self.sorter.setVisible(avail >= 626)
        self.sort_button.setVisible(avail < 626)
        self.categories.setFixedWidth(round((197 if avail > 650 else 156 if avail >= 385 else 107)*z))
        self.categories.setToolTip(self.categories.currentText())
        self.context.setVisible((not self.on_home and avail > 490 and self.height()/z >= 450) or self.job is not None)
        tall = self.height()/z >= 675
        pad = round((25 if avail > 785 else 16 if avail > 500 else 10)*z)
        pad += round(max(0, avail-1680)*z/2)
        vert = round((19 if tall else 11)*z)
        self.main.setContentsMargins(pad, vert, pad, vert)
        self.main.setSpacing(round((15 if tall else 9)*z))
        self.filters.setDirection(self.filters.TopToBottom if avail < 310 else self.filters.LeftToRight)
        if avail < 310:
            self.categories.setMinimumWidth(1)
            self.categories.setMaximumWidth(16777215)
        self.check_caption()
        self.update_layout_mode()
        self.dashboard.reflow()

    def drawer_toggle(self):
        if self.width()/self.zoom >= 926:
            self.collapsed = not self.collapsed
        else:
            self.drawer = not self.drawer
        self.adapt()
        if self.drawer:
            self.home_button.setFocus()
        elif not self.on_home:
            self.search.setFocus()
        else:
            self.menu.setFocus()

    def escape(self):
        if self.drawer:
            self.drawer_toggle()
        elif self.on_home:
            self.dashboard.graph.pick(self.dashboard.graph.default_cursor)
        elif self.search.text():
            self.search.clear()
        else:
            self.clear_marks()

    def home(self):
        if self.job or not self.data:
            return
        self.drawer = False
        self.on_home = True
        self.dashboard.verticalScrollBar().setValue(0)
        self.pages.setCurrentWidget(self.dashboard)
        self.title.set_value(t("Tableau de bord", "Dashboard"))
        self.home_button.setChecked(True)
        self.adapt()

    def open_package(self, key):
        if not self.data or self.job:
            return
        self.activate_group(0)
        for i, row in enumerate(self.model.rows):
            if row.key == key:
                index = self.model.index(i)
                self.list.setCurrentIndex(index)
                self.list.scrollTo(index, QAbstractItemView.EnsureVisible)
                if self.compact:
                    self.details_dialog()
                else:
                    self.list.setFocus()
                return

    def preview_shortcut(self):
        if not self.on_home and not self.drawer:
            self.preview(self.detail.purge.isChecked())

    def search_all(self):
        if self.job:
            return
        if self.on_home or self.group != 1 or self.source != "all":
            self.activate_group(1)
        self.title.set_value(t("Recherche globale", "Global search"))
        self.focus_search()

    def focus_search(self):
        if self.job:
            return
        if self.on_home:
            self.activate_group(1)
        self.drawer = False
        self.adapt()
        self.search.setFocus()
        self.search.selectAll()

    def change_category(self, index):
        if index == 8:
            self.categories.setCurrentIndex(self.group)
        self.activate_group(index)

    def save_settings(self):
        self.settings.setValue("theme", self.theme)
        self.settings.setValue("accent", self.accent)
        self.settings.setValue("zoom", round(self.zoom * 100))
        self.settings.setValue("reduced", self.reduced)
        self.design()

    def notify_version(self, version):
        if not self.notify_updates or self.demo:
            return
        text = "PaqLift "+version+t(" disponible  ·  Voir", " available  ·  View")
        self.notice.setText(text)
        self.notice.setAccessibleName(text)
        self.notice.show()

    def open_update(self):
        if not self.job:
            self.notice.hide()
            self.tools(6)

    def inspect_leftovers(self):
        if not self.job and self.data:
            self.followup.hide()
            self.tools(3)

    def tools(self, page=0):
        if self.job:
            return
        self.drawer = False
        self.adapt()
        from workshop import Workshop
        dialog = Workshop(self, page)
        dialog.exec_()
        if dialog.local_package:
            self.inspect_local(dialog.local_package)
        elif dialog.package_key and self.data and dialog.package_key in self.data.entries:
            self.activate_group(1)
            self.search.setText(dialog.package_key)
            self.filter_rows()
            for i, row in enumerate(self.model.rows):
                if row.key == dialog.package_key:
                    self.list.setCurrentIndex(self.model.index(i))
                    self.preview(False)
                    break
        elif dialog.changed:
            if dialog.removed:
                self.followup.show()
            self.reload()
        dialog.deleteLater()

    def preferences(self):
        if self.job:
            return
        d = Options(self)
        if d.exec_():
            self.theme = d.theme.currentData()
            self.accent = d.accent.currentData()
            self.zoom = d.zoom.currentData()/100
            self.reduced = d.motion.isChecked()
            self.notify_updates = d.notifications.isChecked()
            self.settings.setValue("notify_updates",self.notify_updates)
            if not self.notify_updates:
                self.notice.hide()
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
        if self.job or group not in range(9):
            return
        self.drawer = False
        if group == 8:
            self.adapt()
            self.show_cache()
            return
        self.on_home = False
        self.pages.setCurrentWidget(self.catalogue_view)
        self.group = group
        self.source = "all"
        self.categories.setCurrentIndex(group)
        self.nav[0 if group == 0 else 6 if group >= 6 else 1].setChecked(True)
        self.title.set_value(lang.caption(TITLES[group]))
        self.title.setToolTip(lang.caption(EXPLANATION[group]))
        self.context.setText(lang.caption(EXPLANATION[group]))
        self.search.clear()
        self.model.marked.clear()
        self.detail.purge.setChecked(group == 7)
        self.detail.scroller.verticalScrollBar().setValue(0)
        self.sorter.blockSignals(True)
        order = 1 if group == 2 else 0
        if group in (0, 1):
            saved = self.settings.value(f"sort/{group}", 0, type=int)
            if 0 <= saved < self.sorter.count():
                order = saved
        self.sorter.setCurrentIndex(order)
        self.sorter.blockSignals(False)
        self.filter_rows(first=True)
        self.adapt()
        if not self.reduced and self.isVisible():
            if self.anim is not None:
                self.anim.stop()
                self.clear_effect()
            effect = QGraphicsOpacityEffect(self.stack)
            self.stack.setGraphicsEffect(effect)
            self.anim = QPropertyAnimation(effect, b"opacity", self)
            self.anim.setStartValue(.65)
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
        result = None
        if isinstance(data, tuple):
            data, result = data
        was_home = self.on_home
        if data.demo and not data.local_apps:
            sources.attach(data)
        self.data = data
        self.dashboard.refresh(data, result or metrics.snapshot(demo=data.demo))
        self.demo = data.demo
        self.locked = self.demo or self.readonly
        self.mode.setText(t("Démonstration", "Demo") if self.demo else t("Lecture seule", "Read only") if self.locked else t("Session locale", "Local session"))
        self.setWindowTitle("PaqLift" + (t(" — Démonstration", " — Demo") if self.demo else t(" — Lecture seule", " — Read only") if self.locked else ""))
        values = list(data.entries.values())
        self.full_kib = sum(p.kib or 0 for p in values if not p.residual)
        counts = {i:sum(p.matches(i) for p in values) for i in self.nav}
        counts[0] += len(data.local_apps)
        for i, count in counts.items():
            self.nav[i].set_count("?" if i == 6 and not data.orphans_known else count)
        self.warning.setVisible(bool(data.warnings))
        self.warning.setText(t(f"{len(data.warnings)} avertissement(s) sur l’inventaire  ·  Consulter", f"Inventory warnings ({len(data.warnings)})  ·  Review"))
        if was_home:
            self.group = 1 if self.group == 0 and not counts[0] else self.group
            self.model.marked.clear()
            self.filter_rows()
            self.home()
        else:
            self.activate_group(1 if self.group == 0 and not counts[0] else self.group)
        self.adjust_controls()
        self.maybe_open_tools()
        if self.notify_updates and not self.demo and not self.checked_once:
            self.checked_once = True
            import notices
            notices.check(self,VERSION,self.notify_version)

    def source_choices(self):
        return [("all", t("Sources", "Sources")), ("duplicates", t("Doublons possibles", "Possible duplicates")),
                ("apt","APT"), ("snap","Snap"), ("flatpak","Flatpak"), ("appimage","AppImage"),
                ("local", t("Locales", "Local")), ("tool", t("Commandes", "Commands")),
                ("python","Python"), ("npm","npm")]

    def source_menu(self):
        if not self.data or self.job:
            return
        menu = QMenu(self)
        for code, name in self.source_choices():
            if code == "all":
                name = t("Toutes les sources", "All sources")
            if code == "duplicates":
                name += "   ·   " + str(len(self.data.duplicates))
            entry = menu.addAction(name)
            entry.setData(code)
            entry.setCheckable(True)
            entry.setChecked(self.source == code)
        choice = menu.exec_(self.source_btn.mapToGlobal(self.source_btn.rect().bottomLeft()))
        if choice:
            self.set_source(choice.data())
        menu.deleteLater()

    def set_source(self, key):
        if self.job or key not in dict(self.source_choices()):
            return
        if self.group not in (0, 1) or self.on_home:
            self.activate_group(0)
        self.source = key
        self.model.marked.clear()
        self.filter_rows(first=True)

    def toggle_grid(self):
        self.grid = not self.grid
        self.settings.setValue("grid",self.grid)
        self.update_layout_mode()
        self.list.setFocus()

    def update_layout_mode(self):
        show = self.grid and self.group in (0, 1) and self.width()/self.zoom >= 465
        self.grid_showing = show
        text = t("Vue liste","List view") if show else t("Vue grille","Grid view")
        self.view_btn.setToolTip(text)
        self.view_btn.setAccessibleName(text)
        self.view_btn.setIcon(icon("menu" if show else "grid", self.colors["text"],round(17*self.zoom)))
        self.view_btn.setVisible(self.group in (0, 1) and self.width()/self.zoom >= 465)
        self.list.setFlow(QListView.LeftToRight if show else QListView.TopToBottom)
        self.list.setWrapping(show)
        space = max(1, self.list.width()-23)
        columns = max(1, int(space/(145*self.zoom)))
        self.list.setGridSize(QSize(space//columns,round(131*self.zoom)) if show else QSize())
        self.list.doItemsLayout()
        if self.list.currentIndex().isValid():
            self.list.scrollTo(self.list.currentIndex(), QAbstractItemView.EnsureVisible)

    def sort_menu(self):
        menu = QMenu(self)
        for i in range(self.sorter.count()):
            option = menu.addAction(self.sorter.itemText(i))
            option.setCheckable(True)
            option.setChecked(i == self.sorter.currentIndex())
            option.setData(i)
        choice = menu.exec_(self.sort_button.mapToGlobal(self.sort_button.rect().bottomLeft()))
        if choice:
            self.sorter.setCurrentIndex(choice.data())
        menu.deleteLater()

    def change_order(self, index):
        if self.group in (0, 1) and index >= 0:
            self.settings.setValue(f"sort/{self.group}", index)
        self.filter_rows(first=True)

    def filter_rows(self, first=False):
        self.debounce.stop()
        if not self.data:
            return
        old = None if first else self.current()
        order = self.sorter.currentText()
        self.sort_button.setAccessibleName(t("Trier", "Sort") + " · " + order)
        self.sort_button.setToolTip(self.sort_button.accessibleName())
        self.source_btn.setVisible(self.group in (0, 1))
        name = dict(self.source_choices())[self.source]
        self.source_btn.setText((t("Doublons","Duplicates") if self.source == "duplicates" else name) + "  ▾")
        self.source_btn.setAccessibleName(t("Filtrer par source","Filter by source")+" · "+name)
        rows = self.data.filter(self.group, self.search.text(), self.sorter.currentIndex(), self.source)
        if self.source == "duplicates":
            self.context.setText(t("Même nom, installations à comparer. Vérifiez chaque source avant de désinstaller.",
                                   "Matching names. Compare sources before removing anything."))
        elif self.source != "all":
            self.context.setText(t("Filtre actif", "Active filter") + "  ·  " + name)
        elif self.group == 0 and not rows and self.search.text().strip():
            rows = self.data.filter(1, self.search.text(), self.sorter.currentIndex())
            self.context.setText(t("Recherche élargie aux paquets et aux outils de développement.",
                                   "Search expanded to packages and development tools."))
        elif self.group == 1 and any(row.local for row in rows):
            self.context.setText(t("Recherche dans toutes les sources. Les cases concernent uniquement APT.",
                                   "Searching all sources. Checkboxes apply only to APT."))
        elif self.group in (0, 1):
            self.context.setText(lang.caption(EXPLANATION[self.group]))
        if self.group == 1:
            self.title.set_value(t("Recherche globale", "Global search") if self.source != "all" or self.search.text().strip()
                                 else lang.caption(TITLES[1]))
        self.has_local = any(p.local for p in rows)
        self.model.load(rows)
        self.stack.setCurrentIndex(0 if rows else 1)
        if rows:
            i = next((i for i, p in enumerate(rows) if old and p.key == old.key), 0)
            self.list.setCurrentIndex(self.model.index(i))
            self.list.scrollTo(self.model.index(i), QAbstractItemView.EnsureVisible)
            if first:
                self.list.scrollToTop()
        else:
            self.no_rows.setText(t("Aucun résultat", "No results") if self.search.text() else t("Liste vide", "Empty list"))
            self.empty_help.setText(t("Essayez Projets locaux pour identifier un .deb ou une AppImage.", "Try Local projects to identify a .deb or AppImage.")
                if self.search.text() else t("Aucun paquet trouvé pour cette catégorie.", "No packages found in this category."))
            if self.group == 6 and not self.data.orphans_known:
                self.empty_help.setText(t("APT n’a pas pu déterminer les dépendances inutilisées.", "APT could not identify unused dependencies."))
            if self.group == 3 and not self.data.marks_known:
                self.empty_help.setText(t("Les marques APT ne sont pas disponibles.", "APT marks are unavailable."))
            if self.source != "all":
                self.empty_help.setText(t("Aucun élément pour ce filtre.", "No matches for this filter."))
            self.recover.setText(t("Effacer le filtre","Reset filter") if self.source != "all" else t("Effacer la recherche", "Clear search") if self.search.text() else t("Tous les paquets", "All packages"))
        self.selected()
        self.adjust_controls()

    def recover_list(self):
        if self.source != "all":
            self.set_source("all")
            return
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

    def check_caption(self):
        if self.width()/self.zoom < 1120:
            self.all.setText(t("Décocher", "Uncheck") if self.model.marked else t("Cocher", "Check"))
        else:
            self.all.setText(t("Tout décocher", "Uncheck all") if self.model.marked else
                             t("Cocher APT", "Check APT") if self.has_local else t("Tout cocher", "Check all"))
        self.all.setAccessibleName(self.all.text())

    def selection_change(self):
        # Ne jamais conserver une sélection APT derrière une action locale.
        current = self.current()
        if current and current.local and self.model.marked:
            self.model.mark_all(True)
        else:
            self.selected()

    def selected(self):
        if not hasattr(self, "panel"):
            return
        n = len(self.model.marked)
        count = len(self.model.rows)
        if self.data:
            total = sum(p.kib or 0 for p in self.model.rows)
            extra = "   ·   " + size(total) if count and all(p.kib is not None for p in self.model.rows) else ""
            noun = (t("résultat", "result") if self.has_local and self.group != 0
                    else "application" if self.group == 0 else t("paquet", "package"))
            self.counter.set_value(f"{count} {noun}" + ("s" if count != 1 else "") + extra)
        picked = t("1 paquet coché", "1 package checked") if n == 1 else t(f"{n} paquets cochés", f"{n} packages checked")
        current = self.current()
        self.foot_text.set_value(picked if n else t("Entrée pour les détails", "Enter for details")
                                 if current and current.local else t("Espace pour cocher   ·   Entrée pour les détails", "Space to check   ·   Enter for details"))
        self.unmark.setVisible(bool(n))
        self.check_caption()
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
        if self.job or self.on_home or not self.model.rows:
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
        for widget in [*self.nav.values(), *self.tools_nav, self.search, self.sorter, self.sort_button, self.reload_btn, self.list, self.view_btn, self.source_btn,
                       self.categories, self.home_button, self.quick, self.search_btn, self.dashboard,
                       self.detail.preview, self.unmark, self.more, self.detail.purge]:
            widget.setEnabled(idle)
        if not self.data:
            self.dashboard.setEnabled(False)
            self.home_button.setEnabled(False)
        self.export_btn.setEnabled(idle and bool(self.model.rows))
        checkable = bool(self.model.marked or any(not p.local for p in self.model.rows))
        self.all.setVisible(checkable or not self.has_local)
        self.all.setEnabled(idle and checkable)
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
            self.run(t("Lecture des paquets et des dépendances…", "Reading packages and dependencies…"), metrics.inventory, self.loaded, self.unavailable)

    def unavailable(self, reason):
        self.data = None
        self.on_home = False
        self.pages.setCurrentWidget(self.catalogue_view)
        self.nav[1].setChecked(True)
        self.title.set_value(t("Inventaire", "Inventory"))
        self.adapt()
        self.model.marked.clear()
        self.model.load([])
        self.stack.setCurrentIndex(1)
        self.warning.hide()
        for item in self.nav.values():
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
        members = self.targets()
        if any(p.local for p in members):
            if len(members) == 1:
                self.inspect_local(members[0])
            return
        data, keys = self.data, [p.key for p in members]
        purge = purge or self.group == 7
        self.run(t("Simulation des changements…", "Simulating changes…"), partial(simulate, data, keys, purge),
                 lambda plan:self.review(data, plan, purge))

    def inspect_source(self, item):
        import market
        import projects
        from workshop import ask
        source = item.local
        obj = source.payload
        details = source.provider + "  ·  " + item.version + "\n" + source.identity
        if self.locked or self.demo or item.safeguard or source.kind in ("python","npm"):
            message(self,item.name,item.reason,details)
            return
        if source.kind in ("appimage","tool"):
            if obj.kind not in ("Local","AppImage"):
                message(self,item.name,item.reason,details)
                return
            if ask(self, item.name, t("Déplacer uniquement ce fichier dans la corbeille ? Les autres fichiers et les raccourcis restent en place.",
                   "Move only this file to the trash? Other files and launchers stay in place."),
                   t("Mettre à la corbeille", "Move to trash"), details, True):
                self.run(t("Déplacement…","Moving…"),lambda:projects.trash(obj),lambda _:self.reload())
            return
        if source.kind not in ("snap","flatpak"):
            return
        note = (t("Snap peut aussi retirer les données associées. Sauvegardez-les et vérifiez la cible.",
                  "Snap may also remove associated data. Back it up and verify the target.") if obj.kind=="snap" else
                t("Vérifiez l’identifiant et la portée Flatpak. Les données personnelles sont conservées.",
                  "Review the Flatpak ID and scope. Personal data is kept."))
        if not ask(self, item.name, note, t("Désinstaller","Uninstall"), details + "\n" + obj.origin, True):
            return

        def change():
            if obj.kind=="flatpak":
                return market.change_flatpak(obj, False, self.locked)
            return tr.apply("snap-remove",obj.stamp,[obj.key],read_only=self.locked)

        def finished(output, ok=True):
            warning = insights.record("remove",[obj],ok)
            if ok:
                self.followup.show()
            message(self,item.name,(t("Retrait terminé.", "Removed.") if ok else
                                    t("Retrait interrompu.", "Removal stopped."))+warning, output)
            self.reload()
        self.run(t("Retrait en cours…","Removing…"),change,finished,lambda error:finished(error,False))

    def inspect_local(self, item):
        if self.job or not item.local:
            return
        if isinstance(item.local, sources.Source):
            self.inspect_source(item)
            return
        app = item.local.installation
        if not app:
            message(self, item.name, t("Lanceur personnel sans reçu compatible. Utilisez Projets locaux pour examiner les sources. Aucun retrait automatique.",
                                       "Personal launcher without a compatible receipt. Inspect the sources under Local projects. No automatic removal."),
                    str(item.local.launcher))
            return

        def completed(empty):
            info = t("CyberBot a été retiré. Le profil est conservé.",
                     "CyberBot was removed. Your profile was kept.")
            if not empty:
                info += t(" Le dossier contient encore des fichiers.", " Some files remain in the folder.")
            message(self, "CyberBot", info, "" if empty else str(app.folder))
            self.reload()

        def interrupted(error):
            message(self, "CyberBot", t("Retrait interrompu. Vérifiez les fichiers restants.",
                                        "Removal stopped. Check remaining files."), error)
            self.reload()

        def confirm(plan):
            if local_review(self, plan, self.locked) and not self.locked and not self.demo:
                self.run(t("Retrait de CyberBot…", "Removing CyberBot…"),
                         partial(receipts.remove, plan), completed, interrupted)

        self.run(t("Vérification du reçu et des fichiers…", "Checking receipt and files…"),
                 partial(receipts.preview, app), confirm)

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
                if ok and action in ("remove","purge"):
                    self.followup.show()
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
    opts.add_argument("--catalogue", "--catalog", action="store_true", help="Ouvrir les applications APT")
    opts.add_argument("--outils", "--tools", action="store_true", help="Open tools / ouvrir les outils")
    opts.add_argument("--theme", choices=("sombre", "clair", "contraste"), help="Thème de l’interface")
    opts.add_argument("--lang", choices=("fr", "en"), help="Français ou anglais")
    opts.add_argument("--demo", action="store_true", help="Découvrir des paquets fictifs sans accès à APT")
    opts.add_argument("--lecture-seule", action="store_true", help="Désactiver toute modification")
    opts.add_argument("--version", action="version", version="PaqLift "+VERSION)
    args = opts.parse_args()
    if os.geteuid() == 0 and not args.demo:
        opts.error("Lancez PaqLift depuis votre session utilisateur, sans sudo.")
    app = application()
    settings = QSettings("PaqLift", "PaqLift")
    if args.theme:
        settings.setValue("theme", args.theme)
    if args.lang:
        settings.setValue("language", args.lang)
    if not args.demo and not args.lecture_seule and Path(__file__).resolve().parent == tr.LIB:
        QTimer.singleShot(500, desktop.create_once)
    while True:
        gui = Window(args.demo, args.lecture_seule, settings, overview=not args.catalogue)
        bounds = app.primaryScreen().availableGeometry()
        gui.resize(min(1340, bounds.width()-32), min(885, bounds.height()-60))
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
