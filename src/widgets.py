"""Composants Qt. Les lecteurs d’écran disposent aussi de texte pour les éléments peints."""
from PyQt5.QtCore import QThread, Qt, QSize, QRect, QAbstractListModel, QEvent, pyqtSignal
from PyQt5.QtGui import QPainter, QPen, QColor, QFontMetrics, QFont
from PyQt5.QtWidgets import (QLabel, QFrame, QPushButton, QHBoxLayout, QVBoxLayout, QStyle,
                             QStyledItemDelegate, QScrollArea, QSizePolicy)

from lang import t
from chronology import date_text
from catalogue import size
from style import glyph, app_pixmap


class Worker(QThread):
    def __init__(self, task):
        super().__init__()
        self.task, self.error, self.result = task, "", None

    def run(self):
        try:
            self.result = self.task()
        except Exception as exc:
            self.error = str(exc) or type(exc).__name__


def layout(parent=None, horizontal=False, margin=0, spacing=10):
    box = (QHBoxLayout if horizontal else QVBoxLayout)(parent)
    box.setContentsMargins(*(margin if isinstance(margin, tuple) else (margin,)*4))
    box.setSpacing(spacing)
    return box


def frame(name="card"):
    obj = QFrame()
    obj.setObjectName(name)
    return obj


def rule():
    out = frame("rule")
    out.setFixedHeight(1)
    return out


def label(value="", role="", *, wrap=False, center=False):
    obj = QLabel()
    obj.setTextFormat(Qt.PlainText)
    obj.setText(str(value))
    obj.setProperty("role", role)
    if wrap:
        obj.setWordWrap(True)
        obj.setMinimumWidth(1)
        obj.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
    if center:
        obj.setAlignment(Qt.AlignCenter)
    return obj


def button(text, slot, role="", tip=None):
    obj = QPushButton(text)
    obj.setProperty("role", role)
    obj.setAutoDefault(False)
    obj.setCursor(Qt.PointingHandCursor)
    if tip:
        obj.setToolTip(tip)
    obj.setAccessibleName(text.strip() or tip or "")
    obj.clicked.connect(lambda _=False: slot())
    return obj


def scroll(content, name="", horizontal=True):
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setWidget(content)
    area.setObjectName(name)
    if not horizontal:
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    area.setFrameShape(QFrame.NoFrame)
    return area


class FitLabel(QLabel):
    """Garder une hauteur lisible pour les identifiants longs et fournir le libellé complet."""
    def __init__(self, value="", role="", center=False):
        super().__init__()
        self.setTextFormat(Qt.PlainText)
        self.setProperty("role", role)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setMinimumWidth(1)
        if center:
            self.setAlignment(Qt.AlignCenter)
        self.set_value(value)

    def set_value(self, value):
        self.value = str(value)
        self.setToolTip(self.value)
        self.setAccessibleName(self.value)
        self.redraw()

    def redraw(self):
        self.setText(self.fontMetrics().elidedText(self.value, Qt.ElideRight, max(12, self.width()-3)))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.redraw()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.FontChange and hasattr(self, "value"):
            self.redraw()


class NavButton(QPushButton):
    def __init__(self, title, symbol, owner, slot, checkable=True):
        super().__init__("  " + title.replace("&", "&&"))
        self.title, self.owner, self.symbol = title, owner, symbol
        self.setAutoDefault(False)
        self.setCheckable(checkable)
        self.setAccessibleName(title)
        self.setProperty("role", "side")
        self.setCursor(Qt.PointingHandCursor)
        self.clicked.connect(lambda _=False: slot())
        self.count = ""

    def set_count(self, value):
        self.count = str(value)
        self.setAccessibleName(self.title + " " + self.count)
        self.update()

    def paintEvent(self, ev):
        super().paintEvent(ev)
        if self.count:
            painter = QPainter(self)
            f = self.font()
            f.setPixelSize(round(12*self.owner.zoom))
            f.setBold(False)
            painter.setFont(f)
            painter.setPen(QColor(self.owner.colors["text" if self.isChecked() else "sidequiet"]))
            if self.width() > self.fontMetrics().horizontalAdvance(self.title)+75 + painter.fontMetrics().horizontalAdvance(self.count):
                painter.drawText(self.rect().adjusted(0, 0, -13, 0), Qt.AlignRight | Qt.AlignVCenter, self.count)
            painter.end()


