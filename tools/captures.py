#!/usr/bin/python3
"""Capturer l’interface de démonstration avec le thème d’icônes disponible localement."""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE/"src"))
from PyQt5.QtCore import Qt, QSettings, QTimer, QPoint
from PyQt5.QtGui import QPainter
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication
from workshop import Workshop
from paqlift import application, Window, Review, simulate

DEST = BASE / "docs" / "captures"


def capture(folder, animate):
    app = application()
    prefs = QSettings(str(folder/"capture.ini"), QSettings.IniFormat)
    window = Window(True, settings=prefs)
    window.resize(1320, 864)
    window.show()
    QTest.qWait(330)
    DEST.mkdir(parents=True, exist_ok=True)

    def shot(obj, name):
        QTest.qWait(275)
        if not obj.grab().save(str(DEST / (name+".png"))):
            raise RuntimeError(name)

    shot(window, "sombre")
    window.toggle_theme()
    shot(window, "clair")
    window.toggle_theme()
    window.resize(736, 590)
    shot(window, "compact")
    window.resize(1320, 864)
    window.activate_group(0)
    shot(window, "applications")
    dialog = Workshop(window)
    dialog.show()
    for index, name in [(0, "stockage"), (1, "sources"), (2, "historique"), (4, "utilisation"), (7, "bureau")]:
        if index:
            dialog.open_page(index)
        for _ in range(200):
            if not dialog.job:
                break
            QTest.qWait(10)
        assert not dialog.job
        shot(dialog, name)
    dialog.close()
    window.activateWindow()
    review = Review(window, window.data, simulate(window.data, ["blender"]), False, True)
    review.show()
    shot(review, "simulation")
    review.close()
    window.theme = "contraste"
    window.zoom = 1.5
    window.resize(1010, 650)
    window.design()
    shot(window, "contraste")
    window.theme = "sombre"
    window.zoom = 1.0
    window.resize(1320, 864)
    window.design()
    window.activate_group(0)
    window.list.setCurrentIndex(window.model.index(0))
    window.activateWindow()
    QTest.qWait(350)
    if not animate:
        window.close()
        return

    steps = []
    def take(tenths=1):
        QTest.qWait(110)
        pix = window.grab()
        dialog = app.activeModalWidget()
        if dialog:
            painter = QPainter(pix)
            painter.setOpacity(.42)
            painter.fillRect(pix.rect(), Qt.black)
            painter.setOpacity(1)
            painter.drawPixmap((pix.width()-dialog.width())//2,
                               (pix.height()-dialog.height())//2, dialog.grab())
            painter.end()
        target = folder/f"step{len(steps)}.png"
        pix.save(str(target))
        steps.append((target, tenths))

    window.home()
    take(10)
    for i in range(13, 21):
        window.dashboard.graph.pick(i)
        take(1)
    window.dashboard.set_period(7)
    take(10)
    window.dashboard.set_period(30)
    window.toggle_theme()
    take(11)
    window.toggle_theme()
    window.dashboard.metrics[0].click()
    QTest.qWait(180)
    window.focus_search()
    for char in "blender":
        QTest.keyClicks(window.search, char)
        QTest.qWait(70)
        take(2)
    QTest.keyClick(window.list, Qt.Key_Space)
    take(11)
    def read_confirmation():
        d = app.activeModalWidget()
        if d:
            take(30)
            d.reject()
    QTimer.singleShot(350, read_confirmation)
    window.detail.preview.click()
    QTest.qWait(720)
    window.search.clear()
    window.clear_marks()
    window.activate_group(2)
    take()
    take(15)
    window.toggle_theme()
    take(12)
    window.activate_group(0)
    take()
    take(12)
    window.home()
    take(14)
    window.close()
    pos = 0
    for target, repeat in steps:
        for _ in range(repeat):
            (folder/f"{pos:04d}.png").symlink_to(target.name)
            pos += 1
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-framerate", "10",
                    "-i", str(folder/"%04d.png"), "-vf",
                    "scale=920:-2:flags=lanczos,split[x][y];[x]palettegen=stats_mode=diff[p];"
                    "[y][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle",
                    "-loop", "0", str(DEST/"visite.gif")], check=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        capture(Path(tmp), "--gif" in sys.argv and bool(shutil.which("ffmpeg")))
