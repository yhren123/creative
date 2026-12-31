# -*- coding: utf-8 -*-
"""独立跑一次 Live2D 视图：验证模型能加载、能出画面（开发自测用）"""
import os
import sys

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter, QColor
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live2d_view
from pet_model import registry

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "build", "live2d_test.png")
MODEL_ID = sys.argv[2] if len(sys.argv) > 2 else "feiyu_live2d"


def main():
    live2d_view.ensure_scheme()
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts, True)
    app = QApplication(sys.argv)
    registry.configure("sprites", "models")
    spec = registry.get_spec(MODEL_ID)
    win = QWidget(None, Qt.WindowType.FramelessWindowHint)
    win.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    win.resize(420, 600)
    lay = QVBoxLayout(win)
    lay.setContentsMargins(0, 0, 0, 0)
    view = live2d_view.Live2DView(spec.id, os.path.basename(spec.entry_path), spec.label, win)
    lay.addWidget(view)
    state = {"ready": False}

    def on_ready(info):
        print("READY", info)
        state["ready"] = True
        QTimer.singleShot(2500, shot)

    def on_err(msg):
        print("ERROR", msg)

    view.modelReady.connect(on_ready)
    view.modelError.connect(on_err)
    view.loadFailed.connect(on_err)
    view._bridge.log.connect(lambda m: print("LOG", m))
    win.move(200, 100)
    win.show()
    view.load()

    def shot():
        img = win.grab().toImage()
        img.save(OUT)
        print("SAVED", OUT, img.size())
        # 也保存一张垫了深色底的，便于肉眼看清
        bg = QImage(img.size(), QImage.Format.Format_ARGB32)
        bg.fill(QColor(40, 44, 52))
        p = QPainter(bg)
        p.drawImage(0, 0, img)
        p.end()
        bg.save(OUT.replace(".png", "_bg.png"))
        QTimer.singleShot(300, app.quit)

    QTimer.singleShot(15000, app.quit)
    app.exec()


if __name__ == "__main__":
    main()
