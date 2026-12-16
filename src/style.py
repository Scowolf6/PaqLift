"""Identité visuelle et pictogrammes vectoriels de PaqLift."""
from pathlib import Path
from functools import lru_cache

from PyQt5.QtCore import Qt, QRectF
from PyQt5.QtGui import QColor, QIcon, QPainter, QPixmap, QFont

VERSION = "5.0.0"
ASSETS = Path(__file__).resolve().parent.parent / "assets"
if not (ASSETS / "paqlift-128.png").is_file():
    ASSETS = Path("/usr/share/paqlift")
LOGO = ASSETS / "paqlift-128.png"

# Traits dans un canevas de 24 × 24. Les icônes sont redessinées à chaque changement de thème.
PATHS = {
    "grid": "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
    "box": "M12 2l9 5v10l-9 5-9-5V7z M3 7l9 5 9-5 M12 12v10 M7.5 4.5l9 5",
    "big": "M3 17h3v4H3z M10 10h3v11h-3z M17 3h3v18h-3z",
    "hand": "M5 11V4a2 2 0 1 1 4 0v7-8a2 2 0 1 1 4 0v8-6a2 2 0 1 1 4 0v6-3a2 2 0 1 1 4 0v7a7 7 0 0 1-7 7h-2c-3 0-5-2-7-5l-3-4a2 2 0 0 1 3-2l2 2",
    "library": "M3 3h4v18H3z M10 3v18 M14 5l4-1 4 15-4 1z",
    "chip": "M5 5h14v14H5z M9 9h6v6H9z M9 2v3 M15 2v3 M9 19v3 M15 19v3 M2 9h3 M2 15h3 M19 9h3 M19 15h3",
    "layers": "M2 7l10-5 10 5-10 5z M2 12l10 5 10-5 M2 17l10 5 10-5",
    "file": "M5 2h9l5 5v15H5z M14 2v6h5 M8 13h8 M8 17h5",
    "cache": "M3 6c0-5 18-5 18 0v12c0 5-18 5-18 0z M3 6c0 5 18 5 18 0 M3 12c0 5 18 5 18 0",
    "export": "M12 3v12 M7 10l5 5 5-5 M3 15v5h18v-5",
    "refresh": "M21 4v6h-6 M3 20v-6h6 M4 9a8.5 8.5 0 0 1 15-3l2 4 M20 15a8.5 8.5 0 0 1-15 3l-2-4",
    "search": "M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 0 1 15 0 M16 16l5 5",
    "access": "M14 4a2 2 0 1 1-4 0 2 2 0 1 1 4 0 M3 8l9 1 9-1 M12 9v5 M7 22l5-8 5 8",
    "help": "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M9 9a3.1 3.1 0 1 1 5 2.4L12 13v1 M12 17v.5",
    "moon": "M21 14A9.3 9.3 0 0 1 10 3a9.3 9.3 0 1 0 11 11z",
    "sun": "M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0 M12 2v2 M12 20v2 M2 12h2 M20 12h2 M5 5l1.5 1.5 M17.5 17.5L19 19 M5 19l1.5-1.5 M17.5 6.5L19 5",
    "menu": "M3 5h18 M3 12h18 M3 19h18",
    "check": "M4 12l5 5L20 6",
    "next": "M9 5l7 7-7 7",
    "trash": "M3 6h18 M5 6l1 15h12l1-15 M9 6V3h6v3 M10 10v7 M14 10v7",
    "eye": "M2 12c5-10 15-10 20 0-5 10-15 10-20 0z M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
    "warn": "M12 3l10 18H2z M12 9v5 M12 17v.5",
    "close": "M5 5l14 14 M5 19L19 5",
    "shield": "M12 2l8 3v6c0 5-3 8-8 11-5-3-8-6-8-11V5z M8 12l3 3 5-6",
    "drive": "M2 14l3-9h14l3 9v5H2z M2 14h20 M6 16.5h1 M10 16.5h1",
    "sort": "M3 6h14 M3 12h10 M3 18h7 M18 10v10 M15 17l3 3 3-3",
}
NAV = ("grid", "box", "big", "hand", "library", "chip", "layers", "file", "cache")


@lru_cache(maxsize=192)
def glyph(key, color, sz=20):
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="{}" height="{}" viewBox="0 0 24 24">'
           '<path fill="none" stroke="{}" stroke-linecap="round" stroke-linejoin="round" '
           'stroke-width="1.85" d="{}"/></svg>').format(sz*2, sz*2, color, PATHS[key])
    pix = QPixmap()
    pix.loadFromData(svg.encode(), "svg")
    pix.setDevicePixelRatio(2)
    return pix


def icon(name, color, size=20):
    return QIcon(glyph(name, color, size))


