"""Accueil de PaqLift. Toutes les cartes sont reliées à des vues consultables."""
from functools import partial
from PyQt5.QtCore import Qt, QPointF, QRect, QRectF, QSize
from PyQt5.QtGui import QFont, QPainter, QPen
from PyQt5.QtWidgets import (QAbstractButton, QBoxLayout, QButtonGroup, QScrollArea,
                             QSizePolicy, QWidget)

from catalogue import size
from chronology import date_text
from graph import ActivityPlot, color, font, glow, number, operation, stamp
from lang import t
from style import app_pixmap, glyph, icon
from widgets import button, FitLabel, frame, label, layout


class Link(QAbstractButton):
    """Un vrai bouton Qt, y compris pour les surfaces dont le tracé est personnalisé."""
    def __init__(self, win, callback):
        super().__init__()
        self.win = win
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        self.clicked.connect(lambda:callback())

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.click()
            return
        super().keyPressEvent(event)

    def enterEvent(self, event):
        self.update()

    def leaveEvent(self, event):
        self.update()

    def surface(self, p, card=False):
        c = self.win.colors
        hot = self.underMouse() or self.hasFocus()
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        if card or hot:
            ink = "linefocus" if self.hasFocus() else "border" if hot else "stroke"
            p.setPen(QPen(color(c[ink]), 2 if self.hasFocus() else 1) if card or self.hasFocus() else Qt.NoPen)
            p.setBrush(color(c["hover" if hot else "surface"]))
            r = 12 if card else 7
            p.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), r, r)


