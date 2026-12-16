"""Graphique Qt redimensionnable, pilotable au clavier et au pointeur."""
from datetime import timedelta
from math import ceil, floor, log10

from PyQt5.QtCore import Qt, QLineF, QPointF, QRectF
from PyQt5.QtGui import (QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen,
                         QLinearGradient, QRadialGradient)
from PyQt5.QtWidgets import QWidget, QSizePolicy

from lang import t


def color(hexcode, opacity=1.0):
    result = QColor(hexcode)
    result.setAlphaF(max(0.0, min(1.0, opacity)))
    return result


def font(widget, pixels, weight=QFont.Normal):
    face = QFont(widget.font())
    face.setPixelSize(round(pixels))
    face.setWeight(weight)
    return face


def glow(painter, center, radius, ink, strength):
    fade = QRadialGradient(center, radius)
    fade.setColorAt(0, color(ink, strength))
    fade.setColorAt(.52, color(ink, strength * .29))
    fade.setColorAt(1, color(ink, 0))
    painter.setPen(Qt.NoPen)
    painter.setBrush(fade)
    painter.drawEllipse(center, radius, radius)


def number(value):
    return f"{value:,}".replace(",", t("\u202f", ","))


def stamp(day):
    fr = ("janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc.")
    en = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    return t(f"{day.day} {fr[day.month-1]}", f"{en[day.month-1]} {day.day}")


def operation(n):
    return number(n) + t(" opération", " operation") + ("s" if n != 1 else "")


def axis_step(top):
    rough = max(1, top/4)
    base = 10 ** floor(log10(rough))
    return next(ceil(base * x) for x in (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10) if x * base >= rough)


