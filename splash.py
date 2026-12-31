# -*- coding: utf-8 -*-
"""启动动画。

打包成 exe 后双击到窗口出现之间要一秒上下（自解压 + 读两套立绘 + 建窗口），
这段时间给一块会动的卡片，比白屏或者「没反应」友好得多。

视觉参照设置面板：白卡片、圆角、#5686fe 主色；中间是应用图标在呼吸，
外面套一圈转动的进度环，底下一条走到底的进度条。
"""
import math
import os

from PySide6.QtCore import (QEasingCurve, QElapsedTimer, QPoint, QPointF,
                            QPropertyAnimation, QRectF, Qt, QTimer)
from PySide6.QtGui import (QBrush, QColor, QConicalGradient, QFont, QIcon,
                           QPainter, QPainterPath, QPen, QRadialGradient)
from PySide6.QtWidgets import QApplication, QWidget

ACCENT = "#5686fe"
CARD_BG = "#ffffff"
HAIR = "#e6eaf2"
TRACK = "#eef1f6"
TEXT = "#22252b"
TEXT_MUTED = "#9aa1b1"

CARD_RADIUS = 20
SHADOW = 12          # 四周留给投影的空白
ICON_SIZE = 84
RING_R = 58
TRACK_W = 216
TRACK_H = 4

# 文案上的小点，省得动画看起来卡死
DOT_STEP_MS = 320


def _alpha(color, a):
    c = QColor(color)
    c.setAlphaF(max(0.0, min(1.0, a)))
    return c


