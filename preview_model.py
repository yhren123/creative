# -*- coding: utf-8 -*-
"""模型预览：把 models/ 和 sprites/ 里每个模型渲染成一张对比图，不启动桌宠。

    python preview_model.py            # 输出 preview_models.png
    python preview_model.py 2          # 放大 2 倍
"""
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

from PySide6.QtCore import QRectF, Qt                      # noqa: E402
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen   # noqa: E402
from PySide6.QtWidgets import QApplication                 # noqa: E402

from pet_model import ModelError, Pose, registry            # noqa: E402

POSES = (
    ("待机", Pose(breath=0.6)),
    ("眨眼+看右", Pose(blink=0.75, gaze_x=0.8, gaze_y=0.3, head=0.2)),
    ("张嘴+歪头", Pose(mouth=0.9, tilt=0.6, gaze_x=-0.7)),
)


def checker(p, rect, cell=8):
    p.fillRect(rect, QColor("#ffffff"))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#e8e8ee"))
    y = 0
    while y * cell < rect.height():
        x = 0
        while x * cell < rect.width():
            if (x + y) % 2 == 0:
                p.drawRect(QRectF(rect.x() + x * cell, rect.y() + y * cell, cell, cell))
            x += 1
        y += 1


def main():
    scale = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
    app = QApplication([])
    app.setFont(QFont("Microsoft YaHei", 9))
    registry.configure(os.path.join(ROOT, "sprites"), os.path.join(ROOT, "models"))
    specs = registry.list_specs()
    if not specs:
        print("没有找到任何模型")
        return 1

    cw = max(int(s.width) for s in specs) + 20
    ch = max(int(s.height) for s in specs) + 20
    cols, rows = len(POSES), len(specs)
    sheet = QImage(int((cw * cols) * scale), int((ch * rows) * scale),
                   QImage.Format.Format_ARGB32)
    sheet.fill(QColor("#f4f4f7"))
    p = QPainter(sheet)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    p.scale(scale, scale)

    for r, spec in enumerate(specs):
        try:
            model = registry.load(spec.id)
        except ModelError as ex:
            print("[跳过] %s：%s" % (spec.id, ex))
            continue
        for c, (name, pose) in enumerate(POSES):
            cell = QRectF(c * cw, r * ch, cw, ch)
            checker(p, cell)
            p.setPen(QPen(QColor("#c9c9d2"), 1))
            p.drawRect(cell)
            w, h = model.width, model.height
            p.save()
            p.translate(cell.x() + (cw - w) / 2, cell.y() + (ch - h) / 2)
            model.paint(p, QRectF(0, 0, w, h), pose)
            p.restore()
            if r == 0:
                p.setPen(QColor("#55555f"))
                p.drawText(QRectF(cell.x() + 6, cell.y() + 4, cw - 12, 16),
                           Qt.AlignmentFlag.AlignLeft, name)
        p.setPen(QColor("#22222a"))
        p.drawText(QRectF(c * 0 + 6, r * ch + ch - 20, cw - 12, 16),
                   Qt.AlignmentFlag.AlignLeft, spec.id)
        print("[ok] %-12s %-12s %sx%s  %s" % (spec.id, spec.kind,
                                             int(model.width), int(model.height), spec.label))
    p.end()
    out = os.path.join(ROOT, "preview_models.png")
    sheet.save(out)
    print("已输出：", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