class PackageModel(QAbstractListModel):
    changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.rows = []
        self.marked = set()

    def load(self, rows):
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()

    def rowCount(self, parent=None):
        return 0 if parent is not None and parent.isValid() else len(self.rows)

    def flags(self, idx):
        if not idx.isValid() or idx.row() >= len(self.rows):
            return Qt.NoItemFlags
        flags = super().flags(idx)
        return flags if self.rows[idx.row()].local else flags | Qt.ItemIsUserCheckable

    def data(self, idx, role=Qt.DisplayRole):
        if not idx.isValid() or not 0 <= idx.row() < len(self.rows):
            return None
        p = self.rows[idx.row()]
        if role == Qt.DisplayRole:
            return p.name
        if p.local and role == Qt.CheckStateRole:
            return None
        if p.local and role == Qt.AccessibleTextRole:
            return ", ".join([p.name, p.flag, p.version, date_text(p), size(p.kib)])
        if p.local and role == Qt.AccessibleDescriptionRole:
            return p.reason
        if role == Qt.CheckStateRole:
            return Qt.Checked if p.key in self.marked else Qt.Unchecked
        if role == Qt.AccessibleTextRole:
            return ", ".join([p.name, p.key, size(p.kib), p.flag, date_text(p),
                               t("coché", "checked") if p.key in self.marked else t("non coché", "unchecked")])
        if role == Qt.AccessibleDescriptionRole:
            return p.summary + t(" Espace pour cocher.", " Space to check.")
        if role == Qt.ToolTipRole:
            return p.name + "\n" + p.key + "  ·  " + p.version + "\n" + date_text(p) + "\n" + p.summary

    def setData(self, idx, value, role=Qt.EditRole):
        if not idx.isValid() or role != Qt.CheckStateRole:
            return False
        if idx.row() >= len(self.rows) or self.rows[idx.row()].local:
            return False
        key = self.rows[idx.row()].key
        if value == Qt.Checked:
            self.marked.add(key)
        else:
            self.marked.discard(key)
        self.dataChanged.emit(idx, idx, [Qt.CheckStateRole, Qt.AccessibleTextRole])
        self.changed.emit()
        return True

    def mark_all(self, clear=False):
        if clear:
            self.marked.clear()
        else:
            self.marked.update(p.key for p in self.rows if not p.local)
        if self.rows:
            self.dataChanged.emit(self.index(0), self.index(len(self.rows)-1))
        self.changed.emit()