class SplashScreen(QWidget):
    """启动等待页：全自绘动画，加载完成后淡出"""

    W = 344          # 320 卡片 + 两侧阴影
    H = 286

    def __init__(self, icon_path="", parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint
                            | Qt.WindowType.WindowStaysOnTopHint
                            | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFixedSize(self.W, self.H)

        self._stage = "正在唤醒肥鱼"
        self._target = 0.0     # 目标进度 0~1
        self._shown = 0.0      # 平滑后的显示进度
        self._clock = QElapsedTimer()
        self._clock.start()
        self._fade = None

        self._icon = None
        if icon_path and os.path.exists(icon_path):
            pm = QIcon(icon_path).pixmap(ICON_SIZE, ICON_SIZE)
            if not pm.isNull():
                self._icon = pm

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)

        self._center_on_screen()

    # ---------- 对外 ----------
    def set_stage(self, percent, text):
        self._stage = text
        self._target = max(self._target, min(100.0, float(percent)) / 100.0)
        self.update()

    def finish(self):
        """淡出并关闭"""
        self._timer.stop()
        anim = QPropertyAnimation(self, b"windowOpacity", self)
        anim.setDuration(260)
        anim.setStartValue(1.0)
        anim.setEndValue(0.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.finished.connect(self.hide)
        anim.finished.connect(self.deleteLater)
        self._fade = anim
        anim.start()

    # ---------- 内部 ----------
    def _center_on_screen(self):
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        geo = screen.availableGeometry()
        self.move(geo.center() - QPoint(self.W // 2, self.H // 2))

    def _tick(self):
        self._shown += (self._target - self._shown) * 0.16
        self.update()

    # ---------- 绘制 ----------
    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        now = self._clock.elapsed() / 1000.0

        # 卡片画在 (SHADOW, SHADOW) 起，外面的留白用来画投影
        p.translate(SHADOW, SHADOW)
        self._paint_shadow(p)
        self._paint_card(p)
        self._paint_glow(p, now)
        self._paint_ring(p, now)
        self._paint_icon(p, now)
        self._paint_title(p)
        self._paint_stage(p)
        self._paint_track(p)
        p.end()

    def _paint_shadow(self, p):
        """一层层叠出来的柔光投影：纯白卡片压在浅色桌面上本来会看不见"""
        w, h = self.W - SHADOW * 2, self.H - SHADOW * 2
        for i in range(8, 0, -1):
            grow = i * 0.9
            rect = QRectF(-grow, -grow + 2.0, w + grow * 2, h + grow * 2)
            path = QPainterPath()
            path.addRoundedRect(rect, CARD_RADIUS + grow, CARD_RADIUS + grow)
            p.fillPath(path, QColor(28, 44, 76, 4 + int(i * 1.1)))

    def _paint_card(self, p):
        w, h = self.W - SHADOW * 2, self.H - SHADOW * 2
        path = QPainterPath()
        path.addRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1),
                            CARD_RADIUS, CARD_RADIUS)
        p.fillPath(path, QColor(CARD_BG))
        p.setPen(QPen(QColor("#dbe3f0"), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)

    def _paint_glow(self, p, now):
        cx, cy = self.W / 2, 92
        pulse = 0.5 + 0.5 * math.sin(now * 2.0)
        radius = 88 + 6 * pulse
        grad = QRadialGradient(cx, cy, radius)
        grad.setColorAt(0.0, _alpha(ACCENT, 0.20 + 0.08 * pulse))
        grad.setColorAt(0.55, _alpha(ACCENT, 0.07))
        grad.setColorAt(1.0, _alpha(ACCENT, 0.0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(grad))
        p.drawEllipse(QPointF(cx, cy), radius, radius)

    def _paint_ring(self, p, now):
        cx, cy = self.W / 2, 92
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(_alpha(ACCENT, 0.14), 3))
        p.drawEllipse(QPointF(cx, cy), RING_R, RING_R)

        grad = QConicalGradient(cx, cy, -now * 90)
        grad.setColorAt(0.00, _alpha(ACCENT, 0.0))
        grad.setColorAt(0.12, _alpha(ACCENT, 1.0))
        grad.setColorAt(0.45, _alpha(ACCENT, 0.35))
        grad.setColorAt(1.00, _alpha(ACCENT, 0.0))
        p.setPen(QPen(QBrush(grad), 3.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(cx, cy), RING_R, RING_R)

        angle = math.radians(-now * 90 - 90)
        px = cx + RING_R * math.cos(angle)
        py = cy + RING_R * math.sin(angle)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(_alpha(ACCENT, 0.9)))
        p.drawEllipse(QPointF(px, py), 3.2, 3.2)

    def _paint_icon(self, p, now):
        cx, cy = self.W / 2, 92
        scale = 1.0 + 0.035 * math.sin(now * 2.4)
        p.save()
        p.translate(cx, cy)
        p.scale(scale, scale)
        if self._icon is not None:
            p.drawPixmap(QPointF(-ICON_SIZE / 2, -ICON_SIZE / 2), self._icon)
        else:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(ACCENT))
            p.drawEllipse(QPointF(0, 0), ICON_SIZE / 2, ICON_SIZE / 2)
        p.restore()

    def _paint_title(self, p):
        font = QFont(self.font())
        font.setPixelSize(19)
        font.setBold(True)
        p.setFont(font)
        p.setPen(QColor(TEXT))
        p.drawText(QRectF(0, 168, self.W, 26),
                   Qt.AlignmentFlag.AlignCenter, "Ciallo~")

    def _paint_stage(self, p):
        font = QFont(self.font())
        font.setPixelSize(12)
        p.setFont(font)
        p.setPen(QColor(TEXT_MUTED))
        dots = "." * (int(self._clock.elapsed() / DOT_STEP_MS) % 4)
        p.drawText(QRectF(0, 196, self.W, 20),
                   Qt.AlignmentFlag.AlignCenter, self._stage + dots)

    def _paint_track(self, p):
        x = (self.W - TRACK_W) / 2
        y = 226
        path = QPainterPath()
        path.addRoundedRect(QRectF(x, y, TRACK_W, TRACK_H), TRACK_H / 2, TRACK_H / 2)
        p.fillPath(path, QColor(TRACK))

        w = TRACK_W * self._shown
        if w <= 1:
            return
        path = QPainterPath()
        path.addRoundedRect(QRectF(x, y, w, TRACK_H), TRACK_H / 2, TRACK_H / 2)
        p.fillPath(path, QColor(ACCENT))

        sweep = (self._clock.elapsed() / 900.0) % 1.0
        sx = x - 60 + sweep * (TRACK_W + 120)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(_alpha("#FFFFFF", 0.45)))
        p.drawRoundedRect(QRectF(sx, y, 44, TRACK_H), TRACK_H / 2, TRACK_H / 2)