@lru_cache(maxsize=360)
def app_pixmap(name, section, title, side):
    if name:
        if name.startswith(("/usr/share/", "/opt/", "/usr/local/share/")):
            image = QIcon(name)
        elif "/" not in name:
            image = QIcon.fromTheme(name)
        else:
            image = QIcon()
        pm = image.pixmap(side * 2, side * 2)
        if not pm.isNull():
            return pm
    colors = ["#4948c5", "#087263", "#b84434", "#7240b4", "#275caf", "#9d4075"]
    image = QPixmap(side*2, side*2)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(colors[sum(map(ord, title)) % len(colors)]))
    painter.drawRoundedRect(QRectF(1, 1, side*2-2, side*2-2), side*.50, side*.50)
    painter.setPen(Qt.white)
    f = QFont()
    f.setPixelSize(side)
    f.setBold(True)
    painter.setFont(f)
    painter.drawText(image.rect(), Qt.AlignCenter, title[:1].upper() or "?")
    painter.end()
    return image


def palette(theme):
    shared = dict(side="#171932", sidetext="#d4d6ef", sidequiet="#a6aed2",
                  sidehover="#292c4e", selected="#5343d1", active="#4935cb",
                  activeover="#3824af", warn="#8b4000", warnbg="#fff1d9", danger="#b62540",
                  green="#046450", mint="#d4f7ed", linefocus="#7050ed")
    if theme == "sombre":
        shared.update(bg="#141529", surface="#1d2038", text="#f5f5ff", quiet="#bcc3db",
                      stroke="#393f5c", tint="#302b57", purple="#c1b6ff", hover="#282c49",
                      border="#858dab", mint="#154238", green="#8af5d5", warn="#ffcf87",
                      warnbg="#4d331e", active="#5945cf", activeover="#4932be", linefocus="#bea7ff")
    elif theme == "contraste":
        shared.update(bg="#000000", surface="#000000", text="#ffffff", quiet="#ffffff",
                      stroke="#aaaaaa", tint="#172f58", purple="#fff15b", hover="#153957",
                      border="#ffffff", mint="#03372d", green="#a4ffce", warn="#ffe548",
                      warnbg="#291800", active="#2443a5", activeover="#263872", linefocus="#ffff00",
                      side="#030303", sidetext="#ffffff", sidequiet="#ffffff", selected="#2649ae")
    else:
        shared.update(bg="#f5f6fc", surface="#ffffff", text="#191c36", quiet="#59617d",
                      stroke="#e0e3ef", tint="#eeebff", purple="#5140c9", hover="#f4f4fe",
                      border="#8289a4")
    return shared