class PackageDelegate(QStyledItemDelegate):
    def __init__(self, win):
        super().__init__(win)
        self.win = win

    def sizeHint(self, option, idx):
        if self.win.grid_showing:
            return self.win.list.gridSize()
        return QSize(210, round(67*self.win.zoom))

    def editorEvent(self, ev, model, option, idx):
        keyboard = ev.type() == QEvent.KeyPress and ev.key() == Qt.Key_Space
        click = (ev.type() == QEvent.MouseButtonRelease and ev.button() == Qt.LeftButton
                 and ev.pos().x() <= option.rect.x()+44*self.win.zoom
                 and (not self.win.grid_showing or ev.pos().y() <= option.rect.y()+40*self.win.zoom))
        if keyboard or click:
            return model.setData(idx, Qt.Unchecked if idx.data(Qt.CheckStateRole)
                                 else Qt.Checked, Qt.CheckStateRole)
        return False

    def paint(self, painter, opt, idx):
        p = idx.model().rows[idx.row()]
        color, z = self.win.colors, self.win.zoom
        sel = bool(opt.state & QStyle.State_Selected)
        hot = bool(opt.state & QStyle.State_MouseOver)
        marked = bool(idx.data(Qt.CheckStateRole))
        painter.save()
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        r = opt.rect
        duplicate = p.key in self.win.data.duplicates
        if self.win.grid_showing:
            tile = r.adjusted(4,4,-4,-4)
            focus = bool(opt.state & QStyle.State_HasFocus)
            painter.setPen(QPen(QColor(color["linefocus" if focus else "purple" if sel else "stroke"]), 2 if focus else 1))
            painter.setBrush(QColor(color["tint" if sel else "hover" if hot else "surface"]))
            painter.drawRoundedRect(tile, 11, 11)
            side = round(42*z)
            pm = app_pixmap(p.icon, p.section, p.name, side)
            fit = pm.size().scaled(side, side, Qt.KeepAspectRatio)
            painter.drawPixmap(QRect(tile.center().x()-fit.width()//2, tile.top()+round(36*z)-fit.height()//2,
                                     fit.width(), fit.height()), pm)
            if not p.local:
                check = QRect(tile.x()+round(9*z), tile.y()+round(9*z), round(16*z), round(16*z))
                painter.setPen(QPen(QColor(color["active" if marked else "border"]), 1.4))
                painter.setBrush(QColor(color["active" if marked else "surface"]))
                painter.drawRoundedRect(check, 4, 4)
                if marked:
                    painter.drawPixmap(check, glyph("check", "#ffffff", check.width()))
            value = date_text(p, short=True) if self.win.sorter.currentIndex() in (3,4) else size(p.kib)
            meta = (t("Doublon ?", "Duplicate?") if duplicate else
                    t("Protégé", "Protected") if p.safeguard else value)
            for dy, px, ink, txt in [(63,14,"text",p.name), (87,11,"warn" if duplicate else "quiet",p.origin+" · "+meta)]:
                f = QFont(opt.font)
                f.setPixelSize(round(px*z))
                f.setWeight(QFont.DemiBold if dy==63 else QFont.Normal)
                painter.setFont(f)
                painter.setPen(QColor(color[ink]))
                box = QRect(tile.x()+6,tile.y()+round(dy*z),tile.width()-12, round(22*z))
                painter.drawText(box,Qt.AlignCenter,QFontMetrics(f).elidedText(txt, Qt.ElideRight, box.width()))
            painter.restore()
            return
        painter.fillRect(r, QColor(color["tint" if sel else "hover" if hot else "surface"]))
        cy, left, right = r.center().y(), r.left(), r.right()
        if sel:
            painter.fillRect(QRect(left, r.y()+5, 4, r.height()-10), QColor(color["purple"]))
        if opt.state & QStyle.State_HasFocus:
            painter.setPen(QPen(QColor(color["linefocus"]), 2))
            painter.drawRoundedRect(r.adjusted(2, 1, -2, -1), 5, 5)
        painter.setPen(QColor(color["stroke"]))
        painter.drawLine(left+16, r.bottom(), right-16, r.bottom())
        s = round(17*z)
        check = QRect(left+round(17*z), cy-s//2, s, s)
        if p.local:
            painter.drawPixmap(check, glyph("grid", color["accent"], s))
        else:
            painter.setPen(QPen(QColor(color["active" if marked else "border"]), 1.45))
            painter.setBrush(QColor(color["active" if marked else "surface"]))
            painter.drawRoundedRect(check, 4, 4)
            if marked:
                painter.drawPixmap(check, glyph("check", "#ffffff", s))
        x = left+round(51*z)
        if r.width() >= 325*z:
            sz = round(36*z)
            pm = app_pixmap(p.icon, p.section, p.name, sz)
            target = pm.size().scaled(sz, sz, Qt.KeepAspectRatio)
            painter.drawPixmap(QRect(x+(sz-target.width())//2, cy-target.height()//2,
                                     target.width(), target.height()), pm)
            x += sz + round(14*z)
        def draw(val, pos, y, width, px, ink, strong=False, align=Qt.AlignLeft):
            f = QFont(opt.font)
            f.setPixelSize(round(px*z))
            f.setWeight(QFont.DemiBold if strong else QFont.Normal)
            painter.setPen(QColor(color[ink]))
            painter.setFont(f)
            fm = QFontMetrics(f)
            rect = QRect(pos, y-fm.height()//2, max(1, width), fm.height())
            painter.drawText(rect, align | Qt.AlignVCenter, fm.elidedText(val, Qt.ElideRight, max(1, width)))
        meta = p.key if p.app else p.summary or p.section or p.arch
        amount = size(p.kib)
        width = round(95*z) if r.width() >= 290*z else 0
        avail = right-x-width-round(18*z)
        if p.local:
            meta = p.origin + ("  ·  " + p.version if p.version != "—" else "")
        else:
            meta = "APT  ·  " + meta
        if duplicate:
            meta = t("Doublon ?  ·  ", "Duplicate?  ·  ") + meta
        if p.safeguard:
            meta = t("Protégé  ·  ", "Protected  ·  ") + meta
        if self.win.sorter.currentIndex() in (3, 4):
            meta = date_text(p, short=True) + "  ·  " + meta
        draw(p.name, x, cy-round(10*z), avail, 15, "text", True)
        if width:
            draw(amount, right-width-round(18*z), cy, width, 13, "quiet", False, Qt.AlignRight)
        else:
            meta = amount + "  ·  " + meta
        draw(meta, x, cy+round(11*z), avail, 12, "quiet")
        painter.restore()