class Metric(Link):
    def __init__(self, win, text, symbol, group):
        super().__init__(win, partial(win.activate_group, group))
        self.title, self.symbol, self.group = text, symbol, group
        self.set_values(None, None, 0, False)

    def set_values(self, count, kib, total, partial_size):
        self.count = number(count) if count is not None else "—"
        self.share = count/total if count is not None and total else 0
        self.pretty = ("≥ " if partial_size else "")+size(kib) if kib is not None else ""
        if self.group == 6 and self.pretty:
            self.pretty = "≈ " + self.pretty
        info = self.title+" · "+self.count
        if self.pretty:
            info += " · "+self.pretty
        self.setAccessibleName(info)
        self.setToolTip(info + (t("\nApplications de toutes les sources disponibles.", "\nApplications from all available sources.")
                                if self.group == 0 else
                                t("\nPart du nombre total de paquets APT.", "\nShare of installed APT packages.")))
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        self.surface(p, True)
        c, z = self.win.colors, self.win.zoom
        width, height = self.width(), self.height()
        pad = round(min(18*z, max(10, width*.07)))
        compact = height < 90*z
        top = int(height*(.286 if not compact else .265))
        symbol = round(16*z)
        show_symbol = width > 210*z
        tx = pad
        if show_symbol:
            p.drawPixmap(QRect(pad, top-symbol//2, symbol, symbol), glyph(self.symbol, c["quiet"], symbol))
            tx += symbol+round(8*z)
        room = max(1, width-tx-pad-round(20*z))
        p.setFont(font(self, 13*z, QFont.Medium))
        p.setPen(color(c["quiet"]))
        caption = self.title
        if self.group == 6 and p.fontMetrics().horizontalAdvance(caption) > room:
            caption = t("Dép. inutilisées", "Unused deps.")
        p.drawText(QRectF(tx, top-12*z, room, 24*z), Qt.AlignLeft | Qt.AlignVCenter,
                   p.fontMetrics().elidedText(caption, Qt.ElideRight, room))
        arrow = round(14*z)
        p.drawPixmap(QRect(width-pad-arrow, top-arrow//2, arrow, arrow),
                     glyph("launch", c["accent" if self.underMouse() else "sidequiet"], arrow))
        cy = round(height*.694)
        p.setFont(font(self, (24 if compact else 29)*z, QFont.DemiBold))
        p.setPen(color(c["text"]))
        nwidth = p.fontMetrics().horizontalAdvance(self.count)
        p.drawText(QRectF(pad, cy-20*z, width-pad*2, 40*z), Qt.AlignVCenter | Qt.AlignLeft, self.count)
        sx = pad+nwidth+round(11*z)
        p.setFont(font(self, 12*z))
        p.setPen(color(c["quiet"]))
        sw = p.fontMetrics().horizontalAdvance(self.pretty)
        if width-sx-pad > sw:
            p.drawText(QRectF(sx, cy-9*z, sw+3, 24*z), Qt.AlignVCenter | Qt.AlignLeft, self.pretty)
        else:
            sw = 0
        # 40 points, colorés proportionnellement au nombre de paquets.
        if width-sx-pad-sw > 87*z:
            ink = c["warn"] if self.group == 6 else c["accent"]
            active = round(self.share*40)
            if active and self.win.theme == "sombre":
                glow(p, QPointF(width-pad-36*z, cy), 46*z, ink, .07)
            p.setPen(Qt.NoPen)
            for k in range(40):
                pt = QPointF(width-pad-(9-k//4)*7*z-2, cy+((1.5-k%4)*7)*z)
                p.setBrush(color(ink, .92) if k < active else color(c["dot"], .32))
                p.drawEllipse(pt, 1.65*z, 1.65*z)
        p.end()


class AppRow(Link):
    def __init__(self, win):
        super().__init__(win, self.open)
        self.item = None
        self.hide()

    def assign(self, item, maximum, recent=False):
        self.recent = recent
        self.item = item
        self.fraction = (item.kib or 0)/max(1, maximum)
        self.setAccessibleName(item.name+" · "+item.origin+" · "+(date_text(item) if recent else size(item.kib)))
        self.setToolTip(item.name+"\n"+item.key+" · "+size(item.kib))
        self.show()
        self.update()

    def open(self):
        if self.item:
            self.win.open_package(self.item.key)

    def paintEvent(self, event):
        if not self.item:
            return
        c, z = self.win.colors, self.win.zoom
        w = self.width()
        p = QPainter(self)
        self.surface(p)
        cy = self.height()//2
        app = self.item
        side = round(25*z)
        pm = app_pixmap(app.icon, app.section, app.name, side)
        fit = pm.size().scaled(side, side, Qt.KeepAspectRatio)
        p.drawPixmap(QRect(round(5*z)+(side-fit.width())//2, cy-fit.height()//2,
                           fit.width(), fit.height()), pm)
        p.setFont(font(self, 12.5*z))
        amount = date_text(app, short=True) if self.recent else size(app.kib)
        sw = p.fontMetrics().horizontalAdvance(amount)+3
        p.setPen(color(c["quiet"]))
        p.drawText(QRectF(w-sw-7*z, 0, sw, self.height()), Qt.AlignRight | Qt.AlignVCenter, amount)
        tx = round(42*z)
        end = w-sw-14*z
        if self.recent and end-tx > 245*z:
            width = min(110*z, end-tx-134*z)
            p.drawText(QRectF(end-width-7*z,0,width,self.height()),Qt.AlignLeft | Qt.AlignVCenter,
                       p.fontMetrics().elidedText(app.origin, Qt.ElideRight, round(width)))
            end -= width+15*z
        elif not self.recent and end-tx > 185*z:
            length = min(w*.27, 190*z)
            start = end-length-13*z
            p.setPen(Qt.NoPen)
            p.setBrush(color(c["dot"], .19))
            p.drawRoundedRect(QRectF(start, cy-2*z, length, 4*z), 2*z, 2*z)
            p.setBrush(color(c["spark"] if self.win.theme != "clair" else c["accent"], .83))
            p.drawRoundedRect(QRectF(start, cy-2*z, length*self.fraction, 4*z), 2*z, 2*z)
            end = start-10*z
        p.setPen(color(c["text"]))
        p.setFont(font(self, 13.5*z, QFont.Medium))
        maxw = max(1, round(end-tx))
        p.drawText(QRectF(tx, 0, maxw, self.height()), Qt.AlignLeft | Qt.AlignVCenter,
                   p.fontMetrics().elidedText(app.name, Qt.ElideRight, maxw))
        p.end()


class Disk(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.disk = None
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        self.setAccessibleName(t("Occupation de la partition système", "System partition usage"))

    def load(self, disk):
        self.disk = disk
        if disk:
            full, used, free = disk
            desc = t("Utilisé", "Used")+" "+size(used)+" / "+size(full)+" · "+t("Disponible", "Available")+" "+size(free)
            self.setToolTip(desc)
            self.setAccessibleDescription(desc)
        self.update()

    def paintEvent(self, event):
        w, h = self.width(), self.height()
        c, z = self.win.colors, self.win.zoom
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(color(c["text"]))
        if not self.disk or not self.disk[0]:
            p.drawText(self.rect(), Qt.AlignCenter, t("Volume indisponible", "Volume unavailable"))
            p.end()
            return
        total, used, free = self.disk
        share = min(1, used/total)
        percent = str(round(share*100))+t(" %", "%")
        p.setFont(font(self, 30*z, QFont.DemiBold))
        p.drawText(QRectF(1, 0, w, 42*z), Qt.AlignLeft | Qt.AlignVCenter, percent)
        start = p.fontMetrics().horizontalAdvance(percent)+11*z
        p.setFont(font(self, 13*z))
        p.setPen(color(c["quiet"]))
        sub = t("occupés sur ", "used of ")+size(total)
        if p.fontMetrics().horizontalAdvance(sub) > w-start:
            sub = t("occupés", "used")
        p.drawText(QRectF(start, 3*z, w-start, 42*z), Qt.AlignLeft | Qt.AlignVCenter, sub)
        y1, y2 = 52*z, h-64*z
        bars = max(12, min(90, int(w/(8*z))))
        dx = w/bars
        hit = round(bars*share)
        if self.win.theme == "sombre" and hit:
            glow(p, QPointF((hit-.6)*dx, (y1+y2)/2), min(w/3, 70*z), c["accent"], .14)
        for i in range(bars):
            tone = color(c["dot"], .23)
            if i < hit:
                tone = color(c["accent"], .56+.44*i/max(1, hit-1))
            p.setPen(QPen(tone, max(2.0, min(dx*.52, 5*z)), Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF((i+.5)*dx, y1), QPointF((i+.5)*dx, y2))
        p.setFont(font(self, 13*z))
        rows = [(t("Utilisé", "Used"), used, "accent"), (t("Disponible", "Available"), free, "dot")]
        for i, (name, value, ink) in enumerate(rows):
            y = h-(37-26*i)*z
            p.setPen(Qt.NoPen)
            p.setBrush(color(c[ink]))
            p.drawEllipse(QPointF(6*z, y), 3.4*z, 3.4*z)
            p.setPen(color(c["quiet"]))
            p.drawText(QRectF(20*z, y-12*z, w, 24*z), Qt.AlignLeft | Qt.AlignVCenter, name)
            p.setPen(color(c["text"]))
            p.drawText(QRectF(0, y-12*z, w-2, 24*z), Qt.AlignRight | Qt.AlignVCenter, size(value))
        p.end()


class Dashboard(QScrollArea):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.snap = None
        self.period = 30
        self.setObjectName("dashboard")
        self.setFrameShape(self.NoFrame)
        self.setWidgetResizable(True)
        self.setFocusPolicy(Qt.NoFocus)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        self.canvas = QWidget()
        self.setWidget(self.canvas)
        self.outer = layout(self.canvas, spacing=14)
        self.top = layout(None, True, spacing=14)
        self.outer.addLayout(self.top)
        self.metrics = []
        for title, symbol, idx in [("Applications", "apps", 0),
                                 (t("Paquets installés", "Installed packages"), "box", 1),
                                 (t("Dépendances inutilisées", "Unused dependencies"), "layers", 6)]:
            card = Metric(win, title, symbol, idx)
            self.metrics.append(card)
            self.top.addWidget(card, 1)
        self.center = frame()
        self.middle = layout(self.center, margin=18, spacing=6)
        self.chart_head = layout(None, True, spacing=8)
        self.chart_name = FitLabel(t("Activité des paquets", "Package activity"), "sectionTitle")
        self.chart_head.addWidget(self.chart_name, 1)
        self.period_box = frame("switch")
        switch = layout(self.period_box, True, margin=3, spacing=3)
        self.buttons = QButtonGroup(self)
        for n in (7, 30, 90):
            opt = button(str(n)+t(" j", " d"), partial(self.set_period, n), "period")
            opt.setAccessibleName(str(n)+t(" derniers jours", " days"))
            opt.setCheckable(True)
            opt.setChecked(n == self.period)
            self.buttons.addButton(opt, n)
            switch.addWidget(opt)
        self.chart_head.addWidget(self.period_box, 0, Qt.AlignRight)
        self.middle.addLayout(self.chart_head)
        self.total = FitLabel("—", "total")
        self.middle.addWidget(self.total)
        self.graph = ActivityPlot(win)
        self.middle.addWidget(self.graph, 1)
        self.outer.addWidget(self.center, 6)
        self.bottom = layout(None, True, spacing=14)
        self.apps_card = frame()
        self.apps_box = layout(self.apps_card, margin=(15, 13, 15, 11), spacing=3)
        self.apps_head = layout(None, True, margin=(5, 0, 0, 5), spacing=6)
        self.apps_title = FitLabel(t("Applications les plus volumineuses", "Largest applications"), "sectionTitle")
        self.apps_head.addWidget(self.apps_title, 1)
        self.recent = True
        self.applications = []
        self.switch_order = button(t("Par taille","By size"),self.flip,"mini")
        self.apps_head.addWidget(self.switch_order)
        self.view_all = button(t("Tout voir", "View all"), self.show_largest, "mini")
        self.apps_head.addWidget(self.view_all)
        self.apps_box.addLayout(self.apps_head)
        self.rows = [AppRow(win) for _ in range(4)]
        for row in self.rows:
            self.apps_box.addWidget(row, 1)
        self.fallback = label(t("Aucune application APT identifiée.", "No APT application detected."), "muted", wrap=True)
        self.apps_box.addWidget(self.fallback, 1)
        self.bottom.addWidget(self.apps_card, 6)
        self.disk_card = frame()
        self.disk_box = layout(self.disk_card, margin=18, spacing=9)
        group = layout(None, True, spacing=4)
        group.addWidget(FitLabel(t("Disque système", "System disk"), "sectionTitle"), 1)
        self.show_disk = button("", win.tools, "plain", t("Détail du stockage", "Storage details"))
        group.addWidget(self.show_disk)
        self.disk_box.addLayout(group)
        self.disk = Disk(win)
        self.disk_box.addWidget(self.disk, 1)
        self.bottom.addWidget(self.disk_card, 4)
        self.outer.addLayout(self.bottom, 4)
        self.scale()

    def show_largest(self):
        self.win.activate_group(0)
        self.win.sorter.setCurrentIndex(3 if self.recent else 1)
        if self.win.model.rows:
            self.win.list.setCurrentIndex(self.win.model.index(0))
            self.win.list.scrollToTop()

    def refresh(self, data, snapshot):
        self.snap = snapshot
        live = [x for x in data.entries.values() if not x.residual]
        groups = [[x for x in live if x.app] + list(data.local_apps.values()), live, [x for x in live if x.orphan]]
        for ix, entries in enumerate(groups):
            known = data.orphans_known or ix != 2
            total = sum(x.kib or 0 for x in entries)
            missing = any(x.kib is None for x in entries)
            self.metrics[ix].set_values(len(entries) if known else None,
                     total if known and (total or not missing) else None, len(live) + (len(data.local_apps) if ix == 0 else 0), missing)
        self.applications = groups[0]
        self.recent = self.recent and any(p.installed for p in self.applications)
        self.switch_order.setEnabled(any(p.installed for p in self.applications))
        self.render_apps()
        self.disk.load(snapshot.disk)
        self.set_period(self.period)
        self.scale()

    def flip(self):
        self.recent = not self.recent
        self.render_apps()
        self.reflow()

    def render_apps(self):
        self.switch_order.setText(t("Par taille","By size") if self.recent else t("Récentes","Recent"))
        self.switch_order.setAccessibleName(self.switch_order.text())
        if self.recent:
            ordered = sorted((p for p in self.applications if p.installed), key=lambda p:p.installed, reverse=True)
        else:
            ordered = sorted((p for p in self.applications if p.kib is not None), key=lambda p:-p.kib)
        for pos, row in enumerate(self.rows):
            if pos < len(ordered):
                row.assign(ordered[pos], ordered[0].kib or 1, self.recent)
            else:
                row.hide()
                row.item = None
        self.fallback.setVisible(not ordered)
        self.view_all.setEnabled(bool(ordered))

    def set_period(self, n):
        self.period = n
        self.buttons.button(n).setChecked(True)
        if self.snap is None:
            return
        self.graph.load(self.snap, n)
        series = self.graph.series
        known = [v for v in series if v is not None]
        value = operation(sum(known)) if known else "—"
        if known and (len(known) < n or self.snap.partial):
            value += t("  ·  partiel", "  ·  partial")
        self.total.set_value(value)
        note = t("Installations, mises à niveau, retraits et purges enregistrés par dpkg.",
                 "Installs, upgrades, removals and purges logged by dpkg.")
        note += "\n"+stamp(self.graph.day(0))+" — "+stamp(self.snap.today)
        self.chart_name.setToolTip(note)
        self.total.setToolTip(note)
        self.total.setAccessibleDescription(note)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "disk"):
            self.reflow()

    def scale(self):
        z = self.win.zoom
        side = round(16*z)
        self.show_disk.setIcon(icon("launch", self.win.colors["quiet"], side))
        self.show_disk.setIconSize(QSize(side, side))
        self.show_disk.setFixedSize(round(31*z), round(31*z))
        self.view_all.setIcon(icon("next", self.win.colors["quiet"], round(14*z)))
        self.view_all.setLayoutDirection(Qt.RightToLeft)
        for opt in self.buttons.buttons():
            opt.setFixedSize(round(46*z), round(26*z))
        for row in self.rows:
            row.setMinimumHeight(round(35*z))
        self.reflow()
        for node in [self.graph, self.disk, *self.rows, *self.metrics]:
            node.update()

    def reflow(self):
        z = self.win.zoom
        width = max(1, (self.width()-10)/z)
        stack_top = width < 564
        stack_bottom = width < 614
        title = (t("Récentes", "Recent") if width < 840 else t("Installations récentes", "Recently installed")) if self.recent else t("Par taille", "By size")
        self.apps_title.set_value(title)
        self.chart_name.set_value(t("Activité", "Activity") if width < 275 else
                                  t("Activité des paquets", "Package activity"))
        compact = self.height()/z < 660
        gap = round((9 if compact or width < 750 else 14)*z)
        for box in (self.outer, self.top, self.bottom):
            box.setSpacing(gap)
        self.top.setDirection(QBoxLayout.TopToBottom if stack_top else QBoxLayout.LeftToRight)
        self.bottom.setDirection(QBoxLayout.TopToBottom if stack_bottom else QBoxLayout.LeftToRight)
        for metric in self.metrics:
            metric.setFixedHeight(round((78 if stack_top else 84 if compact else 112)*z))
        self.chart_head.setDirection(QBoxLayout.TopToBottom if width < 410 else QBoxLayout.LeftToRight)
        self.chart_name.setMinimumHeight(round(19*z))
        self.graph.setMinimumHeight(round((127 if compact else 185)*z))
        self.disk.setMinimumHeight(round((134 if compact else 143)*z))
        pad = round((12 if width < 620 or compact else 19)*z)
        self.middle.setContentsMargins(pad, pad-3, pad, pad-3)
        self.apps_box.setContentsMargins(pad-5, pad-4, pad-5, pad-8)
        self.disk_box.setContentsMargins(pad, pad-4, pad, pad-5)
        self.outer.setStretch(1, 0 if stack_bottom else 6)
        self.outer.setStretch(2, 0 if stack_bottom else 4)
        self.canvas.setMinimumHeight(self.outer.minimumSize().height())
        if self.snap:
            self.chart_name.setToolTip(self.total.toolTip())