def css(c, factor):
    values = {**c, "asset":str(ASSETS), "f": round(14*factor), "small": round(12*factor), "h": round(29*factor),
              "sub":round(20*factor), "logo":round(23*factor), "pad":round(10*factor)}
    return """
    QWidget {font-size:%(f)spx; color:%(text)s; selection-background-color:%(active)s;
             selection-color:white; background:transparent;}
    QMainWindow,QDialog,QWidget#body,QScrollArea#base {background:%(bg)s;}
    QLabel[role="big"] {font-size:%(h)spx; font-weight:700; letter-spacing:-0.6px;}
    QLabel[role="heading"] {font-size:%(sub)spx; font-weight:700;}
    QLabel[role="strong"] {font-weight:600;}
    QLabel[role="small"], QLabel[role="muted"] {color:%(quiet)s;}
    QLabel[role="small"], QLabel[role="legend"] {font-size:%(small)spx;}
    QLabel[role="legend"] {color:%(quiet)s; font-weight:600;}
    QLabel[role="mint"],QLabel[role="tag"],QLabel[role="warning"] {padding:5px 9px;
             font-weight:600; font-size:%(small)spx; border-radius:8px;}
    QLabel[role="mint"] {background:%(mint)s; color:%(green)s;}
    QLabel[role="tag"] {background:%(tint)s; color:%(purple)s;}
    QLabel[role="warning"] {background:%(warnbg)s; color:%(warn)s;}
    QFrame#card,QFrame#sheet,QListWidget,QPlainTextEdit {background:%(surface)s;
             border:1px solid %(stroke)s; border-radius:15px;}
    QFrame#rule {background:%(stroke)s; border:none; max-height:1px;}
    QFrame#sidebar,QScrollArea#nav {background:%(side)s; border:none;}
    QFrame#sidebar QLabel {color:%(sidetext)s;}
    QFrame#sidebar QLabel[role="brand"] {font-size:%(logo)spx; font-weight:700; color:white;}
    QFrame#sidebar QLabel[role="section"] {font-size:%(small)spx; font-weight:600;
            letter-spacing:1px; color:%(sidequiet)s;}
    QFrame#sidebar QLabel[role="version"] {font-size:%(small)spx; color:#c6c5fa;
             background:#313459; padding:4px 6px; border-radius:6px; font-weight:600;}
    QFrame#sidebar QFrame#divider {background:#343956; max-height:1px;}
    QPushButton,QToolButton,QComboBox,QLineEdit {border-radius:10px; padding:9px 13px;
            background:%(surface)s; border:1px solid %(stroke)s; font-weight:500;}
    QLineEdit {padding:10px 9px; font-weight:400;}
    QComboBox {padding-right:18px;}
    QComboBox::drop-down {border:none; width:30px;}
    QComboBox::down-arrow {image:url("%(asset)s/down.svg"); width:16px; height:16px;}
    QPushButton:hover,QComboBox:hover,QToolButton:hover {background:%(hover)s; border-color:%(border)s;}
    QPushButton:pressed {background:%(tint)s;}
    QPushButton[role="primary"] {color:white; background:%(active)s; border-color:%(active)s;
                                 padding:12px 14px; font-weight:600;}
    QPushButton[role="primary"]:hover {background:%(activeover)s;}
    QPushButton[role="destructive"] {background:%(danger)s; color:white; font-weight:600;}
    QPushButton[role="destructive"]:hover {background:#8e1b30;}
    QPushButton[role="link"] {color:%(purple)s; border:1px solid transparent; background:transparent; padding:6px 8px;}
    QPushButton[role="link"]:hover {background:%(tint)s;}
    QPushButton[role="side"] {text-align:left; color:%(sidetext)s; background:transparent;
                               padding:7px 10px; border:1px solid transparent; border-radius:9px;}
    QPushButton[role="side"]:hover {background:%(sidehover)s;}
    QPushButton[role="side"]:checked {color:white; background:%(selected)s; font-weight:600;}
    QPushButton:disabled,QPushButton[role="destructive"]:disabled,QPushButton[role="primary"]:disabled
             {background:%(stroke)s; color:%(quiet)s; border:1px solid %(stroke)s;}
    QPushButton:focus,QToolButton:focus,QComboBox:focus,QLineEdit:focus,QListView:focus,
    QPlainTextEdit:focus, QCheckBox:focus {border:2px solid %(linefocus)s;}
    QPushButton[role="side"]:focus {border:2px solid #77f2d5;}
    QPushButton[role="primary"]:focus,QPushButton[role="destructive"]:focus {border:2px solid #00b69a;}
    QAbstractItemView {outline:0; border:none; background:%(surface)s;}
    QComboBox QAbstractItemView {background:%(surface)s; border:1px solid %(stroke)s; padding:6px;}
    QCheckBox {spacing:9px; padding:4px 0px; border:2px solid transparent;}
    QCheckBox::indicator {width:17px; height:17px; background:%(surface)s; border:2px solid %(border)s;
                           border-radius:5px;}
    QCheckBox::indicator:checked {image:url("%(asset)s/check.svg"); background:%(active)s;
                                   border-color:%(active)s;}
    QCheckBox:disabled {color:%(quiet)s;}
    QListWidget {padding:7px;}
    QListWidget::item {padding:9px 5px;}
    QPlainTextEdit {padding:10px;}
    QScrollArea {border:none;}
    QScrollBar:vertical {background:transparent; width:10px; margin:0px;}
    QScrollBar:horizontal {background:transparent; height:10px; margin:0px;}
    QScrollBar::handle {background:%(border)s; border-radius:5px; min-height:30px; min-width:30px;}
    QScrollBar::add-line,QScrollBar::sub-line {height:0px; width:0px;}
    QScrollBar::add-page,QScrollBar::sub-page {background:transparent;}
    QTreeWidget {border:1px solid %(stroke)s; border-radius:10px; background:%(surface)s;
        selection-background-color:%(tint)s; selection-color:%(text)s;}
    QTreeWidget:focus {border:2px solid %(linefocus)s;}
    QTreeWidget::item {padding:10px 8px; border-bottom:1px solid %(stroke)s;}
    QTreeWidget::item:selected {background:%(tint)s; color:%(purple)s;}
    QTreeWidget::item:hover:!selected {background:%(hover)s;}
    QHeaderView::section {background:%(surface)s; color:%(quiet)s; padding:10px;
                         border:0; border-bottom:1px solid %(stroke)s; font-weight:600;}
    QToolTip {background:%(surface)s; padding:6px; color:%(text)s; border:1px solid %(border)s;}
    QProgressBar {border:none; background:%(tint)s; border-radius:2px; height:4px;}
    QProgressBar::chunk {background:%(active)s;}
    """ % values