class ActivityPlot(QWidget):
    """Une mesure par jour. Les valeurs absentes restent distinctes du zéro."""
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.series = ()
        self.cursor = self.default_cursor = 0
        self.today = None
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        self.setAccessibleName(t("Opérations dpkg par jour", "Daily dpkg operations"))
        self.setCursor(Qt.CrossCursor)

    def load(self, snapshot, period):
        self.today = snapshot.today
        self.series = snapshot.activity[-period:]
        candidates = [n for n, v in enumerate(self.series) if v is not None]
        self.first = candidates[0] if candidates else period-1
        self.step = axis_step(max((v or 0 for v in self.series), default=0))
        # Sur un vrai poste le dernier jour actif attire l'attention, même si
        # l'utilisateur n'a apporté aucune modification aujourd'hui.
        active = [i for i in candidates if self.series[i]]
        self.default_cursor = active[-1] if active else period-1
        if self.win.demo:
            self.default_cursor = round((period-1)*.41)
        self.pick(self.default_cursor)

    def day(self, idx):
        return self.today - timedelta(days=len(self.series)-1-idx)

    def value_text(self, i):
        n = self.series[i]
        return operation(n) if n is not None else t("Sans données", "No data")

    def pick(self, i):
        if not self.series:
            return
        self.cursor = max(0, min(int(i), len(self.series)-1))
        text = stamp(self.day(self.cursor)) + " · " + self.value_text(self.cursor)
        self.setAccessibleDescription(text+t(". Utilisez les flèches gauche et droite.", ". Use the left and right arrows."))
        self.update()

    def plot_area(self):
        z = self.win.zoom
        digits = QFontMetrics(font(self, 11.5*z)).horizontalAdvance(number(self.step*4))
        start = max(33*z, digits+10*z)
        return QRectF(start, 14*z, max(1, self.width()-start-26*z), max(1, self.height()-51*z))

    def mouseMoveEvent(self, event):
        if self.series:
            area = self.plot_area()
            self.pick(round((event.pos().x()-area.left())*(len(self.series)-1)/area.width()))

    def mousePressEvent(self, event):
        self.setFocus(Qt.MouseFocusReason)
        self.mouseMoveEvent(event)

    def leaveEvent(self, event):
        if not self.hasFocus():
            self.pick(self.default_cursor)

    def keyPressEvent(self, event):
        target = {Qt.Key_Left:self.cursor-1, Qt.Key_Right:self.cursor+1, Qt.Key_Home:0,
                  Qt.Key_End:len(self.series)-1, Qt.Key_Escape:self.default_cursor}
        if event.key() in target:
            self.pick(target[event.key()])
            event.accept()
        else:
            super().keyPressEvent(event)

    def focusInEvent(self, event):
        self.update()
        super().focusInEvent(event)

    def focusOutEvent(self, event):
        self.pick(self.default_cursor)
        super().focusOutEvent(event)

    def paintEvent(self, event):
        if not self.series:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        z = self.win.zoom
        c = self.win.colors
        dark = self.win.theme == "sombre"
        stark = self.win.theme == "contraste"
        area = self.plot_area()
        left, right, floor_y = area.left(), area.right(), area.bottom()
        tick = area.width()/(len(self.series)-1)
        y_scale = area.height()/(4*self.step)
        if self.hasFocus():
            p.setPen(QPen(color(c["linefocus"]), 1.5))
            p.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 6, 6)
        if all(v is None for v in self.series):
            p.setPen(color(c["quiet"]))
            p.setFont(font(self, 13*z))
            p.drawText(self.rect().adjusted(8, 0, -8, 0), Qt.AlignCenter | Qt.TextWordWrap,
                       t("Aucune donnée lisible dans les journaux dpkg.", "No readable data in the dpkg logs."))
            p.end()
            return
        p.setFont(font(self, 11.5*z))
        # Repères horizontaux et points de la grille.
        for row in range(5):
            h = floor_y - row*area.height()/4
            p.setPen(color(c["quiet"]))
            p.drawText(QRectF(2*z, h-10*z, left-8*z, 20*z), Qt.AlignVCenter | Qt.AlignLeft, number(row*self.step))
            p.setPen(QPen(color(c["dot"], .30 if stark else .15), .8, Qt.DashLine))
            p.drawLine(QLineF(left, h, right, h))
        if not stark:
            p.save()
            p.setClipRect(area)
            gap = max(11, round(13*z))
            dots = [QPointF(x, y) for x in range(round(left), round(right)+1, gap)
                    for y in range(round(floor_y), round(area.top()), -gap)]
            p.setPen(QPen(color(c["dot"], .17 if dark else .12), 1.5*z, Qt.SolidLine, Qt.RoundCap))
            if dots:
                p.drawPoints(dots)
            p.restore()
        points = [QPointF(left+idx*tick, floor_y-(value or 0)*y_scale)
                  for idx, value in enumerate(self.series)]
        trace = QPainterPath(points[self.first])
        for idx in range(self.first+1, len(points)):
            a, b = points[idx-1], points[idx]
            # Courbe monotone dans chaque intervalle. Pas de dépassement des mesures.
            offset = .22*tick
            trace.cubicTo(a.x()+offset, a.y(), b.x()-offset, b.y(), b.x(), b.y())
        if not stark:
            shade = QPainterPath(trace)
            shade.lineTo(right, floor_y)
            shade.lineTo(points[self.first].x(), floor_y)
            shade.closeSubpath()
            fill = QLinearGradient(0, area.top(), 0, floor_y+1)
            fill.setColorAt(0, color(c["accent"], .26 if dark else .20))
            fill.setColorAt(.5, color(c["accent"], .105 if dark else .085))
            fill.setColorAt(1, color(c["accent"], .002))
            p.fillPath(shade, fill)
            p.setBrush(Qt.NoBrush)
            for width, alpha in ((20, .018), (12, .032), (7, .055), (4, .09)):
                p.setPen(QPen(color(c["accent"], alpha if dark else alpha*.44), width*z, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.drawPath(trace)
        p.setPen(QPen(color(c["spark"]), (2.65 if stark else 1.65)*z, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(trace)
        p.setPen(Qt.NoPen)
        p.setBrush(color(c["spark"]))
        if tick > 14*z:
            for point in points[self.first:]:
                p.drawEllipse(point, 1.8*z, 1.8*z)
        p.drawEllipse(points[-1], 2.6*z, 2.6*z)
        target = points[self.cursor]
        px, py = target.x(), target.y()
        p.setPen(QPen(color(c["quiet"], .68), 1, Qt.DotLine))
        p.drawLine(QLineF(px, area.top()-5*z, px, floor_y+5*z))
        if self.series[self.cursor] is not None:
            if not stark:
                glow(p, target, 24*z, c["point"], .34)
            p.setPen(QPen(color(c["surface"]), 2*z))
            p.setBrush(color(c["point"]))
            p.drawEllipse(target, 5*z, 5*z)
        # La date active et les repères se repoussent au lieu de se superposer.
        p.setFont(font(self, 11.5*z, QFont.DemiBold))
        selected = stamp(self.day(self.cursor))
        w = p.fontMetrics().horizontalAdvance(selected)+22*z
        pill = QRectF(max(2, min(self.width()-w-2, px-w/2)), floor_y+10*z, w, 24*z)
        p.setBrush(color(c["keybg"]))
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(pill, 12*z, 12*z)
        p.setPen(color(c["keytext"]))
        p.drawText(pill, Qt.AlignCenter, selected)
        p.setPen(color(c["quiet"]))
        p.setFont(font(self, 11.5*z))
        ticks = min(len(points)-1, max(1, int(area.width()/(98*z))))
        for k in range(ticks+1):
            idx = round(k*(len(points)-1)/ticks)
            note = stamp(self.day(idx))
            tw = p.fontMetrics().horizontalAdvance(note)+4
            box = QRectF(max(1, min(self.width()-tw-1, points[idx].x()-tw/2)), pill.y(), tw, pill.height())
            if not box.intersects(pill.adjusted(-9*z, 0, 9*z, 0)):
                p.drawText(box, Qt.AlignCenter, note)
        # Libellé de la mesure, décalé du marqueur.
        line = self.value_text(self.cursor)
        p.setFont(font(self, 12*z, QFont.Medium))
        width = min(self.width()-10, p.fontMetrics().horizontalAdvance(line)+34*z)
        x = px+14*z if px+width+17*z < self.width() else px-width-14*z
        nearby = [point.y() for point in points[self.first:] if x-tick <= point.x() <= x+width+tick]
        above = min([py]+nearby)-41*z
        below = max([py]+nearby)+10*z
        if above >= 2 or below + 31*z > floor_y:
            y = max(2, above)
        else:
            y = below
        tag = QRectF(max(3, x), y, width, 30*z)
        p.setPen(QPen(color(c["stroke"] if not dark else c["dot"], .36 if dark else 1), 1))
        p.setBrush(color(c["surface"], .97))
        p.drawRoundedRect(tag, 7*z, 7*z)
        p.setPen(Qt.NoPen)
        p.setBrush(color(c["point"]))
        p.drawEllipse(QPointF(tag.x()+13*z, tag.center().y()), 3*z, 3*z)
        p.setPen(color(c["text"]))
        p.drawText(tag.adjusted(23*z, 0, -3, 0), Qt.AlignLeft | Qt.AlignVCenter,
                   p.fontMetrics().elidedText(line, Qt.ElideRight, max(1, int(width-27*z))))
        p.end()
