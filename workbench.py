# -*- coding: utf-8 -*-
"""工作台窗口：按 Stitch 设计稿（Fluent）重做的提示词管理工作台。

左侧 190px 两级导航，右侧内容区：
  标签管理        —— 模型 tab + 搜索 + 左分类标签树 + 右列表 / 标签详情卡
  提示词管理     —— 模型 tab + 搜索 + 左分类标签树 + 右提示词卡片列表（行内表单编辑）
提示词没有主次 / 变体 / 中英文之分，一个标签下就是多条平级提示词（名称 / 文本 / 备注）。
样式跟随两套主题（白色 / 黑色亚克力），窗口无边框、圆角面板、可拖动。
"""
from __future__ import annotations

import sys
import threading
import os
import shutil
import uuid

import ai
import prompt_ai
import prompt_store as ps

from PySide6.QtCore import Qt, QSize, QRect, QRectF, QPointF, QByteArray, QEvent, QTimer, QObject, Signal
from PySide6.QtGui import (QIcon, QPixmap, QImage, QPainter, QColor, QPen, QPolygonF, QFont)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                               QFrame, QLineEdit, QStackedWidget, QPlainTextEdit,
                               QComboBox, QButtonGroup, QTreeWidget, QTreeWidgetItem,
                               QSplitter, QDialog, QGridLayout, QMenu, QFileDialog, QSlider,
                               QScrollArea, QSizePolicy, QAbstractButton,
                               QApplication, QStyledItemDelegate, QStyle)

import theme


# ------------------------------------------------------------
# 矢量图标：统一把 SVG path 画出来，主题色跟随当前状态
# ------------------------------------------------------------
_ICON_PATHS = {
    "sell": "M21.41 11.58l-9-9C12.05 2.22 11.55 2 11 2H4c-1.1 0-2 .9-2 2v7c0 .55.22 1.05.59 1.42l9 9"
            "c.36.36.86.58 1.41.58s1.05-.22 1.41-.59l7-7c.37-.36.59-.86.59-1.41s-.23-1.06-.59-1.42z"
            "M5.5 7C4.67 7 4 6.33 4 5.5S4.67 4 5.5 4 7 4.67 7 5.5 6.33 7 5.5 7z",
    "close": "M19 6.41L17.59 5 12 10.59 6.41 5 5 6.41 10.59 12 5 17.59 6.41 19 12 13.41 17.59 19 19 17.59 13.41 12z",
    "search": "M15.5 14h-.79l-.28-.27C15.41 12.59 16 11.11 16 9.5 16 5.91 13.09 3 9.5 3S3 5.91 3 9.5 5.91 16 9.5 16"
              "c1.61 0 3.09-.59 4.23-1.57l.27.28v.79l5 4.99L20.49 19l-4.99-5zm-6 0C7.01 14 5 11.99 5 9.5S7.01 5 9.5 5"
              " 14 7.01 14 9.5 11.99 14 9.5 14z",
    "add": "M19 13h-6v6h-2v-6H5v-2h6V5h2v6h6v2z",
    "folder": "M10 4H4c-1.1 0-1.99.9-1.99 2L2 18c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V8c0-1.1-.9-2-2-2h-8l-2-2z",
    "folder_open": "M20 6h-8l-2-2H4c-1.1 0-1.99.9-1.99 2L2 18c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V8c0-1.1-.9-2-2-2z"
                   "m0 12H4V8h16v10z",
    "label": "M17.63 5.84C17.27 5.33 16.67 5 16 5L5 5.01C3.9 5.01 3 5.9 3 7v10c0 1.1.9 1.99 2 1.99L16 19"
             "c.67 0 1.27-.33 1.63-.84L22 12l-4.37-6.16z",
    "expand_more": "M16.59 8.59L12 13.17 7.41 8.59 6 10l6 6 6-6z",
    "edit": "M3 17.25V21h3.75L17.81 9.94l-3.75-3.75L3 17.25z"
            "M20.71 7.04c.39-.39.39-1.02 0-1.41l-2.34-2.34c-.39-.39-1.02-.39-1.41 0l-1.83 1.83 3.75 3.75 1.83-1.83z",
    "delete": "M6 19c0 1.1.9 2 2 2h8c1.1 0 2-.9 2-2V7H6v12z"
              "M19 4h-3.5l-1-1h-5l-1 1H5v2h14V4z",
    "chevron_right": "M10 6L8.59 7.41 13.17 12l-4.58 4.59L10 18l6-6z",
    "description": "M14 2H6c-1.1 0-1.99.9-1.99 2L4 20c0 1.1.89 2 1.99 2H18c1.1 0 2-.9 2-2V8l-6-6z"
                   "m2 12V9.5L15.5 4H18v10H6z",
    "light_mode": "M12 7c-2.76 0-5 2.24-5 5s2.24 5 5 5 5-2.24 5-5-2.24-5-5-5z"
                  "M2 13h2c.55 0 1-.45 1-1s-.45-1-1-1H2c-.55 0-1 .45-1 1s.45 1 1 1z"
                  "M20 13h2c.55 0 1-.45 1-1s-.45-1-1-1h-2c-.55 0-1 .45-1 1s.45 1 1 1z"
                  "M11 2v2c0 .55.45 1 1 1s1-.45 1-1V2c0-.55-.45-1-1-1s-1 .45-1 1z"
                  "M11 20v2c0 .55.45 1 1 1s1-.45 1-1v-2c0-.55-.45-1-1-1s-1 .45-1 1z"
                  "M5.99 4.58c-.39-.39-1.03-.39-1.41 0-.39.39-.39 1.03 0 1.41l1.06 1.06c.39.39 1.03.39 1.41 0"
                  " .39-.39.39-1.03 0-1.41L5.99 4.58z"
                  "M18.36 16.95c-.39.39-.39 1.03 0 1.41.39.39 1.03.39 1.41 0l1.06-1.06c.39-.39.39-1.03 0-1.41"
                  " -.39-.39-1.03-.39-1.41 0l-1.06 1.06z"
                  "M19.42 5.99c.39-.39.39-1.03 0-1.41-.39-.39-1.03-.39-1.41 0l-1.06 1.06c-.39.39-.39 1.03 0 1.41"
                  " .39.39 1.03.39 1.41 0l1.06-1.06z"
                  "M7.05 18.36l-1.06 1.06c-.39.39-.39 1.03 0 1.41.39.39 1.03.39 1.41 0l1.06-1.06c.39-.39.39-1.03"
                  " 0-1.41-.39-.39-1.03-.39-1.41 0z",
    "dark_mode": "M12 2c-5.52 0-10 4.48-10 10s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2z"
                 "m0 18c-4.41 0-8-3.59-8-8 0-.28.03-.55.07-.82.04.42.2.81.5 1.12"
                 " 1.56 1.56 4.09 1.56 5.66 0 1.57-1.57 1.57-4.11 0-5.68-.31-.3-.7-.46-1.12-.5"
                 " C9.45 4.03 9.72 4 10 4c4.41 0 8 3.59 8 8s-3.59 8-8 8z",
    "search_off": "M15.5 14h-.79l-.28-.27C15.41 12.59 16 11.11 16 9.5 16 5.91 13.09 3 9.5 3S3 5.91 3 9.5 5.91 16 9.5 16"
                  "c1.61 0 3.09-.59 4.23-1.57l.27.28v.79l5 4.99L20.49 19l-4.99-5zm-6 0C7.01 14 5 11.99 5 9.5S7.01 5 9.5 5"
                  " 14 7.01 14 9.5 11.99 14 9.5 14z",
    "label_off": "M17.63 5.84C17.27 5.33 16.67 5 16 5L5 5.01C3.9 5.01 3 5.9 3 7v10c0 1.1.9 1.99 2 1.99L16 19"
                 "c.67 0 1.27-.33 1.63-.84L22 12l-4.37-6.16z",
    "auto_awesome": "M19 9l1.25-2.75L23 5l-2.75-1.25L19 1l-1.25 2.75L15 5l2.75 1.25L19 9zm-7.5.5L9 4 6.5 9.5 1 12l5.5 2.5L9 20l2.5-5.5L17 12l-5.5-2.5zM19 15l-1.25 2.75L15 19l2.75 1.25L19 23l1.25-2.75L23 19l-2.75-1.25L19 15z",
    "copy": "M16 1H4c-1.1 0-2 .9-2 2v14h2V3h12V1zm3 4H8c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h11c1.1 0 2-.9 2-2V7c0-1.1-.9-2-2-2z"
            "m0 16H8V7h11v14z",
    "push_pin": "M16 9V4h1c.55 0 1-.45 1-1s-.45-1-1-1H7c-.55 0-1 .45-1 1s.45 1 1 1h1v5c0 1.66-1.34 3-3 3v2h5.97"
                "v7l1 3 1-3v-7H19v-2c-1.66 0-3-1.34-3-3z",
    "zoom_in": "M15.5 14h-.79l-.28-.27C15.41 12.59 16 11.11 16 9.5 16 5.91 13.09 3 9.5 3S3 5.91 3 9.5 5.91 16 9.5 16"
               "c1.61 0 3.09-.59 4.23-1.57l.27.28v.79l5 4.99L20.49 19l-4.99-5zm-6 0C7.01 14 5 11.99 5 9.5S7.01 5 9.5 5"
               " 14 7.01 14 9.5 11.99 14 9.5 14zm2.5-4h-2v2H9v-2H7V9h2V7h1v2h2v1z",
    "save": "M17 3H5c-1.11 0-2 .9-2 2v14c0 1.1.89 2 2 2h14c1.1 0 2-.9 2-2V7l-4-4zm-5 16c-1.66 0-3-1.34-3-3s1.34-3 3-3 3 1.34 3 3-1.34 3-3 3"
            "zm3-10H5V5h10v4z",
}


def _svg_icon(name, color, size=16):
    body = _ICON_PATHS.get(name, "")
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><path d="%s" fill="%s"/></svg>'
           % (body, color))
    r = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    r.render(p)
    p.end()
    return QIcon(pm)


def _icon_pix(name, color, size=16):
    return _svg_icon(name, color, size).pixmap(size, size)


def _icon_label(name, color, size=16):
    lb = QLabel()
    lb.setFixedSize(size, size)
    lb.setPixmap(_icon_pix(name, color, size))
    lb.setStyleSheet("background: transparent;")
    return lb


def _repolish(w):
    try:
        w.style().unpolish(w)
        w.style().polish(w)
    except Exception:
        pass


def _icon_btn_set_style(btn, icon_name, color, size=16):
    btn.setIcon(_svg_icon(icon_name, color, size))
    btn.setIconSize(QSize(size, size))


# ------------------------------------------------------------
# 小控件：开关、搜索框、拖拽分隔条
# ------------------------------------------------------------
class ToggleSwitch(QAbstractButton):
    """设计稿里的胶囊开关：40×22，开=强调色，关=轨道色，16px 白色圆钮"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setFixedSize(40, 22)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        on = self.isChecked()
        t = theme.current()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(t["accent"] if on else t["track_off"]))
        p.drawRoundedRect(QRectF(0, 0, 40, 22), 11, 11)
        p.setBrush(QColor(t["toggle_knob"] if on else t["panel"]))
        p.drawEllipse(QRectF(21 if on else 3, 3, 16, 16))


class SearchEdit(QLineEdit):
    """带放大镜图标的搜索框：图标在左，文字/占位符通过文本边距让出来，不重叠"""

    ICON_PAD = 30   # 左侧图标 + 间距

    def __init__(self, placeholder="搜索…", parent=None):
        super().__init__(parent)
        self.setPlaceholderText(placeholder)
        self.setClearButtonEnabled(True)
        self.setFixedHeight(34)
        self.setMinimumWidth(180)
        self.setTextMargins(self.ICON_PAD, 0, 0, 0)

    def _apply_pad(self):
        # QSS 的 padding 会在 polish 时覆盖内边距，统一用 textMargins 让出左侧图标位
        m = self.textMargins()
        if m.left() != self.ICON_PAD:
            self.setTextMargins(self.ICON_PAD, m.top(), m.right(), m.bottom())

    def showEvent(self, e):
        super().showEvent(e)
        self._apply_pad()

    def changeEvent(self, e):
        super().changeEvent(e)
        self._apply_pad()

    def paintEvent(self, e):
        super().paintEvent(e)
        t = theme.current()
        pm = _icon_pix("search", t["text_dim"], 16)
        p = QPainter(self)
        p.setOpacity(0.95)
        p.drawPixmap(10, (self.height() - 16) // 2, pm)
        p.end()


class _SplitHandle(QFrame):
    """QSplitter 的 12px 拖拽把手，中间 2×36 的竖条，hover 变强调色"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(12)
        self.setCursor(Qt.CursorShape.SplitHCursor)
        self._hover = False
        self._active = False
        self.setAutoFillBackground(False)

    def paintEvent(self, _):
        t = theme.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        # 不透明填充成面板底色：窗口级 QSS 会给这个 QFrame 刷底，自绘透明反而会透出画布黑
        p.fillRect(self.rect(), QColor(t["panel"]))
        p.setPen(Qt.PenStyle.NoPen)
        c = QColor(t["accent"] if (self._hover or self._active) else t["divider"])
        p.setBrush(c)
        w, h = self.width(), self.height()
        p.drawRoundedRect(QRectF((w - 2) / 2.0, (h - 36) / 2.0, 2, 36), 1, 1)
        p.end()

    def enterEvent(self, e):
        self._hover = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self.update()
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        self._active = True
        self.update()
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        self._active = False
        self.update()
        super().mouseReleaseEvent(e)




class _EllipsisLabel(QLabel):
    """单行省略标签：按可用宽度自动截断，带完整文本提示"""

    def __init__(self, text="", parent=None):
        super().__init__(parent)
        self._full = text or ""
        self.setToolTip(self._full)
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setWordWrap(False)
        self.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._apply()

    def _apply(self):
        fm = self.fontMetrics()
        self.setText(fm.elidedText(self._full, Qt.TextElideMode.ElideRight, max(0, self.width())))


class _TagTree(QTreeWidget):
    """带自绘的分类 / 标签 / 条数徽标的树（透明背景，选中态由 delegate 自己画）"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._tag_counts = {}
        self.setHeaderHidden(True)
        self.setColumnCount(1)
        self.setIndentation(16)
        self.setRootIsDecorated(False)
        self.setUniformRowHeights(True)
        self.setAnimated(False)
        self.setMouseTracking(True)
        self.setSelectionMode(QTreeWidget.SelectionMode.SingleSelection)
        self.setAllColumnsShowFocus(False)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.viewport().setAttribute(Qt.WidgetAttribute.WA_Hover, False)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setObjectName("wbTree")
        self.viewport().setObjectName("wbTreeViewport")
        self.viewport().setAutoFillBackground(False)
        self.setAutoFillBackground(False)
        from PySide6.QtGui import QPalette
        pal = self.viewport().palette()
        pal.setColor(QPalette.ColorRole.Base, QColor(0, 0, 0, 0))
        pal.setColor(QPalette.ColorRole.Window, QColor(0, 0, 0, 0))
        self.viewport().setPalette(pal)

    def set_tag_counts(self, counts):
        self._tag_counts = counts or {}
        self.viewport().update()



# 树节点数据：QTreeWidgetItem 的 UserRole 存 ("cat", id) / ("tag", id) / ("uncat", None)
# 图标与徽标在 _TagTreeDelegate 里画（分类文件夹图标 / 标签 label 图标）


class _TagTreeDelegate(QStyledItemDelegate):
    def __init__(self, tree):
        super().__init__(tree)
        self.tree = tree

    def paint(self, painter, option, index):
        it = self.tree.itemFromIndex(index)
        if it is None:
            super().paint(painter, option, index)
            return
        node = it.data(0, Qt.ItemDataRole.UserRole)
        kind = node[0] if node else None
        t = theme.current()
        r = QRect(option.rect)
        r.setHeight(30)

        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        # 整行铺成面板底色（不能用透明清屏，QPainter 合成不到 parent 的绘制），否则会露白
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(t["input_bg"]))
        painter.drawRect(QRect(0, r.top(), self.tree.viewport().width(), r.height()))
        body = QRect(r.left() + 3, r.top() + 1, r.width() - 6, r.height() - 2)
        if selected:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(t["accent_soft"]))
            painter.drawRoundedRect(QRectF(body), 7, 7)
        elif hovered:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(t["row_hover"]))
            painter.drawRoundedRect(QRectF(body), 7, 7)

        # 图标 + 文字
        is_tag = kind == "tag"
        # 箭头：只有分类 / 未分类节点有子项
        x = r.left() + (8 if kind in ("cat", "uncat") else 2)
        if (kind in ("cat", "uncat")) and it.childCount() > 0:
            expanded = it.isExpanded()
            cx = r.left() + 11
            cy = r.top() + r.height() / 2.0
            if expanded:
                pts = [QPointF(cx - 3.5, cy - 1.5), QPointF(cx + 3.5, cy - 1.5), QPointF(cx, cy + 2.5)]
            else:
                pts = [QPointF(cx - 1.5, cy - 3.5), QPointF(cx + 2.5, cy), QPointF(cx - 1.5, cy + 3.5)]
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(t["text_dim"]))
            painter.drawPolygon(QPolygonF(pts))
            x += 12
        icon_name = "folder" if kind == "cat" else ("folder_open" if kind == "uncat" else "label")
        icon_color = t["accent"] if kind == "cat" else t["text_muted"]
        if is_tag and selected:
            icon_color = t["accent_text"]
        icon_px = _icon_pix(icon_name, icon_color, 14 if is_tag else 15)
        iy = r.top() + (r.height() - icon_px.height()) // 2
        painter.drawPixmap(x, iy, icon_px)

        tx = x + icon_px.width() + 5
        # 右侧徽标占位：N 条
        right_reserve = 0
        if is_tag and self.tree._tag_counts.get(node[1], 0):
            right_reserve += 44

        text_w = max(20, r.right() - right_reserve - tx - 4)
        name = it.text(0)
        f = QFont(option.font)
        f.setPixelSize(13)
        if selected:
            f.setWeight(QFont.Weight.DemiBold)
        painter.setFont(f)
        fm = painter.fontMetrics()
        painter.setPen(QColor(t["accent_text"] if selected else (t["text_muted"] if kind == "uncat" else t["text"])))
        painter.drawText(QRect(tx, r.top(), text_w, r.height()),
                         int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft),
                         fm.elidedText(name, Qt.TextElideMode.ElideRight, text_w))

        # 尾部徽标：N 条
        bx = r.right() - 6
        if is_tag and self.tree._tag_counts.get(node[1], 0):
            txt = "%d 条" % self.tree._tag_counts[node[1]]
            f2 = QFont(option.font); f2.setPixelSize(11)
            painter.setFont(f2)
            fw = painter.fontMetrics().horizontalAdvance(txt) + 12
            br = QRect(bx - fw, r.top() + 6, fw, 18)
            painter.setPen(QPen(QColor(t["card_border"]), 1))
            painter.setBrush(QColor(t["panel"]))
            painter.drawRoundedRect(QRectF(br), 5, 5)
            painter.setPen(QColor(t["text_muted"]))
            painter.drawText(br, int(Qt.AlignmentFlag.AlignCenter), txt)
            painter.setFont(f)
            bx -= fw + 4
        painter.restore()

    def sizeHint(self, option, index):
        s = super().sizeHint(option, index)
        s.setHeight(30)
        return s


# ------------------------------------------------------------
# 主窗口
# ------------------------------------------------------------
class _NavButton(QPushButton):
    """左侧导航按钮：选中 / 悬停由 paintEvent 自己画，不依赖 QSS 伪状态（避免切页后残留多个高亮）"""

    def __init__(self, text, icon_name="label"):
        super().__init__(text)
        self._icon_name = icon_name
        self._hover = False
        self._active = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(32)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet("background: transparent; border: none;")

    def set_active(self, on):
        on = bool(on)
        if on != self._active:
            self._active = on
            self.update()

    def is_active(self):
        return self._active

    def enterEvent(self, e):
        self._hover = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self.update()
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        self.update()
        super().mousePressEvent(e)

    def paintEvent(self, _e):
        t = theme.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.rect()
        if self._active:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(t["accent_soft"]))
            p.drawRoundedRect(r.adjusted(0, 0, -1, -1), 8, 8)
        elif self._hover and self.isEnabled():
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(t["row_hover"]))
            p.drawRoundedRect(r.adjusted(0, 0, -1, -1), 8, 8)
        color = QColor(t["accent_text"] if self._active else t["text_muted"])
        icon = _icon_pix(self._icon_name, color.name(), 16)
        p.drawPixmap(10, (r.height() - 16) // 2, icon)
        f = QFont(self.font())
        f.setPixelSize(13)
        f.setBold(self._active)
        p.setFont(f)
        p.setPen(color)
        p.drawText(QRect(32, 0, max(0, r.width() - 38), r.height()),
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self.text())
        p.end()


class FunctionWindow(QFrame):
    """工作台外壳：44px 标题栏 + 两级左菜单 + 右侧页面栈"""

    NAV = [
        ("prompt", "提示词", [
            ("tags", "标签管理", "label"),
            ("tagprompt", "提示词管理", "description"),
            ("extract", "提取文本", "search"),
            ("assemble", "组装角色", "folder"),
            ("roles", "角色管理", "description"),
            ("optimize", "提示词优化", "auto_awesome"),
        ]),
        ("create", "创作", [
            ("ideas", "创意管理", "edit"),
            ("outlines", "大纲管理", "description"),
        ]),
    ]

    def __init__(self, pet):
        # 普通顶层窗口（不是 Qt.Tool）：会用 WS_EX_APPWINDOW 出现在 Windows 任务栏，关掉后能从任务栏 / 托盘重新点开
        super().__init__(None, Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.pet = pet
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("工作台")
        self._drag = None
        self._cur = None
        self._cur_tag = None
        # 默认模型下没有标签时（比如只导入了 krea2），自动切到第一个有标签的模型，避免打开就是空页
        self._model = ps.DEFAULT_AI_MODEL
        try:
            if not ps.list_tags(ai_model=self._model):
                for _mid, _lbl in ps.models_available():
                    if ps.list_tags(ai_model=_mid):
                        self._model = _mid
                        break
        except Exception:
            pass
        self._theme_btns = []
        # 默认给大点：1080 宽时组装角色/角色详情等两栏页面会被挤得裁字；按屏幕大小取默认宽高，并限制最小尺寸
        scr = QApplication.primaryScreen()
        avail = scr.availableGeometry() if scr is not None else None
        if avail is not None:
            w0 = min(1400, max(1100, int(avail.width() * 0.72)))
            h0 = min(880, max(700, int(avail.height() * 0.80)))
            self.setMinimumSize(min(1080, avail.width() - 40), min(640, avail.height() - 40))
        else:
            w0, h0 = 1280, 820
            self.setMinimumSize(1080, 640)
        self.resize(w0, h0)
        self._size0 = (w0, h0)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 14, 14, 14)
        outer.setSpacing(0)

        self.panel = QFrame()
        self.panel.setObjectName("wbPanel")
        lay = QVBoxLayout(self.panel)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        outer.addWidget(self.panel)

        # 标题栏 44px
        head = QFrame()
        head.setObjectName("wbHead")
        head.setFixedHeight(44)
        hl = QHBoxLayout(head)
        hl.setContentsMargins(16, 0, 12, 0)
        hl.setSpacing(8)
        self.lb_icon = QLabel()
        self.lb_icon.setFixedSize(18, 18)
        self.lb_icon.setScaledContents(True)
        hl.addWidget(self.lb_icon)
        self.lb_title = QLabel("工作台")
        self.lb_title.setObjectName("wbTitle")
        self.lb_title.setFixedHeight(22)
        hl.addWidget(self.lb_title, 0, Qt.AlignmentFlag.AlignVCenter)
        hl.addStretch(1)
        self.btn_theme = QPushButton("黑色亚克力")
        self.btn_theme.setObjectName("wbTheme")
        self.btn_theme.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_theme.setFixedHeight(26)
        self.btn_theme.clicked.connect(self._toggle_theme)
        hl.addWidget(self.btn_theme)
        self.btn_close = QPushButton()
        self.btn_close.setObjectName("wbClose")
        self.btn_close.setFixedSize(28, 28)
        self.btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_close.clicked.connect(self.hide)
        hl.addWidget(self.btn_close)
        lay.addWidget(head)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addWidget(self._build_nav())

        vline = QFrame()
        vline.setFixedWidth(1)
        vline.setObjectName("wbLine")
        body.addWidget(vline)

        self.stack = QStackedWidget()
        body.addWidget(self.stack, 1)
        lay.addLayout(body, 1)

        self._pages = {}
        for _key, _title, children in self.NAV:
            for ckey, ctitle, _icon in children:
                page = self._make_page(ckey)
                self._pages[ckey] = page
                self.stack.addWidget(page)

        self.show_page("tags")
        self.apply_theme()

    # ---------- 左侧两级菜单 ----------
    def _build_nav(self):
        box = QWidget()
        box.setObjectName("wbNavBox")
        box.setFixedWidth(190)
        lay = QVBoxLayout(box)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(2)
        self._nav_btns = {}
        self._groups = {}
        for gkey, gtitle, children in self.NAV:
            g = QWidget()
            gl = QVBoxLayout(g)
            gl.setContentsMargins(0, 0, 0, 0)
            gl.setSpacing(2)
            gh = QPushButton(gtitle)
            gh.setObjectName("wbGroup")
            gh.setCursor(Qt.CursorShape.PointingHandCursor)
            gh.setFixedHeight(28)
            gh.clicked.connect(lambda _c=False, k=gkey: self._toggle_group(k))
            gl.addWidget(gh)
            kids = QWidget()
            kl = QVBoxLayout(kids)
            kl.setContentsMargins(4, 0, 0, 0)
            kl.setSpacing(2)
            for ckey, ctitle, cicon in children:
                b = _NavButton(ctitle, cicon)
                b.clicked.connect(lambda _c=False, k=ckey: self.show_page(k))
                kl.addWidget(b)
                self._nav_btns[ckey] = b
            gl.addWidget(kids)
            self._groups[gkey] = (gh, kids)
            lay.addWidget(g)
        lay.addStretch(1)
        return box

    def _toggle_group(self, gkey):
        gh, kids = self._groups[gkey]
        open_ = not kids.isVisible()
        kids.setVisible(open_)
        t = theme.current()
        gh.setIcon(_svg_icon("expand_more", t["text_muted"], 16))
        gh.setIconSize(QSize(16, 16))
        gh.setProperty("collapsed", not open_)
        self._refresh_nav_icons()

    def _refresh_nav_icons(self):
        t = theme.current()
        for gkey, (gh, kids) in self._groups.items():
            if kids.isVisible():
                gh.setIcon(_svg_icon("expand_more", t["text_muted"], 16))
            else:
                # 折叠时用 chevron_right 代替向下的箭头
                gh.setIcon(_svg_icon("chevron_right", t["text_muted"], 16))
            gh.setIconSize(QSize(16, 16))
        for key, b in self._nav_btns.items():
            b.set_active(key == self._cur)

    def show_page(self, key):
        page = self._pages.get(key)
        if page is None:
            return
        self._cur = key
        self.stack.setCurrentWidget(page)
        if hasattr(page, "reload"):
            page.reload()
        # 导航严格单选：只有当前页对应的按钮高亮（自绘，不受 hover/focus 伪状态残留影响）
        for k, b in self._nav_btns.items():
            b.set_active(k == key)
            b.update()
        self._refresh_nav_icons()

    def _make_page(self, key):
        if key == "tags":
            return TagsPage(self)
        if key == "assemble":
            return AssemblePage(self)
        if key == "roles":
            return RolesPage(self)
        if key == "optimize":
            return OptimizePage(self)
        if key == "ideas":
            return IdeaPage(self)
        if key == "outlines":
            return OutlinePage(self)
        if key == "extract":
            return ExtractPage(self)
        return TagPromptPage(self)

    # ---------- 主题 ----------
    def _toggle_theme(self):
        """标题栏的白色 / 黑色亚克力切换按钮：走桌宠统一的 set_theme，立即并记住"""
        cur = theme.current()
        nxt = "black_acrylic" if cur["id"] == "white_acrylic" else "white_acrylic"
        pet = self.pet
        if pet is not None and hasattr(pet, "set_theme"):
            try:
                pet.set_theme(nxt)
                return
            except Exception:
                pass
        theme.set_current_theme(nxt)
        self.apply_theme()

    def apply_theme(self):
        t = theme.current()
        dark = bool(t.get("dark"))
        qss = theme.settings_qss(t["id"]) + _wb_qss(t)
        self.setStyleSheet(qss)
        for w in [self.panel, self.panel] + self.findChildren(QWidget):
            _repolish(w)
        self._refresh_icons()
        for page in self._pages.values():
            if hasattr(page, "on_theme"):
                page.on_theme()
        self.update()

    def _refresh_icons(self):
        t = theme.current()
        dark = bool(t.get("dark"))
        self.lb_icon.setStyleSheet("background: transparent;")
        self._set_app_icon()
        _icon_btn_set_style(self.btn_theme, "light_mode" if dark else "dark_mode", t["text"], 14)
        self.btn_theme.setText("白色亚克力" if dark else "黑色亚克力")
        _icon_btn_set_style(self.btn_close, "close", t["text"], 16)
        self._refresh_nav_icons()

    def _set_app_icon(self):
        """工作台窗口图标和标题栏 Logo 统一用应用图标（icon-app.png，找不到退回矢量标）"""
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon-app.png")
        if os.path.isfile(path):
            pm = QPixmap(path)
            if not pm.isNull():
                self.setWindowIcon(QIcon(pm))
                self.lb_icon.setPixmap(pm.scaled(18, 18, Qt.AspectRatioMode.KeepAspectRatio,
                                                 Qt.TransformationMode.SmoothTransformation))
                return
        t = theme.current()
        self.lb_icon.setPixmap(_icon_pix("sell", t["accent"], 16))
        self.setWindowIcon(QIcon(self.lb_icon.pixmap(64, 64)))

    # 拖动：只在标题栏区域
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and e.position().y() <= 58:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._drag is not None and e.buttons() & Qt.MouseButton.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag)
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        self._drag = None
        super().mouseReleaseEvent(e)

    def _mark_taskbar_window(self):
        """确保工作台出现在 Windows 任务栏：去掉 TOOLWINDOW、补 APPWINDOW（隐形/置顶窗口的兜底）"""
        if sys.platform != "win32":
            return
        try:
            import ctypes
            hwnd = int(self.winId())
            GWL_EXSTYLE, WS_EX_APPWINDOW, WS_EX_TOOLWINDOW = -20, 0x40000, 0x80
            u = ctypes.windll.user32
            ex = u.GetWindowLongW(hwnd, GWL_EXSTYLE) & 0xFFFFFFFF
            ex = (ex | WS_EX_APPWINDOW) & ~WS_EX_TOOLWINDOW
            u.SetWindowLongW(hwnd, GWL_EXSTYLE, ex)
        except Exception:
            pass

    def popup(self):
        # 工作台不需要置顶（也不提供置顶开关）；每次打开都确保不在置顶层
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, False)
        self.apply_theme()
        self.refresh()
        w0, h0 = getattr(self, "_size0", (1280, 820))
        if self.width() < w0 or self.height() < h0:
            self.resize(max(self.width(), w0), max(self.height(), h0))
        self.show()
        self._mark_taskbar_window()
        self.raise_()
        self.activateWindow()

    def show_image_preview(self, path, title=""):
        """点击参考图后的放大预览（只有一个实例，重复点会复用）"""
        dlg = getattr(self, "_preview_dlg", None)
        if dlg is not None:
            try:
                dlg.close()
            except Exception:
                pass
        dlg = _ImagePreview(self, path, title)
        self._preview_dlg = dlg
        dlg.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, False)
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def refresh(self):
        cur = self.stack.currentWidget()
        if cur is not None and hasattr(cur, "reload"):
            cur.reload()

    # 当前 tab（模型）在两个页面之间共享
    def current_model(self):
        return self._model

    def set_model(self, mid):
        if not mid or mid == self._model:
            return
        self._model = mid
        for key, page in self._pages.items():
            tb = getattr(page, "_tab_btns", None)
            if tb:
                for m, b in tb.items():
                    b.blockSignals(True)
                    b.setChecked(m == mid)
                    b.blockSignals(False)
            if hasattr(page, "on_model_changed"):
                page.on_model_changed(mid)

    def open_role_form(self, rid=None):
        """从角色管理跳去组装页：rid=None 新建角色（清空草稿），否则载入该角色编辑"""
        self.show_page("assemble")
        page = self._pages.get("assemble")
        if page is None:
            return
        if rid is None:
            page._start_new()
        else:
            page._load_role(rid)
            # 编辑已有角色时不该停留在上一个详情页
            if getattr(page, "_detail_id", None) is not None:
                page._close_detail()
        page.wb.raise_()
        page.wb.activateWindow()

    def set_current_tag(self, tag_id):
        self._cur_tag = tag_id
        other = self._pages.get("tagprompt")
        if other is not None and self._cur != "tagprompt":
            other.load_tag(tag_id)

    def current_tag(self):
        return self._cur_tag

    def refresh_other(self, src, tag_id):
        for key, page in self._pages.items():
            if page is src:
                continue
            if key == "tags":
                page._reload_tree(keep_tag=tag_id)
            elif key == "tagprompt":
                page.load_tag(tag_id)


# ------------------------------------------------------------
# QSS：按设计稿 token 重写（外层仍用 settings_qss 打底，这里覆盖工作台自己的）
# ------------------------------------------------------------
def _wb_qss(t):
    return f"""
QFrame#wbPanel {{
    background: {t["panel"]}; border: 1px solid {t["panel_border"]}; border-radius: 14px;
}}
QFrame#wbHead {{ background: transparent; border: none; border-bottom: 1px solid {t["divider"]}; }}
QLabel#wbTitle {{ color: {t["text_strong"]}; font-size: 15px; font-weight: 600; }}
QPushButton#wbTheme {{
    background: {t["seg_bg"]}; border: 1px solid {t["panel_border"]}; color: {t["text"]};
    font-size: 11px; border-radius: 7px; padding: 2px 9px;
}}
QPushButton#wbTheme:hover {{ background: {t["row_hover"]}; }}
QPushButton#wbClose {{
    border: none; background: transparent; border-radius: 7px; padding: 0;
}}
QPushButton#wbClose:hover {{ background: {t["row_hover"]}; }}
QWidget#wbNavBox {{ background: transparent; }}
QPushButton#wbGroup {{
    border: none; background: transparent; color: {t["text_muted"]};
    font-size: 12px; font-weight: 600; text-align: left; padding: 0 6px; border-radius: 7px;
}}
QPushButton#wbGroup:hover {{ background: {t["row_hover"]}; color: {t["text"]}; }}
QPushButton#wbNav {{
    border: none; background: transparent; color: {t["text"]};
    font-size: 13px; text-align: left; padding: 0 10px; border-radius: 8px;
}}
QPushButton#wbNav:hover {{ background: {t["row_hover"]}; }}
QPushButton#wbNav:checked {{ background: {t["accent_soft"]}; color: {t["accent_text"]}; font-weight: 600; }}
QPushButton#wbNav:focus {{ outline: none; }}
QPushButton#wbNav:down {{ background: {t["row_hover"]}; }}
QFrame#wbLine {{ background: {t["divider"]}; border: none; }}
QPushButton#wbTab {{
    border: none; background: transparent; color: {t["seg_text"]};
    font-size: 12px; padding: 4px 12px; border-radius: 7px; font-weight: 500;
}}
QPushButton#wbTab:hover {{ color: {t["text_strong"]}; }}
QPushButton#wbTab:checked {{ background: {t["seg_active"]}; color: {t["accent_text"]}; font-weight: 600; }}
QFrame#wbTabBar {{
    background: {t["seg_bg"]}; border: 1px solid {t["panel_border"]}; border-radius: 9px;
}}
QFrame#wbToolbar {{ background: transparent; border: none; border-bottom: 1px solid {t["divider"]}; }}
QPushButton#wbPrimary {{
    background: {t["accent"]}; color: {t["on_accent"]}; border: none;
    border-radius: 9px; font-size: 12px; font-weight: 600; padding: 0 14px;
}}
QPushButton#wbPrimary:hover {{ background: {t["accent_hover"]}; }}
QPushButton#wbPrimary:pressed {{ background: {t["accent_pressed"]}; }}
QPushButton#wbGhost {{
    background: transparent; color: {t["accent_text"]}; border: none;
    border-radius: 7px; font-size: 12px; padding: 0 10px;
}}
QPushButton#wbGhost:hover {{ background: {t["accent_soft"]}; }}
QPushButton#wbInline {{
    background: transparent; border: 1px solid {t["card_border"]}; color: {t["text"]};
    border-radius: 7px; font-size: 12px; padding: 2px 8px;
}}
QPushButton#wbInline:hover {{ background: {t["row_hover"]}; }}
QPushButton#wbInlineLink {{
    background: transparent; border: none; color: {t["accent_text"]}; font-size: 12px; padding: 2px 6px;
}}
QPushButton#wbInlineLink:hover {{ background: {t["accent_soft"]}; border-radius: 6px; }}
QPushButton#wbCopy {{
    background: transparent; border: none; color: {t["accent_text"]}; font-size: 11px; padding: 2px 7px;
    border-radius: 6px;
}}
QPushButton#wbCopy:hover {{ background: {t["accent_soft"]}; }}
QPushButton#wbMini {{
    background: transparent; border: none; color: {t["text"]}; font-size: 11px; padding: 2px 7px;
    border-radius: 6px;
}}
QPushButton#wbMini:hover {{ background: {t["row_hover"]}; }}
QPushButton#wbDanger {{
    background: transparent; border: none; color: {t["danger"]}; font-size: 11px; padding: 2px 7px;
    border-radius: 6px;
}}
QPushButton#wbDanger:hover {{ background: {t["danger_soft"]}; }}
QPushButton#wbDangerOutline {{
    background: transparent; border: 1px solid {t["card_border"]}; color: {t["danger"]};
    border-radius: 7px; font-size: 12px; padding: 4px 10px;
}}
QPushButton#wbDangerOutline:hover {{ background: {t["danger_soft"]}; border-color: {t["danger_soft"]}; }}
QPushButton#wbEditChip {{
    background: {t["accent_soft"]}; color: {t["accent_text"]}; border: none;
    border-radius: 7px; font-size: 12px; padding: 4px 10px; font-weight: 500;
}}
QPushButton#wbEditChip:hover {{ background: {t["accent_hover"]}; color: {t["on_accent"]}; }}
QPushButton#wbChipBtn {{
    background: {t["accent_soft"]}; color: {t["accent_text"]}; border: none;
    border-radius: 7px; padding: 0 14px; font-size: 12px; font-weight: 500;
}}
QPushButton#wbChipBtn:hover {{ background: {t["accent"]}; color: {t["on_accent"]}; }}
QPushButton#wbPhraseChip {{
    background: {t["input_bg"]}; color: {t["text"]}; border: 1px solid {t["input_border"]};
    border-radius: 7px; padding: 4px 10px; font-size: 12px; text-align: left;
}}
QPushButton#wbPhraseChip:hover {{ background: {t["row_hover"]}; }}
QPushButton#wbPhraseChip:checked {{
    background: {t["accent_soft"]}; color: {t["accent_text"]}; border-color: {t["accent"]};
    font-weight: 600;
}}
QWidget#wbChipWrap {{ background: transparent; }}
QPushButton#wbLinkBtn {{
    background: transparent; border: none; color: {t["text"]}; font-size: 12px; font-weight: 500;
    padding: 4px 10px; border-radius: 7px;
}}
QPushButton#wbLinkBtn:hover {{ background: {t["row_hover"]}; color: {t["text_strong"]}; }}
QFrame#wbPane {{
    background: {t["card"]}; border: 1px solid {t["card_border"]}; border-radius: 9px;
}}
QFrame#wbTreePane {{
    background: {t["input_bg"]}; border: 1px solid {t["input_border"]}; border-radius: 9px;
}}
QFrame#wbPaneHead {{ background: transparent; border: none; border-bottom: 1px solid {t["divider"]}; }}
QLabel#wbPaneTitle {{ color: {t["text_strong"]}; font-size: 12px; font-weight: 600; }}
QLabel#wbPaneSub {{ color: {t["text"]}; font-size: 11px; }}
QLabel#wbMuted {{ color: {t["text"]}; font-size: 11px; }}
QLabel#wbCaption {{ color: {t["text_muted"]}; font-size: 11px; }}
QLabel#wbSaved {{ color: {t["accent_text"]}; font-size: 11px; }}
QLabel#wbFormTitle {{ color: {t["accent_text"]}; font-size: 12px; font-weight: 600; }}
QLabel#wbFormCap {{ color: {t["text_strong"]}; font-size: 11px; font-weight: 600; }}
QLabel#wbSection {{ color: {t["text_muted"]}; font-size: 12px; font-weight: 600; }}
QLabel#wbStrong {{ color: {t["text_strong"]}; font-size: 13px; font-weight: 600; }}
QLabel#wbBadge {{
    background: {t["accent_soft"]}; color: {t["accent_text"]}; border-radius: 5px;
    padding: 2px 7px; font-size: 11px;
}}
QLabel#wbCount {{
    background: {t["panel"]}; border: 1px solid {t["card_border"]}; color: {t["text_muted"]};
    border-radius: 5px; padding: 1px 7px; font-size: 11px;
}}
QLabel#wbMeta {{
    background: {t["seg_bg"]}; border-radius: 7px; color: {t["text_muted"]};
    font-size: 11px; padding: 0 9px;
}}
QFrame#wbCard {{
    background: {t["panel"]}; border: 1px solid {t["card_border"]}; border-radius: 12px;
}}
QFrame#wbCardHead {{ background: transparent; border: none; border-bottom: 1px solid {t["divider"]}; }}
QFrame#wbField {{
    background: {t["input_bg"]}; border: 1px solid {t["input_border"]}; border-radius: 7px;
}}
QLabel#wbFieldText {{ color: {t["text_strong"]}; font-size: 13px; }}
QLabel#wbFieldTextDark {{ color: {t["text"]}; font-size: 13px; }}
QFrame#wbPromptCard {{
    background: {t["panel"]}; border: 1px solid {t["card_border"]}; border-radius: 12px;
}}
QFrame#wbPromptText {{
    background: {t["input_bg"]}; border: 1px solid {t["input_border"]}; border-radius: 7px;
}}
QLabel#wbPromptTextLabel {{ color: {t["text"]}; font-size: 13px; }}
QFrame#wbFormCard {{
    background: {t["panel"]}; border: 1px solid {t["accent"]}; border-radius: 12px;
}}
QFrame#wbEmpty {{
    background: transparent; border: 1px dashed {t["dashed"]}; border-radius: 12px;
}}
QLabel#wbEmptyTitle {{ color: {t["text_strong"]}; font-size: 13px; font-weight: 600; }}
QLabel#wbEmptySub {{ color: {t["text_muted"]}; font-size: 12px; }}
QFrame#wbListRow {{
    background: {t["input_bg"]}; border: 1px solid {t["card_border"]}; border-radius: 7px;
}}
QFrame#wbListRow:hover {{ background: {t["row_hover"]}; }}
QLabel#wbRowName {{ color: {t["text_strong"]}; font-size: 13px; font-weight: 600; }}
QLabel#wbRowSub {{ color: {t["text_muted"]}; font-size: 12px; }}
QFrame#wbSwitchBox {{
    background: {t["input_bg"]}; border: 1px solid {t["input_border"]}; border-radius: 7px;
}}
QFrame#wbChipBar {{ background: transparent; border: none; }}
QFrame#wbImgCell {{ background: {t["input_bg"]}; border: 1px solid {t["card_border"]}; border-radius: 8px; }}
QLabel#wbDetailText {{ color: {t["text"]}; font-size: 12px; background: {t["input_bg"]};
    border: 1px solid {t["input_border"]}; border-radius: 7px; padding: 6px 8px; }}
QLabel#wbThumb {{ background: transparent; }}
QScrollArea#wbPreviewScroll {{ background: transparent; border: none; }}
QScrollArea#wbScroll {{ background: transparent; border: none; }}
QScrollArea#wbScroll > QWidget > QWidget {{ background: transparent; }}
QListWidget {{
    background: {t["input_bg"]}; border: 1px solid {t["input_border"]}; border-radius: 9px;
    font-size: 12px; outline: none; color: {t["text"]};
}}
QTreeWidget#wbTree {{ background: transparent; border: none; outline: none;
    font-size: 13px; color: {t["text"]}; }}
QTreeWidget#wbTree::item {{ background: transparent; border: none; }}
QLabel#wbTreeWrap {{ background: transparent; border: none; }}
QWidget#wbScrollBox {{ background: transparent; }}
QWidget#wbPromptHead {{ background: transparent; }}
QLineEdit, QPlainTextEdit {{
    border: 1px solid {t["input_border"]}; border-radius: 7px; padding: 5px 9px;
    font-size: 13px; color: {t["text"]}; background: {t["input_bg"]};
    selection-background-color: {t["accent"]}; selection-color: {t["on_accent"]};
}}
QLineEdit:focus, QPlainTextEdit:focus {{ border-color: {t["accent"]}; background: {t["panel"]}; }}
QComboBox {{
    border: 1px solid {t["input_border"]}; border-radius: 9px; padding: 5px 9px;
    font-size: 13px; color: {t["text"]}; background: {t["input_bg"]};
}}
QComboBox:focus {{ border-color: {t["accent"]}; }}
QComboBox::drop-down {{
    border: none; width: 26px; background: transparent;
}}
QComboBox QAbstractItemView {{
    background: {t["menu_bg"]}; border: 1px solid {t["menu_border"]}; border-radius: 8px;
    padding: 4px; outline: none; color: {t["text"]};
    selection-background-color: {t["menu_selected_bg"]}; selection-color: {t["menu_selected_text"]};
}}
QLabel {{ color: {t["text"]}; background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px 0; }}
QScrollBar::handle:vertical {{ background: {t["scroll"]}; border-radius: 4px; min-height: 18px; }}
QScrollBar::handle:vertical:hover {{ background: {t["scroll_hover"]}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
"""




class _Combo(QComboBox):
    """带主题色下拉箭头的下拉框（QSS 没法画三角形）"""

    def paintEvent(self, e):
        super().paintEvent(e)
        from PySide6.QtGui import QPainter, QColor, QPen
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t = theme.current()
        p.setPen(QPen(QColor(t["text_muted"]), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        cx, cy = self.width() - 16.0, self.height() / 2.0
        p.drawLine(QPointF(cx - 4.5, cy - 2.0), QPointF(cx, cy + 2.5))
        p.drawLine(QPointF(cx, cy + 2.5), QPointF(cx + 4.5, cy - 2.0))
        p.end()

def _btn(text, slot=None, obj="wbGhost", icon_name=None, icon_color=None, icon_size=15, height=30, min_w=0):
    b = QPushButton(text)
    b.setObjectName(obj)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if icon_name:
        t = theme.current()
        b.setIcon(_svg_icon(icon_name, icon_color or t["text"], icon_size))
        b.setIconSize(QSize(icon_size, icon_size))
    if height:
        b.setFixedHeight(height)
    if min_w:
        b.setMinimumWidth(min_w)
    if slot:
        b.clicked.connect(slot)
    return b


def _sync_dialog_top(d, parent):
    """工作台及其弹窗都不置顶，统一清掉置顶位（保留函数名给各弹窗调用）"""
    d.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, False)


def _drop_shadow(widget, blur=34, dy=10, alpha=150):
    """给弹窗面板加一圈柔和投影，让它从下面的窗口上“浮”起来"""
    from PySide6.QtWidgets import QGraphicsDropShadowEffect
    eff = QGraphicsDropShadowEffect(widget)
    eff.setBlurRadius(blur)
    eff.setOffset(0, dy)
    eff.setColor(QColor(0, 0, 0, alpha))
    widget.setGraphicsEffect(eff)
    return eff


def _dlg_start_drag(dlg, e):
    if e.button() == Qt.MouseButton.LeftButton:
        dlg._dlg_drag = e.globalPosition().toPoint() - dlg.frameGeometry().topLeft()
        dlg._dlg_dragging = True


def _dlg_do_drag(dlg, e):
    # 按住左键拖动：有些场景 move 事件里 buttons() 拿不到左键标志，有按下起点就跟着走
    if getattr(dlg, "_dlg_drag", None) is not None:
        dlg.move(e.globalPosition().toPoint() - dlg._dlg_drag)


def _dlg_end_drag(dlg, e):
    dlg._dlg_drag = None


def _style_dialog(d):
    """弹窗跟随主题（工作台自己的 QSS 不会自动传给顶层 QDialog）"""
    from PySide6.QtGui import QPalette, QColor
    t = theme.current()
    pal = d.palette()
    pal.setColor(QPalette.ColorRole.Window, QColor(t["panel"]))
    pal.setColor(QPalette.ColorRole.WindowText, QColor(t["text"]))
    pal.setColor(QPalette.ColorRole.Base, QColor(t["input_bg"]))
    pal.setColor(QPalette.ColorRole.AlternateBase, QColor(t["input_bg"]))
    pal.setColor(QPalette.ColorRole.Text, QColor(t["text"]))
    pal.setColor(QPalette.ColorRole.Button, QColor(t["panel"]))
    pal.setColor(QPalette.ColorRole.ButtonText, QColor(t["text"]))
    pal.setColor(QPalette.ColorRole.PlaceholderText, QColor(t["text_dim"]))
    pal.setColor(QPalette.ColorRole.Highlight, QColor(t["accent"]))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor(t["on_accent"]))
    d.setPalette(pal)
    d.setAutoFillBackground(True)
    d.setStyleSheet("""
QDialog { background: %s; }
QLabel { color: %s; }
QLineEdit, QPlainTextEdit, QComboBox {
    background: %s; color: %s; border: 1px solid %s; border-radius: 9px; padding: 6px 10px;
    font-size: 13px;
}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus { border-color: %s; }
QComboBox::drop-down { border: none; width: 24px; background: transparent; }
QComboBox QAbstractItemView {
    background: %s; color: %s; selection-background-color: %s; selection-color: %s;
}
QPushButton {
    background: transparent; color: %s; border: none; border-radius: 7px;
    padding: 6px 14px; font-size: 12px;
}
QPushButton:hover { background: %s; }
QPushButton:default {
    background: %s; color: %s; border: none; font-weight: 600; border-radius: 9px; padding: 7px 22px;
}
QPushButton:default:hover { background: %s; }
QPushButton#dlgDanger {
    background: %s; color: %s; border: none; font-weight: 600; border-radius: 9px; padding: 7px 18px;
}
QPushButton#dlgDanger:hover { background: %s; }
QFrame#wbDlgPanel { background: %s; border: 1px solid %s; border-radius: 12px; }
""" % (t["panel"], t["text"], t["input_bg"], t["text"], t["input_border"], t["accent"],
       t["menu_bg"], t["text"], t["menu_selected_bg"], t["menu_selected_text"],
       t["text"], t["row_hover"], t["accent"], t["on_accent"], t["accent_hover"],
       t["danger"], t["panel"], t["danger"], t["panel"], t["card_border"]))


def center_dialog(d, ref=None):
    """把弹窗摆到参照窗口（默认 d 的父窗口，没有就屏幕）正中间"""
    w = ref if ref is not None else (d.parentWidget().window() if d.parentWidget() is not None else None)
    if w is None and d.parentWidget() is not None:
        w = d.parentWidget()
    if w is not None and w.isVisible():
        geo = w.frameGeometry()
    else:
        scr = QApplication.primaryScreen()
        geo = scr.availableGeometry() if scr is not None else QRect(0, 0, 1280, 800)
        w = None
    d._center_ref = w
    d._manual_pos_on_show = False
    if not getattr(d, "_fixed_size", False):
        # 带系统标题栏的弹窗在 show 之前拿不到外框尺寸（标题栏高度要等窗口创建后才算进来），
        # 所以这里只按 sizeHint 设大小并居中一次，showEvent 里再用真实外框校正
        hint = d.sizeHint() if d.sizeHint().isValid() else d.size()
        dw = max(d.minimumWidth(), min(hint.width(), geo.width() - 20))
        dh = max(d.minimumHeight(), min(hint.height(), geo.height() - 20))
        d.resize(dw, dh)
    fw = d.frameGeometry()
    x = geo.x() + (geo.width() - fw.width()) // 2
    y = geo.y() + (geo.height() - fw.height()) // 2
    d.move(max(geo.left(), min(x, geo.right() - fw.width() + 1)),
           max(geo.top(), min(y, geo.bottom() - fw.height() + 1)))


class _CenteredDialog(QDialog):
    """弹窗基类：exec 前先按 sizeHint 居中，show 出来（标题栏尺寸已确定）后再按真实外框校正一次"""

    def showEvent(self, e):
        super().showEvent(e)
        if getattr(self, "_manual_pos_on_show", False):
            return
        self._center_now()
        # 布局/标题栏尺寸有时在 show 之后才定下来（exec 模态循环里），隔几拍再校一次，保证最终居中
        for ms in (20, 80, 160):
            QTimer.singleShot(ms, self._center_now)

    def _center_now(self):
        if not self.isVisible() or getattr(self, "_dlg_dragging", False):
            return
        rect = self.frameGeometry()
        w = getattr(self, "_center_ref", None)
        if w is None:
            w = self.parentWidget().window() if self.parentWidget() is not None else None
        if w is not None and w.isVisible():
            geo = w.frameGeometry()
        else:
            scr = QApplication.primaryScreen()
            geo = scr.availableGeometry() if scr is not None else QRect(0, 0, 1280, 800)
        x = geo.x() + (geo.width() - rect.width()) // 2
        y = geo.y() + (geo.height() - rect.height()) // 2
        nx = max(geo.left(), min(x, geo.right() - rect.width() + 1))
        ny = max(geo.top(), min(y, geo.bottom() - rect.height() + 1))
        if (nx, ny) != (rect.x(), rect.y()):
            self.move(nx, ny)


def run_dialog(d, ref=None):
    """居中后 exec（模态弹窗统一入口）"""
    center_dialog(d, ref)
    return d.exec()


def _form_dlg(parent, title, fields, values=None, ok_text="确定", danger=False):
    """fields: [(key, label, placeholder[, multiline])]；返回 (dialog, {key: editor})"""
    d = _CenteredDialog(parent)
    d.setWindowTitle(title)
    d.setModal(True)
    _sync_dialog_top(d, parent)
    lay = QVBoxLayout(d)
    lay.setContentsMargins(20, 18, 20, 16)
    lay.setSpacing(10)
    lb = QLabel(title)
    lb.setObjectName("section")
    lb.setStyleSheet("color: %s; font-size: 14px; font-weight: 600;" % theme.current()["text_strong"])
    lay.addWidget(lb)
    eds = {}
    vals = values or {}
    for f in fields:
        k, label, ph = f[0], f[1], f[2]
        multi = len(f) > 3 and f[3]
        cap = QLabel(label)
        cap.setStyleSheet("color: %s; font-size: 12px; font-weight: 600;" % theme.current()["text"])
        lay.addWidget(cap)
        if multi:
            ed = QPlainTextEdit(vals.get(k, ""))
            ed.setPlaceholderText(ph)
            ed.setFixedHeight(84)
        else:
            ed = QLineEdit(vals.get(k, ""))
            ed.setPlaceholderText(ph)
        lay.addWidget(ed)
        eds[k] = ed
    lay.addSpacing(4)
    row = QHBoxLayout()
    row.addStretch(1)
    cancel = QPushButton("取消")
    cancel.clicked.connect(d.reject)
    ok = QPushButton(ok_text)
    ok.setDefault(True)
    ok.clicked.connect(d.accept)
    if danger:
        ok.setObjectName("dlgDanger")
    row.addWidget(cancel)
    row.addWidget(ok)
    lay.addLayout(row)
    _style_dialog(d)
    d.resize(420, d.sizeHint().height())
    return d, eds


def _val(ed):
    return ed.toPlainText().strip() if isinstance(ed, QPlainTextEdit) else ed.text().strip()


def _model_tabs(parent, on_pick, current):
    """顶部模型分段 tab：Anima / Krea2 / MiniMax H3"""
    bar = QFrame()
    bar.setObjectName("wbTabBar")
    lay = QHBoxLayout(bar)
    lay.setContentsMargins(4, 4, 4, 4)
    lay.setSpacing(4)
    group = QButtonGroup(bar)
    group.setExclusive(True)
    btns = {}
    for mid, label in ps.models_available():
        b = QPushButton(label)
        b.setObjectName("wbTab")
        b.setCheckable(True)
        b.setFixedHeight(28)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setProperty("value", mid)
        b.setChecked(mid == current)
        b.clicked.connect(lambda _c=False, m=mid: on_pick(m))
        group.addButton(b)
        lay.addWidget(b)
        btns[mid] = b
    return bar, btns


def _pane(parent=None, obj="wbPane"):
    f = QFrame(parent)
    f.setObjectName(obj)
    return f


def _pane_head(title, sub="", badge=""):
    """面板头部：左标题 + 右副标题 / 徽标"""
    h = QFrame()
    h.setObjectName("wbPaneHead")
    h.setFixedHeight(40)
    lay = QHBoxLayout(h)
    lay.setContentsMargins(14, 0, 14, 0)
    lay.setSpacing(8)
    tl = QLabel(title)
    tl.setObjectName("wbPaneTitle")
    lay.addWidget(tl)
    lay.addStretch(1)
    sl = QLabel(sub)
    sl.setObjectName("wbPaneSub")
    lay.addWidget(sl)
    if badge:
        bl = QLabel(badge)
        bl.setObjectName("wbCount")
        lay.addWidget(bl)
        return h, tl, sl, bl
    return h, tl, sl, None


class _HLine(QWidget):
    """1px 分隔线：paintEvent 取当前主题色，不依赖局部 QSS"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(1)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(theme.current()["divider"]))
        p.end()


def _hline(obj="wbLine"):
    return _HLine()


class _WrapLabel(QLabel):
    """自动换行的说明文字：按当前宽度算需要的高度并顶成最小高度，防止布局压扁成一行截断"""

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.setWordWrap(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        self.setMinimumHeight(18)

    def _fit(self):
        w = self.width()
        if w <= 20:
            return
        fm = self.fontMetrics()
        need = fm.boundingRect(QRect(0, 0, w, 10000), int(Qt.TextFlag.TextWordWrap),
                               self.text() or "").height()
        h = max(18, need + 4)
        cur = self.heightForWidth(w)
        if cur > h:
            h = cur
        if h != self.minimumHeight():
            self.setMinimumHeight(h)
        par = self.parentWidget()
        if par is not None and par.layout() is not None:
            par.layout().activate()
            par.updateGeometry()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit()

    def showEvent(self, e):
        super().showEvent(e)
        for ms in (0, 60, 150):
            QTimer.singleShot(ms, self._fit)


class _FlowScroll(QScrollArea):
    """右侧滚动内容容器：垂直滚动、无横向、背景透明"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setObjectName("wbScroll")
        self._box = QWidget()
        self._box.setObjectName("wbScrollBox")
        self._lay = QVBoxLayout(self._box)
        self._lay.setContentsMargins(16, 14, 16, 16)
        self._lay.setSpacing(10)
        self._lay.addStretch(1)
        self.setWidget(self._box)

    def clear(self):
        # 只清掉临时内容；外部持有引用的持久控件（_wb_keep，如保存表单 _form_card）只隐藏不摘父不删，
        # 否则 PySide6 会连带析构 C++ 对象，再访问它的子控件就报 already deleted
        lay = self._lay
        while lay.count():
            it = lay.takeAt(0)
            w = it.widget()
            if w is not None:
                w.hide()
                if getattr(w, "_wb_keep", False):
                    continue
                w.setParent(None)
                w.deleteLater()
        lay.addStretch(1)

    def add(self, w, stretch=0):
        # 无父控件的 QFrame/QWidget 会被 Qt 当成独立顶层窗口（切页时冒出一个空白弹窗、占任务栏）
        # PySide6 里 setParent 要显式带对象，不然被当成无参重载直接清父对象
        if w.parentWidget() is None:
            w.setParent(self._box)
            if w.parentWidget() is None:
                self._box.layout().addWidget(w)
            # 之前无意显示过（已变成顶层窗口）的控件重新挂父后要再藏一下，否则切页时会弹出来
            if w.isVisible() and not self.isVisible():
                w.hide()
        # 插到末尾 stretch 之前（不能 takeAt+addItem，spacer 重新加回会丢失 stretch 位置导致全部被压成 0 高）
        lay = self._lay
        n = lay.count()
        if n and lay.itemAt(n - 1).spacerItem() is not None:
            lay.insertWidget(n - 1, w, stretch)
        else:
            lay.addWidget(w, stretch)
        lay.activate()
        self._box.updateGeometry()

    def finish(self):
        # 末尾 stretch 已由 clear() 保证存在；activate 后下一拍发一次 LayoutRequest 让 QScrollArea 按内容重算高度
        # （同步发无效——布局此时还没算完；不补发的话事件循环下一轮会把卡片压成 0 高）
        self._lay.activate()
        self._box.updateGeometry()
        QTimer.singleShot(0, self._kick_height)

    def _kick_height(self):
        try:
            self._box.updateGeometry()
            QApplication.sendEvent(self._box, QEvent(QEvent.Type.LayoutRequest))
        except Exception:
            pass


def _keep_scroll(flow, fn):
    """执行 fn() 重绘滚动内容后，把竖直滚动条恢复到原来的位置（点胶囊/勾选不应把左侧滚回顶部）"""
    sb = flow.verticalScrollBar()
    pos = sb.value()
    fn()
    QTimer.singleShot(0, lambda: sb.setValue(min(pos, sb.maximum())))
    sb.setValue(min(pos, sb.maximum()))


# ------------------------------------------------------------
# 两页共用的标签树
# ------------------------------------------------------------
class TagTreeMixin:
    """两页共用的分类标签树：分类为父节点、标签为子节点，右键菜单增删改"""

    def _build_tree(self, width=250):
        self._cat_items = {}
        self._tag_items = {}
        self._uncat = None
        self.tree = _TagTree()
        self.tree.setMinimumWidth(width)
        self.tree.setItemDelegate(_TagTreeDelegate(self.tree))
        self.tree.currentItemChanged.connect(self._on_tree_pick)
        self.tree.customContextMenuRequested.connect(self._tree_menu)
        return self.tree

    def _reload_tree(self, keep_tag=None):
        cats = ps.list_categories()
        model = self.wb.current_model()
        tags = ps.list_all_tags(ai_model=model)
        self.tree.set_tag_counts({t["id"]: ps.count_prompts(t["id"]) for t in tags})
        by_parent = {}
        for c in cats:
            by_parent.setdefault(c["parent_id"], []).append(c)
        by_cat = {}
        for t in tags:
            by_cat.setdefault(t["category_id"], []).append(t)
        self.tree.blockSignals(True)
        self.tree.clear()
        self._cat_items = {}
        self._tag_items = {}
        self._uncat = None

        def add_cat(parent, pid):
            for c in by_parent.get(pid, []):
                it = QTreeWidgetItem([c["name"]])
                it.setData(0, Qt.ItemDataRole.UserRole, ("cat", c["id"]))
                flags = it.flags() | Qt.ItemFlag.ItemIsSelectable
                it.setFlags(flags)
                if parent is None:
                    self.tree.addTopLevelItem(it)
                else:
                    parent.addChild(it)
                self._cat_items[c["id"]] = it
                add_cat(it, c["id"])

        add_cat(None, None)
        for cat_id, items in by_cat.items():
            parent = self._cat_items.get(cat_id)
            for t in items:
                it = QTreeWidgetItem([t["name"]])
                it.setData(0, Qt.ItemDataRole.UserRole, ("tag", t["id"]))
                if parent is not None:
                    parent.addChild(it)
                else:
                    if self._uncat is None:
                        unc = QTreeWidgetItem(["未分类"])
                        unc.setData(0, Qt.ItemDataRole.UserRole, ("uncat", None))
                        unc.setFlags(unc.flags() & ~Qt.ItemFlag.ItemIsSelectable)
                        self.tree.addTopLevelItem(unc)
                        self._uncat = unc
                    self._uncat.addChild(it)
                self._tag_items[t["id"]] = it
        self.tree.expandAll()
        target = keep_tag if keep_tag is not None else self.wb.current_tag()
        it = self._tag_items.get(target) if target is not None else None
        if it is None and self.tree.topLevelItemCount():
            it = self.tree.topLevelItem(0)
        if it is not None:
            self.tree.setCurrentItem(it)
        self.tree.blockSignals(False)
        if it is not None:
            node = it.data(0, Qt.ItemDataRole.UserRole)
            if node:
                if node[0] == "tag":
                    self.wb._cur_tag = node[1]
                self._on_tag(node[1] if node[0] == "tag" else None)

    def _tag_label(self, t):
        return t["name"]

    def _node(self):
        it = self.tree.currentItem()
        return it.data(0, Qt.ItemDataRole.UserRole) if it is not None else None

    def _on_tree_pick(self, cur, _prev):
        if cur is None:
            return
        node = cur.data(0, Qt.ItemDataRole.UserRole)
        if not node:
            return
        kind, ident = node
        if kind == "tag":
            self.wb.set_current_tag(ident)
            self._on_tag(ident)
        elif kind == "cat":
            self._on_cat(ident)
        elif kind == "uncat":
            self._on_cat(None)

    def _on_tag(self, tag_id):
        pass

    def _on_cat(self, cat_id):
        pass

    def _tree_menu(self, pos):
        it = self.tree.itemAt(pos)
        if it is None:
            return
        self.tree.setCurrentItem(it)
        node = it.data(0, Qt.ItemDataRole.UserRole)
        if not node:
            return
        kind, ident = node
        m = QMenu(self)
        if kind == "cat":
            m.addAction("在此分类下新建标签").triggered.connect(lambda _c=False, c=ident: self._add_tag(c))
            m.addAction("新建子分类").triggered.connect(lambda _c=False, c=ident: self._add_cat(c))
            m.addAction("重命名分类").triggered.connect(self._rename_cat)
            m.addSeparator()
            act = m.addAction("删除分类")
            act.triggered.connect(self._del_cat)
        elif kind == "uncat":
            m.addAction("新建标签").triggered.connect(lambda _c=False: self._add_tag(None))
        else:
            m.addAction("编辑标签…").triggered.connect(lambda _c=False, t=ident: self._edit_tag(t))
            m.addAction("删除标签").triggered.connect(lambda _c=False, t=ident: self._del_tag(t))
        m.exec(self.tree.viewport().mapToGlobal(pos))

    def _del_tag(self, tag_id):
        t = ps.get_tag(tag_id)
        name = t["name"] if t else "这个标签"
        if not _confirm(self, "删除标签", "确认删除标签「%s」吗？它下面的提示词也会一起删掉。" % name):
            return
        ps.delete_tag(tag_id)
        if self.wb.current_tag() == tag_id:
            self.wb._cur_tag = None
        self._reload_tree()
        self._on_tag(None)

    def _add_cat(self, parent_id=None):
        title = "新建分类" if parent_id is None else "新建子分类"
        d, eds = _form_dlg(self, title, [("name", "名称 *", "输入分类名称…")], ok_text="确定")
        d.resize(360, d.sizeHint().height())
        if run_dialog(d) != QDialog.DialogCode.Accepted or not _val(eds["name"]):
            return
        cid = ps.add_category(_val(eds["name"]), parent_id)
        self._reload_tree()
        if cid in self._cat_items:
            self.tree.setCurrentItem(self._cat_items[cid])

    def _rename_cat(self):
        node = self._node()
        if node is None or node[0] != "cat":
            return
        cid = node[1]
        cur = self._cat_items[cid].text(0)
        d, eds = _form_dlg(self, "重命名分类", [("name", "名称 *", "分类名")], {"name": cur}, ok_text="确定")
        d.resize(360, d.sizeHint().height())
        if run_dialog(d) != QDialog.DialogCode.Accepted or not _val(eds["name"]):
            return
        ps.rename_category(cid, _val(eds["name"]))
        self._reload_tree()

    def _del_cat(self):
        node = self._node()
        if node is None or node[0] != "cat":
            return
        cur = self._cat_items[node[1]].text(0)
        if not _confirm(self, "删除分类", "删除分类「%s」及其子分类后，其下标签将保留并移至「未分类」。" % cur):
            return
        ps.delete_category(node[1])
        self._reload_tree()

    def _tag_form(self, title, vals, ok_text="保存标签"):
        """标签弹窗：名称* / 类别（下拉） / 备注"""
        t = theme.current()
        # 无边框圆角弹窗：不传 parent 构造（带父窗口构造会按父模板把置顶位置 False），先挂到顶层工作台窗口上
        d = QDialog(None, Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        d.setParent(self.window())
        d.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        d.setWindowTitle(title)
        d.setModal(True)
        # 用外层容器画圆角卡片，弹窗本身透明（跟工作台主窗体一样的做法）
        wrap = QFrame()
        wrap.setObjectName("wbDlgPanel")
        _drop_shadow(wrap)
        dlg_outer = QVBoxLayout(d)
        dlg_outer.setContentsMargins(16, 16, 16, 20)
        dlg_outer.addWidget(wrap)
        lay = QVBoxLayout(wrap)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(10)

        head = QHBoxLayout()
        ic = _icon_label("sell", t["accent_text"], 18)
        ibox = QFrame()
        ibox.setFixedSize(28, 28)
        ibl = QVBoxLayout(ibox)
        ibl.setContentsMargins(0, 0, 0, 0)
        ibl.addWidget(ic, 0, Qt.AlignmentFlag.AlignCenter)
        ibox.setStyleSheet("background: %s; border-radius: 8px;" % t["accent_soft"])
        head.addWidget(ibox)
        lb = QLabel(title)
        lb.setStyleSheet("color: %s; font-size: 15px; font-weight: 600;" % t["text_strong"])
        head.addWidget(lb)
        head.addStretch(1)
        close = QPushButton()
        close.setObjectName("wbClose")
        close.setFixedSize(28, 28)
        close.setCursor(Qt.CursorShape.PointingHandCursor)
        _icon_btn_set_style(close, "close", t["text"], 16)
        close.clicked.connect(d.reject)
        head.addWidget(close)
        lay.addLayout(head)

        cap = QLabel('名称 <span style="color:%s;">*</span>' % t["danger"])
        cap.setStyleSheet("color: %s; font-size: 12px; font-weight: 600;" % t["text_strong"])
        lay.addWidget(cap)
        ed_name = QLineEdit(vals.get("name", ""))
        ed_name.setPlaceholderText("标签显示名（必填）")
        ed_name.setFixedHeight(36)
        lay.addWidget(ed_name)

        cap2 = QLabel("类别（哪个 AI 用）")
        cap2.setStyleSheet("color: %s; font-size: 12px; font-weight: 600;" % t["text_strong"])
        lay.addWidget(cap2)
        cb = _Combo()
        for mid, mlabel in ps.models_available():
            cb.addItem(mlabel, mid)
        idx = cb.findData(vals.get("ai_model") or self.wb.current_model())
        cb.setCurrentIndex(idx if idx >= 0 else 0)
        cb.setFixedHeight(36)
        lay.addWidget(cb)

        cap3 = QLabel("备注")
        cap3.setStyleSheet("color: %s; font-size: 12px; font-weight: 600;" % t["text_strong"])
        lay.addWidget(cap3)
        ed_note = QPlainTextEdit(vals.get("note", ""))
        ed_note.setPlaceholderText("记录标签适用场景、搭配建议或注意事项…")
        ed_note.setFixedHeight(66)
        lay.addWidget(ed_note)

        row = QHBoxLayout()
        row.addStretch(1)
        cancel = QPushButton("取消")
        cancel.clicked.connect(d.reject)
        ok = QPushButton(ok_text)
        ok.setDefault(True)
        ok.clicked.connect(d.accept)
        row.addWidget(cancel)
        row.addWidget(ok)
        lay.addLayout(row)

        _style_dialog(d)
        # 额外：弹窗里 objectName 的控件也跟随主题（_style_dialog 只给默认控件）
        d.setStyleSheet(d.styleSheet() + """
QFrame#wbSwitchBox {{ background: %s; border: 1px solid %s; border-radius: 9px; }}
QPushButton#wbClose {{ background: transparent; border: none; border-radius: 7px; padding: 0; }}
QPushButton#wbClose:hover {{ background: %s; }}
QFrame#wbDlgPanel {{ background: %s; border: 1px solid %s; border-radius: 12px; }}
""" % (t["input_bg"], t["input_border"], t["row_hover"], t["panel"], t["card_border"]))
        _sync_dialog_top(d, self.window())
        d.resize(460, d.sizeHint().height())
        # 无边框弹窗：面板空白处、标题文字都能按住拖动
        for _w in [wrap, lb, cap, cap2, cap3]:
            _w.mousePressEvent = lambda e, _d=d: _dlg_start_drag(_d, e)
            _w.mouseMoveEvent = lambda e, _d=d: _dlg_do_drag(_d, e)
            _w.mouseReleaseEvent = lambda e, _d=d: _dlg_end_drag(_d, e)
        return d, {"name": ed_name, "note": ed_note}, cb

    def _add_tag(self, cat_id=None):
        if cat_id is None:
            node = self._node()
            if node is not None and node[0] == "cat":
                cat_id = node[1]
        d, eds, cb = self._tag_form("新建标签", {"ai_model": self.wb.current_model()}, "保存标签")
        if run_dialog(d) != QDialog.DialogCode.Accepted:
            return
        name = eds["name"].text().strip()
        if not name:
            return
        model = cb.currentData() or self.wb.current_model()
        if model != self.wb.current_model():
            self.wb.set_model(model)
            if model != self.wb.current_model():
                cat_id = None
        tid = ps.add_tag(cat_id, name,
                         note=eds["note"].toPlainText().strip(),
                         ai_model=model)
        self._reload_tree(keep_tag=tid)
        self.wb.set_current_tag(tid)
        self._on_tag(tid)
        self.wb.refresh_other(self, tid)

    def _edit_tag(self, tag_id):
        t = ps.get_tag(tag_id)
        if t is None:
            return
        d, eds, cb = self._tag_form("编辑标签", t, "保存标签")
        if run_dialog(d) != QDialog.DialogCode.Accepted:
            return
        new_model = cb.currentData() or t["ai_model"]
        kw = dict(name=eds["name"].text().strip() or t["name"],
                  note=eds["note"].toPlainText().strip(),
                  ai_model=new_model)
        if new_model != t["ai_model"]:
            kw["category_id"] = None
        ps.update_tag(tag_id, **kw)
        if new_model != self.wb.current_model():
            self.wb.set_model(new_model)
            self._reload_tree(keep_tag=tag_id)
        else:
            self._reload_tree(keep_tag=tag_id)
        self._on_tag(tag_id)
        self.wb.refresh_other(self, tag_id)


def _confirm(parent, title, message, ok_text="确认删除"):
    """删除确认框（QMessageBox 样式和工作台不搭，自己做一个；工作台置顶时跟着置顶）"""
    t = theme.current()
    d = _CenteredDialog(parent)
    d.setWindowTitle(title)
    d.setModal(True)
    _sync_dialog_top(d, parent)
    lay = QVBoxLayout(d)
    lay.setContentsMargins(20, 18, 20, 16)
    lay.setSpacing(8)
    tl = QLabel(title)
    tl.setStyleSheet("color: %s; font-size: 15px; font-weight: 600;" % t["text_strong"])
    lay.addWidget(tl)
    ml = QLabel(message)
    ml.setWordWrap(True)
    ml.setStyleSheet("color: %s; font-size: 13px;" % t["text"])
    lay.addWidget(ml)
    lay.addSpacing(4)
    row = QHBoxLayout()
    row.addStretch(1)
    cancel = QPushButton("取消")
    cancel.clicked.connect(d.reject)
    ok = QPushButton(ok_text)
    ok.setDefault(True)
    ok.clicked.connect(d.accept)
    row.addWidget(cancel)
    row.addWidget(ok)
    lay.addLayout(row)
    _style_dialog(d)
    d.setStyleSheet(d.styleSheet() + """
QPushButton:default { background: %s; color: %s; }
QPushButton:default:hover { background: %s; }
""" % (t["danger"], t["panel"], t["danger"]))
    d.resize(380, d.sizeHint().height())
    return run_dialog(d) == QDialog.DialogCode.Accepted


# ------------------------------------------------------------
# 页面一：标签管理
# ------------------------------------------------------------
class TagsPage(QWidget, TagTreeMixin):
    """标签管理：模型 tab + 搜索 + 左分类标签树 + 右标签列表 / 详情卡"""

    def __init__(self, wb):
        super().__init__()
        self.wb = wb
        self._rows = []
        self._searching = False
        self._mode = "list"     # list | detail | search
        self._detail_id = None
        self._cur_node = None   # (kind, id) 当前右侧列表对应节点
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        # 顶栏工具区
        tb = QFrame()
        tb.setObjectName("wbToolbar")
        tl = QHBoxLayout(tb)
        tl.setContentsMargins(16, 10, 16, 10)
        tl.setSpacing(10)
        self.tab_bar, self._tab_btns = _model_tabs(self, self.wb.set_model, self.wb.current_model())
        tl.addWidget(self.tab_bar)
        self.ed_search = SearchEdit("搜索名称 / 备注…")
        self.ed_search.setFixedWidth(240)
        self.ed_search.textChanged.connect(self._on_search)
        tl.addWidget(self.ed_search)
        tl.addStretch(1)
        self.btn_cat = _btn("新建分类", self._add_cat_all, "wbGhost", "folder", None, 15, 34)
        tl.addWidget(self.btn_cat)
        self.btn_tag = _btn("新建标签", self._add_tag_all, "wbPrimary", "add", None, 16, 34)
        self.btn_tag.setMinimumWidth(104)
        tl.addWidget(self.btn_tag)
        lay.addWidget(tb)

        # 内容区：左树 + 分隔条 + 右面板
        sp = QSplitter(Qt.Orientation.Horizontal)
        sp.setHandleWidth(12)
        sp.setChildrenCollapsible(False)
        sp.setStyleSheet("QSplitter { background: transparent; }"
                         "QSplitter::handle { background: transparent; }")
        sp.addWidget(self._wrap_tree_pane("分类与标签树"))
        sp.insertWidget(1, _SplitHandle())

        # 右面板
        self.pane = _pane(self, "wbPane")
        pl = QVBoxLayout(self.pane)
        pl.setContentsMargins(0, 0, 0, 0)
        pl.setSpacing(0)
        head, self.lb_title, self.lb_sub, _ = _pane_head("标签详情", "")
        self.lb_title.setText("全部标签")
        pl.addWidget(head)
        self.body = _FlowScroll()
        pl.addWidget(self.body, 1)
        sp.addWidget(self.pane)
        sp.setSizes([290, 12, 620])
        lay.addWidget(sp, 1)

        self._refresh_toolbar_icons()

    def _wrap_tree_pane(self, title):
        # 先把树建出来，再挪进带头部和计数的圆角面板
        self._build_tree().setParent(None)
        pane = _pane(self, "wbTreePane")
        lay = QVBoxLayout(pane)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        head = QFrame()
        head.setObjectName("wbPaneHead")
        head.setFixedHeight(38)
        hl = QHBoxLayout(head)
        hl.setContentsMargins(12, 0, 12, 0)
        hl.setSpacing(6)
        tl = QLabel(title)
        tl.setObjectName("wbPaneTitle")
        hl.addWidget(tl)
        hl.addStretch(1)
        self.lb_count = QLabel("0 个标签")
        self.lb_count.setObjectName("wbPaneSub")
        hl.addWidget(self.lb_count)
        lay.addWidget(head)
        wrap = QLabel()
        wrap.setObjectName("wbTreeWrap")
        wl = QVBoxLayout(wrap)
        wl.setContentsMargins(6, 6, 4, 6)
        wl.addWidget(self.tree)
        lay.addWidget(wrap, 1)
        self.tree.setMinimumWidth(180)
        return pane

    def _refresh_toolbar_icons(self):
        t = theme.current()
        _icon_btn_set_style(self.btn_cat, "folder", t["accent_text"], 15)
        _icon_btn_set_style(self.btn_tag, "add", t["on_accent"], 16)

    def on_theme(self):
        self._refresh_toolbar_icons()
        self.tree.viewport().update()
        self._fill()

    def on_model_changed(self, mid):
        b = self._tab_btns.get(mid)
        if b is not None:
            b.setChecked(True)
        self._searching = False
        self.ed_search.blockSignals(True)
        self.ed_search.clear()
        self.ed_search.blockSignals(False)
        self._detail_id = None
        self._mode = "list"
        self._reload_tree(keep_tag=None)
        self._fill()

    def reload(self):
        self._reload_tree(keep_tag=self.wb.current_tag())
        self._fill()

    def _add_cat_all(self):
        self._add_cat(None)

    def _add_tag_all(self):
        node = self._node()
        cat_id = node[1] if node and node[0] == "cat" else None
        if cat_id is None and self._cur_node and self._cur_node[0] == "cat":
            cat_id = self._cur_node[1]
        self._add_tag(cat_id)

    # ---------- 搜索 ----------
    def _on_search(self):
        kw = self.ed_search.text().strip()
        self._searching = bool(kw)
        if self._searching:
            self._detail_id = None
            self._mode = "search"
        else:
            self._mode = "list"
        self._fill()

    def _on_tag(self, tag_id):
        if self._searching:
            return
        if tag_id is not None:
            self._detail_id = tag_id
            self._mode = "detail"
            self._cur_node = ("tag", tag_id)
            node = self._node()
            if node and node[0] != "tag" and self._tag_items.get(tag_id) is not None:
                self.tree.blockSignals(True)
                self.tree.setCurrentItem(self._tag_items[tag_id])
                self.tree.blockSignals(False)
        else:
            self._detail_id = None
        self._fill()

    def _on_cat(self, cat_id):
        if self._searching:
            return
        self._detail_id = None
        self._mode = "list"
        self._cur_node = ("cat", cat_id) if cat_id is not None else ("uncat", None)
        # 右键/未分类等场景树当前项可能还停在某个标签上：清掉选中，避免右侧继续按标签渲染
        if cat_id is None and self._uncat is None:
            self.tree.blockSignals(True)
            self.tree.setCurrentItem(None)
            self.tree.clearSelection()
            self.tree.blockSignals(False)
        self._fill()

    # ---------- 渲染右侧 ----------
    def _fill(self):
        self.body.clear()
        model = self.wb.current_model()
        kw = self.ed_search.text().strip()
        all_tags = ps.list_all_tags(ai_model=model)
        self.lb_count.setText("%d 个标签" % len(all_tags))

        if self._searching or kw:
            tags = ps.list_tags(search=kw, ai_model=model)
            self._rows = tags
            self.lb_title.setText("%s · 搜索结果 %d 个标签" % (ps.model_label(model), len(tags)))
            self.lb_sub.setText("关键词：「%s」" % kw)
            if not tags:
                self._show_empty("search_off", "搜索结果 0 个标签", "尝试更换名称或备注关键词")
                return
            for t in tags:
                self.body.add(self._tag_row(t, show_cat=True))
            self.body.finish()
            return

        node = self._node()
        if self._mode == "detail" and self._detail_id is not None:
            t = ps.get_tag(self._detail_id)
            if t is not None and t["ai_model"] == model:
                self._rows = []
                self._render_detail(t)
                return
            self._mode = "list"

        self._rows = []
        if node is None or node[0] == "uncat":
            title = "%s · 未分类 (%d)" % (ps.model_label(model), len([x for x in all_tags if x["category_id"] is None]))
            self.lb_title.setText(title)
            self.lb_sub.setText("点击标签行查看详情卡")
            self._render_list([x for x in all_tags if x["category_id"] is None], None)
            return
        kind, ident = node
        if kind == "cat":
            ids = self._descendant_cats(ident)
            tags = [x for x in all_tags if x["category_id"] in ids]
            path = self._cat_path(ident)
            self.lb_title.setText("%s · %s (%d)" % (ps.model_label(model), path, len(tags)))
            self.lb_sub.setText("点击标签行查看详情卡")
            self._render_list(tags, ident)
        else:
            t = ps.get_tag(ident)
            if t is None:
                self._render_list(all_tags, None)
                return
            self._rows = []
            self._render_detail(t)

    def _render_list(self, tags, cat_id):
        self._rows = tags
        if not tags:
            self._show_empty("label_off", "该分类下暂无标签", "点击上方「新建标签」或右键分类添加标签", with_btn=True, cat_id=cat_id)
            return
        for t in tags:
            self.body.add(self._tag_row(t, show_cat=True))
        self.body.finish()

    def _render_detail(self, t):
        model = self.wb.current_model()
        path = self._cat_path(t["category_id"]) if t["category_id"] else "未分类"
        self.lb_title.setText("标签详情 · %s" % t["name"])
        self.lb_sub.setText("%s · %s" % (ps.model_label(t["ai_model"]), path))

        card = QFrame()
        card.setObjectName("wbCard")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(20, 18, 20, 18)
        cl.setSpacing(14)

        # 头部：标题 + 徽标 + 编辑 / 删除
        h = QHBoxLayout()
        h.setSpacing(8)
        col = QVBoxLayout()
        col.setSpacing(3)
        r1 = QHBoxLayout()
        r1.setSpacing(8)
        name = QLabel(t["name"])
        name.setStyleSheet("color: %s; font-size: 15px; font-weight: 600;" % theme.current()["text_strong"])
        r1.addWidget(name)
        r1.addStretch(1)
        col.addLayout(r1)
        sub = QLabel("%s · %s" % (ps.model_label(t["ai_model"]), path))
        sub.setStyleSheet("color: %s; font-size: 12px;" % theme.current()["text_muted"])
        col.addWidget(sub)
        h.addLayout(col, 1)
        eb = _btn("编辑标签", lambda: self._edit_tag(t["id"]), "wbEditChip", "edit", theme.current()["accent_text"], 14, 28)
        h.addWidget(eb, 0, Qt.AlignmentFlag.AlignTop)
        db = _btn("删除", lambda: self._del_tag(t["id"]), "wbDangerOutline", "delete", theme.current()["danger"], 14, 28)
        h.addWidget(db, 0, Qt.AlignmentFlag.AlignTop)
        cl.addLayout(h)
        cl.addWidget(_hline())

        # 字段网格：名称 / 类别
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(6)

        def field(label, value, muted=False):
            box = QWidget()
            bl = QVBoxLayout(box)
            bl.setContentsMargins(0, 0, 0, 0)
            bl.setSpacing(4)
            cap = QLabel(label)
            cap.setStyleSheet("color: %s; font-size: 12px; font-weight: 600;" % theme.current()["text_muted"])
            bl.addWidget(cap)
            fr = QFrame()
            fr.setObjectName("wbField")
            fl = QVBoxLayout(fr)
            fl.setContentsMargins(10, 7, 10, 7)
            vl = QLabel(value or "暂无备注")
            vl.setObjectName("wbFieldText")
            vl.setWordWrap(True)
            vl.setStyleSheet("color: %s; font-size: 13px;" % (theme.current()["text_muted"] if muted else theme.current()["text_strong"]))
            fl.addWidget(vl)
            bl.addWidget(fr)
            return box

        grid.addWidget(field("名称", t["name"]), 0, 0)
        grid.addWidget(field("类别（模型）", ps.model_label(t["ai_model"])), 0, 1)
        cl.addLayout(grid)

        nb = field("备注", t["note"], muted=not t["note"])
        cl.addWidget(nb)

        cl.addStretch(1)
        self.body.add(card)
        self.body.finish()

    def _tag_row(self, t, show_cat=True):
        row = QFrame()
        row.setObjectName("wbListRow")
        row.setCursor(Qt.CursorShape.PointingHandCursor)
        rl = QHBoxLayout(row)
        rl.setContentsMargins(12, 8, 10, 8)
        rl.setSpacing(8)
        col = QVBoxLayout()
        col.setSpacing(2)
        r1 = QHBoxLayout()
        r1.setSpacing(6)
        nm = QLabel(t["name"])
        nm.setObjectName("wbRowName")
        r1.addWidget(nm)
        r1.addStretch(1)
        col.addLayout(r1)
        note = t["note"] if t["note"] else (self._cat_path(t["category_id"]) if t["category_id"] else "未分类")
        sub = QLabel(note)
        sub.setObjectName("wbRowSub")
        col.addWidget(sub)
        rl.addLayout(col, 1)
        ch = _icon_label("chevron_right", theme.current()["text_dim"], 16)
        rl.addWidget(ch, 0, Qt.AlignmentFlag.AlignVCenter)
        row.installEventFilter(self)
        row._tag_id = t["id"]
        row.mouseReleaseEvent = lambda e, tid=t["id"]: self._open_detail(tid)
        return row

    def _open_detail(self, tag_id):
        self._searching = False
        if self.ed_search.text():
            self.ed_search.blockSignals(True)
            self.ed_search.clear()
            self.ed_search.blockSignals(False)
        self._detail_id = tag_id
        self._mode = "detail"
        self.wb.set_current_tag(tag_id)
        it = self._tag_items.get(tag_id)
        if it is not None:
            self.tree.blockSignals(True)
            self.tree.setCurrentItem(it)
            self.tree.blockSignals(False)
        self._cur_node = ("tag", tag_id)
        self._fill()

    def _show_empty(self, icon, title, sub, with_btn=False, cat_id=None):
        box = QFrame()
        box.setObjectName("wbEmpty")
        lay = QVBoxLayout(box)
        lay.setContentsMargins(20, 40, 20, 40)
        lay.setSpacing(6)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ic = _icon_label(icon, theme.current()["text_dim"], 36)
        lay.addWidget(ic, 0, Qt.AlignmentFlag.AlignCenter)
        tl = QLabel(title)
        tl.setObjectName("wbEmptyTitle")
        lay.addWidget(tl, 0, Qt.AlignmentFlag.AlignCenter)
        sl = QLabel(sub)
        sl.setObjectName("wbEmptySub")
        lay.addWidget(sl, 0, Qt.AlignmentFlag.AlignCenter)
        if with_btn:
            b = QPushButton("+ 新建标签")
            b.setObjectName("wbChipBtn")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFixedHeight(28)
            b.clicked.connect(lambda _c=False, c=cat_id: self._add_tag(c))
            lay.addWidget(b, 0, Qt.AlignmentFlag.AlignCenter)
        self.body.add(box)
        self.body.finish()

    # ---------- 辅助 ----------
    def _cat_path(self, cid):
        if cid is None:
            return "未分类"
        cats = {c["id"]: c for c in ps.list_categories()}
        parts = []
        cur = cid
        guard = 0
        while cur is not None and cur in cats and guard < 20:
            parts.insert(0, cats[cur]["name"])
            cur = cats[cur]["parent_id"]
            guard += 1
        return " / ".join(parts) if parts else "未分类"

    def _descendant_cats(self, cid):
        out = {cid}
        cats = ps.list_categories()
        changed = True
        while changed:
            changed = False
            for c in cats:
                if c["parent_id"] in out and c["id"] not in out:
                    out.add(c["id"])
                    changed = True
        return out

    def _row_text(self, t):
        note = ("  ·  " + t["note"]) if t["note"] else ""
        return "%s%s" % (t["name"], note)

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Type.MouseButtonPress:
            tid = getattr(obj, "_tag_id", None)
            if tid is not None:
                self._open_detail(tid)
                return True
        return super().eventFilter(obj, ev)


# ------------------------------------------------------------
# 页面二：提示词管理
# ------------------------------------------------------------
class TagPromptPage(QWidget, TagTreeMixin):
    """提示词管理：模型 tab + 搜索 + 左分类标签树 + 右提示词卡片列表（行内表单编辑）"""

    def __init__(self, wb):
        super().__init__()
        self.wb = wb
        self.tag_id = None
        self._prompts = []
        self._creating = False
        self._editing_id = None
        self._toast = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        # 顶栏工具区
        tb = QFrame()
        tb.setObjectName("wbToolbar")
        tl = QHBoxLayout(tb)
        tl.setContentsMargins(16, 10, 16, 10)
        tl.setSpacing(10)
        self.tab_bar, self._tab_btns = _model_tabs(self, self.wb.set_model, self.wb.current_model())
        tl.addWidget(self.tab_bar)
        self.ed_search = SearchEdit("搜索标签或提示词内容…")
        self.ed_search.setFixedWidth(240)
        self.ed_search.textChanged.connect(self._on_search)
        tl.addWidget(self.ed_search)
        tl.addStretch(1)
        self.btn_new = _btn("新建提示词", self._start_create, "wbPrimary", "add", None, 16, 34)
        self.btn_new.setMinimumWidth(104)
        tl.addWidget(self.btn_new)
        lay.addWidget(tb)

        sp = QSplitter(Qt.Orientation.Horizontal)
        sp.setHandleWidth(12)
        sp.setChildrenCollapsible(False)
        sp.setStyleSheet("QSplitter { background: transparent; }"
                         "QSplitter::handle { background: transparent; }")
        sp.addWidget(self._wrap_tree_pane("分类与标签树"))
        sp.insertWidget(1, _SplitHandle())

        # 右面板
        self.pane = _pane(self, "wbPane")
        pl = QVBoxLayout(self.pane)
        pl.setContentsMargins(0, 0, 0, 0)
        pl.setSpacing(0)
        head = QFrame()
        head.setObjectName("wbPaneHead")
        head.setFixedHeight(40)
        hl = QHBoxLayout(head)
        hl.setContentsMargins(16, 0, 16, 0)
        hl.setSpacing(8)
        self.lb_title = QLabel("暂无标签")
        self.lb_title.setObjectName("wbPaneTitle")
        self.lb_title.setFixedHeight(24)
        self.lb_title.setMinimumWidth(120)
        self.lb_title.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        hl.addWidget(self.lb_title, 0, Qt.AlignmentFlag.AlignVCenter)
        self.lb_meta = QLabel("")
        self.lb_meta.setObjectName("wbMeta")
        self.lb_meta.setFixedHeight(22)
        self.lb_meta.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        hl.addWidget(self.lb_meta, 0, Qt.AlignmentFlag.AlignVCenter)
        hl.addStretch(1)
        self.lb_saved = QLabel("已保存")
        self.lb_saved.setObjectName("wbSaved")
        self.lb_saved.setFixedHeight(20)
        self.lb_saved.hide()
        hl.addWidget(self.lb_saved)
        pl.addWidget(head)
        self.body = _FlowScroll()
        pl.addWidget(self.body, 1)
        sp.addWidget(self.pane)
        sp.setSizes([270, 12, 650])
        lay.addWidget(sp, 1)

        self._refresh_toolbar_icons()
        self._saved_timer = QTimer(self)
        self._saved_timer.setSingleShot(True)
        self._saved_timer.timeout.connect(self.lb_saved.hide)

    def _wrap_tree_pane(self, title):
        self._build_tree().setParent(None)
        pane = _pane(self, "wbTreePane")
        lay = QVBoxLayout(pane)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        head = QFrame()
        head.setObjectName("wbPaneHead")
        head.setFixedHeight(38)
        hl = QHBoxLayout(head)
        hl.setContentsMargins(12, 0, 12, 0)
        hl.setSpacing(6)
        tl = QLabel(title)
        tl.setObjectName("wbPaneTitle")
        hl.addWidget(tl)
        hl.addStretch(1)
        self.lb_count = QLabel("0 个标签")
        self.lb_count.setObjectName("wbPaneSub")
        hl.addWidget(self.lb_count)
        lay.addWidget(head)
        wrap = QLabel()
        wrap.setObjectName("wbTreeWrap")
        wl = QVBoxLayout(wrap)
        wl.setContentsMargins(6, 6, 4, 6)
        wl.addWidget(self.tree)
        lay.addWidget(wrap, 1)
        self.tree.setMinimumWidth(180)
        return pane

    def _refresh_toolbar_icons(self):
        t = theme.current()
        _icon_btn_set_style(self.btn_new, "add", t["on_accent"], 16)

    def on_theme(self):
        self._refresh_toolbar_icons()
        if getattr(self, "_add_link", None) is not None:
            self._add_link.setIcon(_svg_icon("add", theme.current()["accent_text"], 14))
        self.tree.viewport().update()
        self.load_tag(self.tag_id)

    # ---------- 模型 / 搜索 ----------
    def on_model_changed(self, mid):
        b = self._tab_btns.get(mid)
        if b is not None:
            b.setChecked(True)
        self._creating = False
        self._editing_id = None
        self.ed_search.blockSignals(True)
        self.ed_search.clear()
        self.ed_search.blockSignals(False)
        self._reload_tree(keep_tag=None)
        t = self.wb.current_tag()
        tt = ps.get_tag(t) if t is not None else None
        if tt is None or tt.get("ai_model") != mid:
            self.wb._cur_tag = None
            t = None
        self.load_tag(t)

    def _on_search(self):
        self._reload_tree(keep_tag=self.wb.current_tag())
        if self._node() is None:
            self.load_tag(self.wb.current_tag())

    def reload(self):
        self._reload_tree(keep_tag=self.wb.current_tag())
        self.load_tag(self.wb.current_tag())

    # ---------- 左侧树 ----------
    def _reload_tree(self, keep_tag=None):
        kw = self.ed_search.text().strip()
        cats = ps.list_categories()
        model = self.wb.current_model()
        if kw:
            tags = ps.list_tags(search=kw, ai_model=model)
        else:
            tags = ps.list_all_tags(ai_model=model)
        self.tree.set_tag_counts({t["id"]: ps.count_prompts(t["id"]) for t in tags})
        by_parent = {}
        for c in cats:
            by_parent.setdefault(c["parent_id"], []).append(c)
        by_cat = {}
        for t in tags:
            by_cat.setdefault(t["category_id"], []).append(t)
        self.tree.blockSignals(True)
        self.tree.clear()
        self._cat_items = {}
        self._tag_items = {}
        self._uncat = None

        if kw and not tags:
            self.tree.blockSignals(False)
            self.lb_count.setText("0 个标签")
            return

        def add_cat(parent, pid):
            for c in by_parent.get(pid, []):
                if kw and c["id"] not in by_cat and not self._cat_has_tags(c["id"], by_parent, by_cat):
                    continue
                it = QTreeWidgetItem([c["name"]])
                it.setData(0, Qt.ItemDataRole.UserRole, ("cat", c["id"]))
                if parent is None:
                    self.tree.addTopLevelItem(it)
                else:
                    parent.addChild(it)
                self._cat_items[c["id"]] = it
                add_cat(it, c["id"])

        add_cat(None, None)
        for cat_id, items in by_cat.items():
            parent = self._cat_items.get(cat_id)
            for t in items:
                it = QTreeWidgetItem([t["name"]])
                it.setData(0, Qt.ItemDataRole.UserRole, ("tag", t["id"]))
                if parent is not None:
                    parent.addChild(it)
                else:
                    if self._uncat is None:
                        unc = QTreeWidgetItem(["未分类"])
                        unc.setData(0, Qt.ItemDataRole.UserRole, ("uncat", None))
                        unc.setFlags(unc.flags() & ~Qt.ItemFlag.ItemIsSelectable)
                        self.tree.addTopLevelItem(unc)
                        self._uncat = unc
                    self._uncat.addChild(it)
                self._tag_items[t["id"]] = it
        self.tree.expandAll()
        self.lb_count.setText("%d 个标签" % len(tags))
        target = keep_tag if keep_tag is not None else self.wb.current_tag()
        it = self._tag_items.get(target) if target is not None else None
        if it is None and self.tree.topLevelItemCount():
            # 取第一个标签节点
            for tid, ti in self._tag_items.items():
                it = ti
                break
        if it is not None:
            self.tree.setCurrentItem(it)
        self.tree.blockSignals(False)
        if it is not None:
            node = it.data(0, Qt.ItemDataRole.UserRole)
            if node:
                if node[0] == "tag":
                    self.wb._cur_tag = node[1]
                    self._load(node[1])
                else:
                    self._load(None)

    def _cat_has_tags(self, cid, by_parent, by_cat):
        if by_cat.get(cid):
            return True
        for ch in by_parent.get(cid, []):
            if self._cat_has_tags(ch["id"], by_parent, by_cat):
                return True
        return False

    def _on_tag(self, tag_id):
        if tag_id is not None:
            node = self._node()
            if node and node[0] != "tag" and self._tag_items.get(tag_id) is not None:
                self.tree.blockSignals(True)
                self.tree.setCurrentItem(self._tag_items[tag_id])
                self.tree.blockSignals(False)
        self._load(tag_id)

    def _on_cat(self, cat_id):
        pass

    # ---------- 右侧 ----------
    def _load(self, tag_id):
        self.tag_id = tag_id
        self._creating = False
        self._editing_id = None
        self.load_tag(tag_id)

    def load_tag(self, tag_id):
        self.tag_id = tag_id
        t = ps.get_tag(tag_id) if tag_id is not None else None
        self._prompts = ps.list_prompts(tag_id) if t else []
        self._render(t)

    def _render(self, t):
        self.body.clear()
        if t is None:
            self.lb_title.setText("%s · 暂无标签" % ps.model_label(self.wb.current_model()))
            self.lb_meta.setText("")
            self.lb_meta.hide()
            self._render_no_tag()
            return
        path = self._cat_path(t["category_id"])
        self.lb_title.setText(t["name"])
        self.lb_meta.setText("%s · %s" % (ps.model_label(t["ai_model"]), path))
        self.lb_meta.show()

        # 列表头：标签下的提示词 (N) + 添加提示词
        hr = QHBoxLayout()
        hr.setContentsMargins(0, 0, 0, 0)
        hr.setSpacing(6)
        hd = QLabel("标签下的提示词 (%d)" % len(self._prompts))
        hd.setStyleSheet("color: %s; font-size: 12px; font-weight: 600;" % theme.current()["text_strong"])
        hr.addWidget(hd)
        hr.addStretch(1)
        ab = QPushButton("添加提示词")
        ab.setObjectName("wbInlineLink")
        ab.setCursor(Qt.CursorShape.PointingHandCursor)
        ab.setIcon(_svg_icon("add", theme.current()["accent_text"], 14))
        ab.setIconSize(QSize(14, 14))
        ab.clicked.connect(self._start_create)
        self._add_link = ab
        hr.addWidget(ab)
        hw = QWidget()
        hw.setLayout(hr)
        hw.setObjectName("wbPromptHead")
        self.body.add(hw)

        # 空状态
        if not self._prompts and not self._creating:
            self._show_empty_prompt()
            self.body.finish()
            return

        # 行内新建表单
        if self._creating:
            self.body.add(self._form_card(None))

        # 卡片列表
        for p in self._prompts:
            if self._editing_id == p["id"]:
                self.body.add(self._form_card(p))
            else:
                self.body.add(self._prompt_card(p))
        self.body.finish()

    def _render_no_tag(self):
        box = QFrame()
        box.setObjectName("wbEmpty")
        lay = QVBoxLayout(box)
        lay.setContentsMargins(20, 40, 20, 40)
        lay.setSpacing(6)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(_icon_label("label_off", theme.current()["text_dim"], 36), 0, Qt.AlignmentFlag.AlignCenter)
        tl = QLabel("请先选择一个标签")
        tl.setObjectName("wbEmptyTitle")
        lay.addWidget(tl, 0, Qt.AlignmentFlag.AlignCenter)
        sl = QLabel("在左侧分类标签树里点选标签，查看并管理它下面的提示词")
        sl.setObjectName("wbEmptySub")
        lay.addWidget(sl, 0, Qt.AlignmentFlag.AlignCenter)
        self.body.add(box)
        self.body.finish()

    def _show_empty_prompt(self):
        box = QFrame()
        box.setObjectName("wbEmpty")
        lay = QVBoxLayout(box)
        lay.setContentsMargins(20, 36, 20, 36)
        lay.setSpacing(8)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tl = QLabel("该标签下暂无提示词")
        tl.setObjectName("wbEmptySub")
        lay.addWidget(tl, 0, Qt.AlignmentFlag.AlignCenter)
        b = QPushButton("+ 添加第一条提示词")
        b.setObjectName("wbChipBtn")
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setFixedHeight(28)
        b.clicked.connect(self._start_create)
        lay.addWidget(b, 0, Qt.AlignmentFlag.AlignCenter)
        self.body.add(box)

    def _prompt_card(self, p):
        t = theme.current()
        card = QFrame()
        card.setObjectName("wbPromptCard")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(12, 10, 12, 12)
        cl.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(6)
        nm = _EllipsisLabel(p["name"] or "（未命名）")
        nm.setStyleSheet("color: %s; font-size: 13px; font-weight: 600;" % t["text_strong"])
        top.addWidget(nm, 3)
        if p["note"]:
            nt = _EllipsisLabel("· %s" % p["note"])
            nt.setStyleSheet("color: %s; font-size: 12px;" % t["text_muted"])
            top.addWidget(nt, 2)
        else:
            top.addStretch(1)
        # 复制 / 编辑 / 删除
        bc = QPushButton("复制")
        bc.setObjectName("wbCopy")
        bc.setCursor(Qt.CursorShape.PointingHandCursor)
        bc.clicked.connect(lambda _c=False, pid=p["id"]: self._copy_prompt(pid))
        top.addWidget(bc)
        be = QPushButton("编辑")
        be.setObjectName("wbMini")
        be.setCursor(Qt.CursorShape.PointingHandCursor)
        be.clicked.connect(lambda _c=False, pid=p["id"]: self._start_edit(pid))
        top.addWidget(be)
        bd = QPushButton("删除")
        bd.setObjectName("wbDanger")
        bd.setCursor(Qt.CursorShape.PointingHandCursor)
        bd.clicked.connect(lambda _c=False, pid=p["id"]: self._del_prompt(p))
        top.addWidget(bd)
        cl.addLayout(top)

        txt = QFrame()
        txt.setObjectName("wbPromptText")
        tl = QVBoxLayout(txt)
        tl.setContentsMargins(10, 8, 10, 8)
        vl = QLabel(p["text"] or "（空）")
        vl.setObjectName("wbPromptTextLabel")
        vl.setWordWrap(True)
        vl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        tl.addWidget(vl)
        cl.addWidget(txt)
        return card

    def _form_card(self, existing):
        """行内新建 / 编辑提示词的强调描边表单卡"""
        t = theme.current()
        is_new = existing is None
        card = QFrame()
        card.setObjectName("wbFormCard")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(12, 10, 12, 10)
        cl.setSpacing(8)

        title = QLabel("新建提示词" if is_new else "编辑提示词")
        title.setStyleSheet("color: %s; font-size: 12px; font-weight: 600;" % t["accent_text"])
        cl.addWidget(title)

        grid = QHBoxLayout()
        grid.setSpacing(8)
        # 名称
        c1 = QVBoxLayout(); c1.setSpacing(3)
        cap1 = QLabel('名字 <span style="color:%s;">*</span>' % t["danger"])
        cap1.setStyleSheet("color: %s; font-size: 11px; font-weight: 600;" % t["text_strong"])
        c1.addWidget(cap1)
        ed_name = QLineEdit(existing["name"] if existing else "")
        ed_name.setPlaceholderText("输入提示词名字…")
        ed_name.setFixedHeight(32)
        c1.addWidget(ed_name)
        grid.addLayout(c1, 1)
        # 备注
        c2 = QVBoxLayout(); c2.setSpacing(3)
        cap2 = QLabel("备注")
        cap2.setStyleSheet("color: %s; font-size: 11px; font-weight: 600;" % t["text_strong"])
        c2.addWidget(cap2)
        ed_note = QLineEdit(existing["note"] if existing else "")
        ed_note.setPlaceholderText("可选备注…")
        ed_note.setFixedHeight(32)
        c2.addWidget(ed_note)
        grid.addLayout(c2, 1)
        cl.addLayout(grid)

        cap3 = QLabel('文本 <span style="color:%s;">*</span>' % t["danger"])
        cap3.setStyleSheet("color: %s; font-size: 11px; font-weight: 600;" % t["text_strong"])
        cl.addWidget(cap3)
        ed_text = QPlainTextEdit(existing["text"] if existing else "")
        ed_text.setPlaceholderText("输入提示词文本内容…")
        ed_text.setFixedHeight(64)
        cl.addWidget(ed_text)

        row = QHBoxLayout()
        row.setSpacing(6)
        row.addStretch(1)
        cancel = QPushButton("取消")
        cancel.setObjectName("wbLinkBtn")
        cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel.clicked.connect(self._cancel_form)
        row.addWidget(cancel)
        cancel.setFixedHeight(30)
        save = QPushButton("保存")
        save.setObjectName("wbPrimary")
        save.setCursor(Qt.CursorShape.PointingHandCursor)
        save.setFixedHeight(30)
        save.setMinimumWidth(56)
        save.clicked.connect(lambda _c=False: self._submit_form(existing, ed_name, ed_note, ed_text))
        row.addWidget(save)
        cl.addLayout(row)
        QTimer.singleShot(0, ed_name.setFocus)
        return card

    def _start_create(self):
        if self.tag_id is None:
            return
        self._creating = True
        self._editing_id = None
        t = ps.get_tag(self.tag_id)
        self._render(t)

    def _start_edit(self, pid):
        self._creating = False
        self._editing_id = pid
        t = ps.get_tag(self.tag_id) if self.tag_id is not None else None
        self._render(t)

    def _cancel_form(self):
        self._creating = False
        self._editing_id = None
        t = ps.get_tag(self.tag_id) if self.tag_id is not None else None
        self._render(t)

    def _submit_form(self, existing, ed_name, ed_note, ed_text):
        name = ed_name.text().strip()
        note = ed_note.text().strip()
        text = ed_text.toPlainText().strip()
        if not name:
            ed_name.setFocus()
            return
        if not text:
            ed_text.setFocus()
            return
        if existing is None:
            pid = ps.add_prompt(self.tag_id, name=name, text=text, note=note)
        else:
            pid = existing["id"]
            ps.update_prompt(pid, name=name, text=text, note=note)
        self._creating = False
        self._editing_id = None
        self.load_tag(self.tag_id)
        self._reload_tree(keep_tag=self.tag_id)
        self._flash("已保存提示词")

    def _copy_prompt(self, pid):
        p = ps.get_prompt(pid) if pid is not None else None
        if p is None:
            p = next((x for x in self._prompts if x["id"] == pid), None)
        if p is None:
            return
        cb = QApplication.clipboard()
        if cb is not None:
            cb.setText(p["text"] or "")
        self._flash("已复制提示词")

    def _del_prompt(self, p):
        if not _confirm(self, "删除提示词", "删除这条提示词？此操作不可撤销。"):
            return
        ps.delete_prompt(p["id"])
        self.load_tag(self.tag_id)
        self._reload_tree(keep_tag=self.tag_id)
        self._flash("已删除提示词")

    def _flash(self, msg):
        self.lb_saved.setText(msg)
        self.lb_saved.show()
        self._saved_timer.start(1500)

    def _cat_path(self, cid):
        if cid is None:
            return "未分类"
        cats = {c["id"]: c for c in ps.list_categories()}
        parts = []
        cur = cid
        guard = 0
        while cur is not None and cur in cats and guard < 20:
            parts.insert(0, cats[cur]["name"])
            cur = cats[cur]["parent_id"]
            guard += 1
        return " / ".join(parts) if parts else "未分类"


# ============================================================
# 页面三：组装角色（用现有标签下的提示词逐组拼装 -> 保存为角色）
# ============================================================
class _Signal(QObject):
    done = Signal(object)


class AssemblePage(QWidget):
    """组装角色：左=按分类分组的「标签 → 提示词」选择区；右=已拼装的文本快照（可存为角色 / 角色表列表、详情、参考图）"""

    THUMB = 56  # 角色表封面缩略图边长

    def __init__(self, wb):
        super().__init__()
        self.wb = wb
        self._groups = []          # [(cat_name, [(tag, path, [prompt, ...]), ...]), ...]
        self._picked = []          # [{tag_name, prompt_name, text, note}]
        self._role_id = None       # 编辑中的角色
        self._building = True
        self._images = []          # 编辑中角色的参考图 [{file}]（库内文件名）
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        tb = QFrame()
        tb.setObjectName("wbToolbar")
        tl = QHBoxLayout(tb)
        tl.setContentsMargins(16, 10, 16, 10)
        tl.setSpacing(10)
        self.tab_bar, self._tab_btns = _model_tabs(self, self.wb.set_model, self.wb.current_model())
        tl.addWidget(self.tab_bar)
        self.ed_search = SearchEdit("搜索标签或提示词…")
        self.ed_search.setFixedWidth(220)
        self.ed_search.textChanged.connect(self._on_search)
        tl.addWidget(self.ed_search)
        tl.addStretch(1)
        self.btn_clear = _btn("清空已选", self._clear_picked, "wbGhost", "close", None, 14, 34)
        tl.addWidget(self.btn_clear)
        lay.addWidget(tb)

        sp = QSplitter(Qt.Orientation.Horizontal)
        sp.setHandleWidth(12)
        sp.setChildrenCollapsible(False)
        sp.setStyleSheet("QSplitter { background: transparent; }"
                         "QSplitter::handle { background: transparent; }")

        # 左：选择区
        left = _pane(self, "wbPane")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(0)
        head, self.lb_title, self.lb_sub, _ = _pane_head("按标签选择提示词", "")
        self.lb_title.setText("选择区")
        ll.addWidget(head)
        self.body = _FlowScroll()
        ll.addWidget(self.body, 1)
        sp.addWidget(left)

        sp.insertWidget(1, _SplitHandle())

        # 右：已选清单 / 保存角色 / 角色表
        self._right_stack = QStackedWidget()
        sp.addWidget(self._right_stack)
        sp.setSizes([540, 12, 500])

        # 主视图（已选 + 保存表单 + 角色列表）
        self._right_main = QWidget()
        rl = QVBoxLayout(self._right_main)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(0)
        head2 = QFrame()
        head2.setObjectName("wbPaneHead")
        head2.setFixedHeight(40)
        hl = QHBoxLayout(head2)
        hl.setContentsMargins(16, 0, 16, 0)
        hl.setSpacing(8)
        self.lb_r_title = QLabel("拼装清单")
        self.lb_r_title.setObjectName("wbPaneTitle")
        self.lb_r_title.setFixedHeight(22)
        hl.addWidget(self.lb_r_title, 0, Qt.AlignmentFlag.AlignVCenter)
        self.lb_r_count = QLabel("0 项")
        self.lb_r_count.setObjectName("wbMeta")
        self.lb_r_count.setFixedHeight(22)
        hl.addWidget(self.lb_r_count, 0, Qt.AlignmentFlag.AlignVCenter)
        hl.addStretch(1)
        self.lb_saved = QLabel("")
        self.lb_saved.setObjectName("wbSaved")
        self.lb_saved.setFixedHeight(20)
        self.lb_saved.hide()
        hl.addWidget(self.lb_saved)
        rl.addWidget(head2)
        # 保存/取消操作栏单独一行：头部只放标题计数，窄窗口下按钮不会被裁到看不见
        act = QFrame()
        act.setObjectName("wbChipBar")
        al = QHBoxLayout(act)
        al.setContentsMargins(16, 6, 16, 2)
        al.setSpacing(6)
        self.btn_head_save = _btn("保存角色", self._save_role, "wbPrimary", None, None, 14, 30)
        self.btn_head_save.setMinimumWidth(88)
        self.btn_head_save.setToolTip("把当前拼装清单保存为角色")
        al.addWidget(self.btn_head_save)
        self.btn_head_cancel = _btn("取消编辑", self._cancel_edit, "wbGhost", None, None, 13, 28)
        self.btn_head_cancel.setToolTip("取消编辑")
        self.btn_head_cancel.hide()
        al.addWidget(self.btn_head_cancel)
        al.addStretch(1)
        rl.addWidget(act)
        self.rbody = _FlowScroll()
        rl.addWidget(self.rbody, 1)
        self._right_stack.addWidget(self._right_main)

        # 角色详情视图
        self._right_detail = QWidget()
        dl = QVBoxLayout(self._right_detail)
        dl.setContentsMargins(0, 0, 0, 0)
        dl.setSpacing(0)
        dhead = QFrame()
        dhead.setObjectName("wbPaneHead")
        dhead.setFixedHeight(40)
        dhl = QHBoxLayout(dhead)
        dhl.setContentsMargins(12, 0, 12, 0)
        dhl.setSpacing(6)
        self.btn_detail_back = _btn("返回角色表", self._close_detail, "wbGhost", None, None, 15, 28)
        dhl.addWidget(self.btn_detail_back)
        self.lb_d_title = QLabel("角色详情")
        self.lb_d_title.setObjectName("wbPaneTitle")
        dhl.addWidget(self.lb_d_title, 1)
        self.btn_d_edit = _btn("编辑", self._edit_detail, "wbGhost", "edit", None, 14, 28)
        self.btn_d_del = _btn("删除", self._del_detail, "wbDanger", None, None, 15, 28)
        dhl.addWidget(self.btn_d_edit)
        dhl.addWidget(self.btn_d_del)
        dl.addWidget(dhead)
        self.dbody = _FlowScroll()
        dl.addWidget(self.dbody, 1)
        self._right_stack.addWidget(self._right_detail)
        self._detail_id = None
        self._detail_images = []

        lay.addWidget(sp, 1)
        self._auto_save_timer = QTimer(self)
        self._auto_save_timer.setSingleShot(True)
        self._auto_save_timer.timeout.connect(self.lb_saved.hide)
        self._form_card = self._build_form_card()

    def _build_form_card(self):
        """保存为角色的表单（只建一次，避免每次刷新丢输入）"""
        t = theme.current()
        form = QFrame()
        form.setObjectName("wbFormCard")
        form._wb_keep = True     # 持久表单：_FlowScroll.clear() 不能删它，只摘出重新挂回
        fl = QVBoxLayout(form)
        fl.setContentsMargins(14, 12, 14, 12)
        fl.setSpacing(8)
        self.lb_form_title = QLabel("编辑角色")
        self.lb_form_title.setObjectName("wbFormTitle")
        fl.addWidget(self.lb_form_title)
        tip = QLabel("点右上角「保存修改」弹窗确认名称和备注后才会写入")
        tip.setStyleSheet("color: %s; font-size: 11px;" % t["text_muted"])
        tip.setWordWrap(True)
        fl.addWidget(tip)

        btns = QHBoxLayout()
        btns.setSpacing(6)
        btns.addStretch(1)
        self.btn_cancel_edit = _btn("取消编辑", self._cancel_edit, "wbLinkBtn", None, None, 15, 30)
        self.btn_cancel_edit.hide()
        btns.addWidget(self.btn_cancel_edit)
        fl.addLayout(btns)
        self.btn_save = self.btn_head_save
        self.setAcceptDrops(True)
        return form

    # ---------- 数据 / 刷新 ----------
    def reload(self):
        self._building = True
        model = self.wb.current_model()
        cats = ps.list_categories()
        tags = ps.list_all_tags(ai_model=model)
        by_tag = {t["id"]: ps.list_prompts(t["id"]) for t in tags}
        cats_by_id = {c["id"]: c for c in cats}

        def cat_path(cid):
            parts, cur, guard = [], cid, 0
            while cur is not None and cur in cats_by_id and guard < 20:
                parts.insert(0, cats_by_id[cur]["name"])
                cur = cats_by_id[cur]["parent_id"]
                guard += 1
            return " / ".join(parts) if parts else "未分类"

        by_top = {}
        for t in tags:
            cid = t["category_id"]
            top = None
            if cid in cats_by_id:
                cur = cid
                while cats_by_id[cur]["parent_id"] is not None and cats_by_id[cur]["parent_id"] in cats_by_id:
                    cur = cats_by_id[cur]["parent_id"]
                top = cur
            by_top.setdefault(top, []).append(t)

        self._groups = []
        for top_id in sorted(by_top, key=lambda x: (x is None, x or 0)):
            top_name = cats_by_id[top_id]["name"] if top_id is not None else "未分类"
            entries = []
            for t in by_top[top_id]:
                entries.append((t, cat_path(t["category_id"]), by_tag.get(t["id"], [])))
            self._groups.append((top_name, entries))
        self._render_left()
        self._render_right()
        if self._right_stack.currentWidget() is self._right_detail:
            self._render_detail()
        self._building = False

    def on_model_changed(self, mid):
        self._picked = []
        self._role_id = None
        self._close_detail()
        self.reload()

    def on_theme(self):
        self.tree_dirty = True
        self.reload()

    def _on_search(self):
        if not self._building:
            self._render_left()

    # ---------- 左侧：标签 -> 提示词 ----------
    def _render_left(self, keep_scroll=None):
        self.body.clear()
        kw = self.ed_search.text().strip().lower()
        model = self.wb.current_model()
        shown = 0
        for top_name, entries in self._groups:
            cards = []
            for t, path, prompts in entries:
                if kw and kw not in t["name"].lower() and kw not in (t["note"] or "").lower():
                    if not any(kw in (p["text"] or "").lower() or kw in (p["name"] or "").lower() for p in prompts):
                        continue
                cards.append(self._tag_card(t, path, prompts))
                shown += 1
            if not cards:
                continue
            sec = QLabel("%s  (%d)" % (top_name, len(cards)))
            sec.setObjectName("wbSection")
            self.body.add(sec)
            for c in cards:
                self.body.add(c)
        self.lb_title.setText("%s · 选择区" % ps.model_label(model))
        self.lb_sub.setText("%d 个标签" % shown)
        if not shown:
            self._empty_to(self.body, "label_off", "没有可用的标签或提示词", "先到「提示词管理」给标签添加提示词")
        self.body.finish()
        if keep_scroll is not None:
            self._restore_scroll(self.body, keep_scroll)

    def _restore_scroll(self, flow, pos):
        """清空重建后恢复竖直滚动位置：布局还没算完时 max 是 0，要等几拍布局稳定后再设"""
        sb = flow.verticalScrollBar()
        if sb.maximum() > 0:
            sb.setValue(min(pos, sb.maximum()))
        for ms in (0, 30, 90, 180):
            QTimer.singleShot(ms, lambda p=pos: sb.setValue(min(p, max(sb.maximum(), 0))))

    def _tag_card(self, t, path, prompts):
        card = QFrame()
        card.setObjectName("wbPromptCard")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(12, 10, 12, 12)
        cl.setSpacing(8)
        top = QHBoxLayout()
        top.setSpacing(6)
        nm = QLabel(t["name"])
        nm.setStyleSheet("color: %s; font-size: 13px; font-weight: 600;" % theme.current()["text_strong"])
        top.addWidget(nm)
        if t["note"]:
            nt = _EllipsisLabel("· " + t["note"])
            nt.setStyleSheet("color: %s; font-size: 12px;" % theme.current()["text_muted"])
            top.addWidget(nt, 1)
        else:
            top.addStretch(1)
        pth = QLabel(path)
        pth.setStyleSheet("color: %s; font-size: 11px;" % theme.current()["text_dim"])
        top.addWidget(pth)
        cl.addLayout(top)

        if not prompts:
            msg = QLabel("该标签下暂无提示词")
            msg.setStyleSheet("color: %s; font-size: 12px;" % theme.current()["text_dim"])
            cl.addWidget(msg)
            return card

        wrap = QWidget()
        wrap.setObjectName("wbChipWrap")
        wl = QGridLayout(wrap)
        wl.setContentsMargins(0, 0, 0, 0)
        wl.setHorizontalSpacing(6)
        wl.setVerticalSpacing(6)
        col, row = 0, 0
        max_cols = 2
        wl.setColumnStretch(0, 1)
        wl.setColumnStretch(1, 1)
        for p in prompts:
            chosen = any(x["text"] == (p["text"] or "") and x["tag_name"] == t["name"] for x in self._picked)
            label = p["name"] or p["text"] or "（未命名）"
            short = label if len(label) <= 12 else label[:11] + "…"
            b = QPushButton(short)
            b.setObjectName("wbPhraseChip")
            b.setCheckable(True)
            b.setChecked(chosen)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setToolTip(label if short == label else "%s\n%s" % (label, p["text"] or ""))
            b.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            b.clicked.connect(lambda _c=False, tt=t, pp=p: self._toggle_pick(tt, pp))
            wl.addWidget(b, row, col)
            col += 1
            if col >= max_cols:
                col = 0
                row += 1
        cl.addWidget(wrap)
        return card

    def _toggle_pick(self, tag, prompt):
        text = prompt["text"] or ""
        idx = next((i for i, x in enumerate(self._picked)
                    if x["tag_name"] == tag["name"] and x["text"] == text), None)
        if idx is not None:
            self._picked.pop(idx)
        else:
            self._picked.append({
                "tag_name": tag["name"], "tag_id": tag["id"],
                "prompt_name": prompt["name"] or "",
                "text": text, "note": prompt["note"] or "",
            })
        pos = self.body.verticalScrollBar().value()
        self._render_left(keep_scroll=pos)
        self._render_right()

    def _clear_picked(self):
        if not self._picked:
            return
        self._picked = []
        self._render_left()
        self._render_right()

    # ---------- 右侧：拼装文本 + 保存 + 角色表 ----------
    def _render_right(self):
        if self._right_stack.currentWidget() is self._right_detail:
            self._render_detail()
            return
        self.rbody.clear()
        self.lb_r_title.setText("拼装清单")
        self.lb_r_count.setText("%d 项" % len(self._picked))

        if self._picked:
            card = QFrame()
            card.setObjectName("wbCard")
            cl = QVBoxLayout(card)
            cl.setContentsMargins(14, 12, 14, 12)
            cl.setSpacing(8)
            head = QHBoxLayout()
            head.setSpacing(6)
            cap = QLabel("拼装文本（保存的是当前这段内容，之后改提示词库不影响已存角色）")
            cap.setObjectName("wbFormCap")
            head.addWidget(cap, 1)
            head.addWidget(_btn("复制文本", self._copy_text, "wbCopy", "copy", None, 13, 24))
            cl.addLayout(head)
            for i, it in enumerate(self._picked):
                row = QFrame()
                row.setObjectName("wbListRow")
                rl = QHBoxLayout(row)
                rl.setContentsMargins(10, 6, 6, 6)
                rl.setSpacing(6)
                idx = QLabel(str(i + 1))
                idx.setFixedWidth(18)
                idx.setStyleSheet("color: %s; font-size: 11px;" % theme.current()["text_dim"])
                rl.addWidget(idx)
                tagn = QLabel(it["tag_name"])
                tagn.setObjectName("wbBadge")
                rl.addWidget(tagn)
                txt = _EllipsisLabel(it["text"] or it["prompt_name"] or "（空）")
                txt.setStyleSheet("color: %s; font-size: 12px;" % theme.current()["text"])
                txt.setToolTip(it["text"] or "")
                rl.addWidget(txt, 1)
                up = _btn("↑", lambda _c=False, j=i: self._move_pick(j, -1), "wbMini", None, None, 15, 22)
                down = _btn("↓", lambda _c=False, j=i: self._move_pick(j, 1), "wbMini", None, None, 15, 22)
                rm = _btn("×", lambda _c=False, j=i: self._remove_pick(j), "wbDanger", None, None, 15, 22)
                for b in (up, down, rm):
                    b.setFixedWidth(24)
                    rl.addWidget(b)
                cl.addWidget(row)
            self.rbody.add(card)
        else:
            box = QFrame()
            box.setObjectName("wbEmpty")
            bl = QVBoxLayout(box)
            bl.setContentsMargins(20, 24, 20, 24)
            bl.setSpacing(6)
            bl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            bl.addWidget(_icon_label("label_off", theme.current()["text_dim"], 28), 0, Qt.AlignmentFlag.AlignCenter)
            tl = QLabel("还没有选内容")
            tl.setObjectName("wbEmptyTitle")
            bl.addWidget(tl, 0, Qt.AlignmentFlag.AlignCenter)
            sl = _WrapLabel("从左边点提示词胶囊拼一个角色；也可以点下方已有角色来编辑")
            sl.setObjectName("wbEmptySub")
            sl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            bl.addWidget(sl, 0)
            self.rbody.add(box)
            tip2 = _WrapLabel("选好提示词后点上方「保存角色」，会弹窗填写名称和备注")
            tip2.setObjectName("wbEmptySub")
            tip2.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.rbody.add(tip2)

        # 编辑已有角色时显示“取消编辑”，提示当前正在改哪个角色
        editing = self._role_id is not None
        self.btn_head_save.setText("保存角色" if not editing else "保存修改")
        if editing:
            r = ps.get_role(self._role_id)
            self.btn_head_cancel.setVisible(True)
            self.btn_head_cancel.setToolTip("正在编辑：%s，点此取消" % (r["name"] if r else "角色"))
        else:
            self.btn_head_cancel.setVisible(False)

        # 角色表
        roles = ps.list_roles(ai_model=self.wb.current_model())
        sec_row = QHBoxLayout()
        sec_row.setContentsMargins(2, 4, 2, 0)
        sec = QLabel("角色表 (%d)" % len(roles))
        sec.setObjectName("wbSection")
        sec_row.addWidget(sec, 1)
        secw = QWidget()
        secw.setObjectName("wbPromptHead")
        secw.setLayout(sec_row)
        self.rbody.add(secw)
        if roles:
            for r in roles:
                self.rbody.add(self._role_row(r))
        else:
            tip = QLabel("还没有保存过角色，拼好提示词后点「保存为角色」")
            tip.setObjectName("wbEmptySub")
            self.rbody.add(tip)
        self.rbody.finish()

    def _role_row(self, r):
        box = QFrame()
        box.setObjectName("wbListRow")
        lay = QHBoxLayout(box)
        lay.setContentsMargins(10, 6, 8, 6)
        lay.setSpacing(8)
        # 封面缩略图
        th = QLabel()
        th.setFixedSize(self.THUMB, self.THUMB)
        th.setAlignment(Qt.AlignmentFlag.AlignCenter)
        th.setObjectName("wbThumb")
        pm = ps_role_pixmap(r.get("cover"), self.THUMB)
        if pm is not None:
            th.setPixmap(pm)
            th.setStyleSheet("background: %s; border: 1px solid %s; border-radius: 8px;" % (
                theme.current()["input_bg"], theme.current()["card_border"]))
        else:
            th.setPixmap(_icon_pix("sell", theme.current()["text_dim"], 26))
        lay.addWidget(th)
        col = QVBoxLayout()
        col.setSpacing(2)
        nm = QLabel(r["name"])
        nm.setStyleSheet("color: %s; font-size: 13px; font-weight: 600;" % theme.current()["text_strong"])
        col.addWidget(nm)
        meta = ["%d 条" % r["item_count"]]
        if r.get("image_count"):
            meta.append("%d 张图" % r["image_count"])
        if r.get("notes"):
            meta.append(r["notes"].strip().splitlines()[0][:18])
        sub = _EllipsisLabel(" · ".join(meta))
        sub.setStyleSheet("color: %s; font-size: 11px;" % theme.current()["text_muted"])
        col.addWidget(sub)
        lay.addLayout(col, 1)
        # 点卡片（缩略图 / 名字区域）进详情，按钮单独处理
        box.setCursor(Qt.CursorShape.PointingHandCursor)
        box.mousePressEvent = lambda e, rid=r["id"]: self._open_detail(rid)
        nm.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        sub.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        th.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        lay.addWidget(_btn("编辑", lambda _c=False, rid=r["id"]: self._load_role(rid), "wbMini", None, None, 15, 26))
        lay.addWidget(_btn("删除", lambda _c=False, rid=r["id"], rn=r["name"]: self._del_role(rid, rn),
                           "wbDanger", None, None, 15, 26))
        return box

    # ---------- 角色详情 ----------
    def _open_detail(self, rid):
        if ps.get_role(rid) is None:
            return
        # 详情只读展示库里的角色；表单里没保存的草稿/编辑态先放下，免得详情里的移除图片写到草稿上
        if self._role_id is not None:
            self._role_id = None
            self._picked = []
            self._images = []
            self.lb_saved.hide()
            self._render_left()
        self._detail_id = rid
        self._right_stack.setCurrentWidget(self._right_detail)
        self._render_detail()

    def _close_detail(self):
        self._detail_id = None
        self._right_stack.setCurrentWidget(self._right_main)
        self._render_right()

    def _render_detail(self):
        self.dbody.clear()
        t = theme.current()
        r = ps.get_role(self._detail_id) if self._detail_id is not None else None
        if r is None:
            self._close_detail()
            return
        self.lb_d_title.setText(r["name"])

        # 顶部信息
        top = QFrame()
        top.setObjectName("wbCard")
        tl = QVBoxLayout(top)
        tl.setContentsMargins(14, 12, 14, 12)
        tl.setSpacing(6)
        row = QHBoxLayout()
        row.setSpacing(6)
        nm = QLabel(r["name"])
        nm.setStyleSheet("color: %s; font-size: 15px; font-weight: 600;" % t["text_strong"])
        row.addWidget(nm)
        row.addStretch(1)
        model = r.get("ai_model") or ""
        if model:
            bd = QLabel(ps.model_label(model))
            bd.setObjectName("wbBadge")
            row.addWidget(bd)
        tl.addLayout(row)
        if r.get("notes"):
            nt = QLabel(r["notes"])
            nt.setWordWrap(True)
            nt.setStyleSheet("color: %s; font-size: 12px;" % t["text_muted"])
            tl.addWidget(nt)
        full_text = ps.join_role_text(r["items"])
        meta = QLabel("拼装文本：%s" % (full_text or "（空）"))
        meta.setWordWrap(True)
        meta.setObjectName("wbDetailText")
        tl.addWidget(meta)
        bar = QHBoxLayout()
        bar.setSpacing(6)
        bar.addWidget(QLabel("创建于 %s" % (r.get("created_at") or "")[:16]))
        bar.addStretch(1)
        bar.addWidget(_btn("复制文本", lambda _c=False, s=full_text: self._copy(s), "wbCopy", "copy", None, 13, 24))
        tl.addLayout(bar)
        self.dbody.add(top)

        # 参考图墙
        img_head = QHBoxLayout()
        img_head.setSpacing(6)
        ih = QLabel("参考图 (%d)" % len(r["images"]))
        ih.setObjectName("wbSection")
        img_head.addWidget(ih)
        img_head.addStretch(1)
        img_head.addWidget(_btn("添加图片", self._add_images, "wbInline", "add", None, 14, 26))
        if r["images"]:
            img_head.addWidget(_btn("全部移除", self._clear_images, "wbDanger", None, None, 14, 26))
        iw = QWidget()
        iw.setObjectName("wbPromptHead")
        iw.setLayout(img_head)
        self.dbody.add(iw)
        if r["images"]:
            gridw = QWidget()
            gridw.setObjectName("wbChipWrap")
            gl = QGridLayout(gridw)
            gl.setContentsMargins(0, 0, 0, 0)
            gl.setSpacing(10)
            cols = 3
            for i, im in enumerate(r["images"]):
                gl.addWidget(self._detail_image_tile(im), i // cols, i % cols)
                gl.setColumnStretch(i % cols, 1)
            self.dbody.add(gridw)
        else:
            tip = QLabel("还没有参考图，点「添加图片」或把图片拖到窗口里")
            tip.setObjectName("wbEmptySub")
            self.dbody.add(tip)

        # 标签取值
        sec = QLabel("拼装提示词 (%d)" % len(r["items"]))
        sec.setObjectName("wbSection")
        self.dbody.add(sec)
        for i, it in enumerate(r["items"]):
            rowf = QFrame()
            rowf.setObjectName("wbListRow")
            rl = QHBoxLayout(rowf)
            rl.setContentsMargins(10, 7, 10, 7)
            rl.setSpacing(8)
            idx = QLabel(str(i + 1))
            idx.setFixedWidth(18)
            idx.setStyleSheet("color: %s; font-size: 11px;" % t["text_dim"])
            rl.addWidget(idx)
            tagn = QLabel(it["tag_name"] or "—")
            tagn.setObjectName("wbBadge")
            rl.addWidget(tagn)
            tx = QLabel(it["text"] or it["prompt_name"] or "")
            tx.setWordWrap(True)
            tx.setStyleSheet("color: %s; font-size: 12px;" % t["text"])
            tx.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            rl.addWidget(tx, 1)
            self.dbody.add(rowf)
        self.dbody.finish()

    def _detail_image_tile(self, im):
        tile = QFrame()
        tile.setObjectName("wbImgTile")
        t = theme.current()
        tile.setStyleSheet("QFrame#wbImgTile { background: %s; border: 1px solid %s; border-radius: 10px; }"
                           % (t["input_bg"], t["card_border"]))
        tl = QVBoxLayout(tile)
        tl.setContentsMargins(4, 4, 4, 4)
        tl.setSpacing(4)
        pic = QLabel()
        pic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pic.setMinimumHeight(120)
        pic.setMaximumHeight(150)
        pm = ps_role_pixmap(im["file"], 220)
        if pm is not None:
            pic.setPixmap(pm.scaled(220, 140, Qt.AspectRatioMode.KeepAspectRatio,
                                    Qt.TransformationMode.SmoothTransformation))
            pic.setCursor(Qt.CursorShape.PointingHandCursor)
            pic.mousePressEvent = lambda e, f=im["file"], name=im["file"]: self._preview_image(f, name)
        else:
            pic.setText("图片缺失")
        tl.addWidget(pic, 1)
        row = QHBoxLayout()
        row.setContentsMargins(2, 0, 2, 2)
        row.setSpacing(4)
        cap = _EllipsisLabel(os.path.basename(im["file"]))
        cap.setObjectName("wbMuted")
        row.addWidget(cap, 1)
        row.addWidget(_btn("移除", lambda _c=False, f=im["file"]: self._remove_image(f), "wbDanger", None, None, 15, 22))
        tl.addLayout(row)
        return tile

    def _preview_image(self, file, name):
        path = os.path.join(ps.role_image_dir(), file)
        if not os.path.isfile(path):
            return
        self.wb.show_image_preview(path, name or file)

    def _edit_detail(self):
        if self._detail_id is not None:
            self._load_role(self._detail_id)
            self._close_detail()

    def _del_detail(self):
        if self._detail_id is None:
            return
        r = ps.get_role(self._detail_id)
        if r is None:
            self._close_detail()
            return
        if not _confirm(self, "删除角色", "删除角色「%s」？它的参考图和保存的提示词也会一起删掉。" % r["name"]):
            return
        ps.delete_role(self._detail_id)
        if self._role_id == self._detail_id:
            self._role_id = None
        self._detail_id = None
        self._right_stack.setCurrentWidget(self._right_main)
        self._flash("已删除角色")
        self._render_right()

    # ---------- 参考图（在角色详情里管理，直接落库） ----------
    def _detail_role(self):
        if self._detail_id is None:
            return None
        return ps.get_role(self._detail_id)

    def _render_images(self):
        """兼容旧入口：图片区只存在于详情视图"""
        if self._right_stack.currentWidget() is self._right_detail:
            self._render_detail()

    def _add_images(self, files=None):
        if files is None:
            files, _ = QFileDialog.getOpenFileNames(self, "选择角色参考图", "",
                                                    "图片 (*.png *.jpg *.jpeg *.webp *.bmp *.gif)")
        if files:
            self._import_images(files)

    def _import_images(self, files):
        """把图片复制进 role_images 目录：详情里直接挂到当前角色；主视图里作为待保存的新角色草稿图"""
        role = self._detail_role()
        added = 0
        for src in files:
            if not os.path.isfile(src):
                continue
            ext = os.path.splitext(src)[1].lower()
            if ext not in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"):
                continue
            try:
                name = "%s%s" % (uuid.uuid4().hex, ext)
                dst = os.path.join(ps.role_image_dir(), name)
                shutil.copyfile(src, dst)
            except OSError:
                continue
            if role is not None:
                ps.attach_role_image(role["id"], name, len(role["images"]))
            else:
                # 主视图（还没有角色）：先攒在 _images 里，保存为新角色时一起落库
                self._images.append({"file": name})
            added += 1
        if not added:
            return
        self._flash("已添加 %d 张参考图" % added)
        if self._right_stack.currentWidget() is self._right_detail:
            self._render_detail()
        else:
            self._render_right()

    def _remove_image_file_state(self, file):
        """从当前角色移除一张参考图（详情：直接写库；草稿：只改内存）"""
        role = self._detail_role()
        if role is not None:
            ps.remove_role_image(role["id"], file)
            self._flash("已移除图片")
            self._render_detail()
            return
        imgs = [im for im in self._images if im["file"] != file]
        if len(imgs) == len(self._images):
            return
        self._images = imgs
        try:
            os.remove(os.path.join(ps.role_image_dir(), file))
        except OSError:
            pass
        self._render_right()

    def _clear_images(self):
        role = self._detail_role()
        if role is None or not role["images"]:
            return
        if not _confirm(self, "移除参考图", "移除角色「%s」的全部参考图？" % role["name"]):
            return
        ps.clear_role_images(role["id"])
        self._flash("已移除全部参考图")
        self._render_detail()

    # 兼容旧调用名
    def _remove_image(self, file):
        self._remove_image_file_state(file)

    # 拖拽：图片拖进窗口直接当参考图
    def dragEnterEvent(self, e):
        md = e.mimeData()
        if md is not None and (md.hasUrls() or md.hasImage()):
            e.acceptProposedAction()
        else:
            super().dragEnterEvent(e)

    def dropEvent(self, e):
        if self._right_stack.currentWidget() is not self._right_detail:
            return
        md = e.mimeData()
        files = []
        if md.hasUrls():
            files = [u.toLocalFile() for u in md.urls() if u.isLocalFile()]
        if files:
            self._import_images(files)
        e.acceptProposedAction()

    # ---------- 角色 CRUD ----------
    def _start_new(self):
        self._role_id = None
        self._detail_id = None
        self._images = []
        self._picked = []
        self._right_stack.setCurrentWidget(self._right_main)
        self._render_left()
        self._render_right()

    def _load_role(self, rid):
        r = ps.get_role(rid)
        if r is None:
            return
        self._role_id = rid
        self._picked = []
        for it in r["items"]:
            self._picked.append({
                "tag_name": it["tag_name"] or "未知标签",
                "prompt_name": it["prompt_name"] or "",
                "text": it["text"] or "", "note": it["note"] or "",
            })
        self._images = [{"file": im["file"]} for im in r.get("images", [])]
        self._render_left()
        self._render_right()

    def _cancel_edit(self):
        self._role_id = None
        self._picked = []
        self._images = []
        self._render_left()
        self._render_right()

    def _notify_roles_changed(self):
        page = getattr(self.wb, "_pages", {}).get("roles")
        if page is not None and page is not self and hasattr(page, "_reload_list"):
            page._reload_list()
            page._render_detail()

    def _save_role(self):
        if not self._picked:
            self._toast("先从左边的标签里选一些提示词")
            return
        editing = self._role_id is not None
        cur = ps.get_role(self._role_id) if editing else None
        if editing and cur is None:
            self._role_id = None
            cur = None
            editing = False
        # 弹窗录入名称 / 备注，确定才保存
        d = _RoleSaveDialog(self, cur["name"] if cur else "", cur["notes"] if cur else "")
        if run_dialog(d) != QDialog.DialogCode.Accepted:
            return
        name = d.name()
        note = d.note()
        # 保存的是提示词文本快照（不存提示词 id）
        items = [{"tag_name": it["tag_name"], "prompt_name": it["prompt_name"],
                  "text": it["text"], "note": it["note"]} for it in self._picked]
        if editing:
            ps.update_role(self._role_id, name=name, base_desc="", notes=note, items=items)
            rid = self._role_id
            self._flash("已保存修改（%s，%d 条）" % (name, len(items)))
            self._render_right()
            self._notify_roles_changed()
        else:
            rid = ps.add_role(name, "", note,
                              ai_model=self.wb.current_model(), items=items,
                              images=[dict(im) for im in self._images])
            self._flash("已保存角色（%s，%d 条）" % (name, len(items)))
            # 新角色保存完直接进详情，接着往里加参考图
            self._role_id = None
            self._images = []
            self._picked = []
            self._render_left()
            self._open_detail(rid)
            self._notify_roles_changed()

    def _del_role(self, rid, name):
        if not _confirm(self, "删除角色", "删除角色「%s」？它的参考图和保存的提示词也会一起删掉。" % name):
            return
        ps.delete_role(rid)
        if self._role_id == rid:
            self._role_id = None
            self._images = []
        if self._detail_id == rid:
            self._detail_id = None
            self._right_stack.setCurrentWidget(self._right_main)
        self._flash("已删除角色")
        self._render_right()
        self._notify_roles_changed()

    def _move_pick(self, i, d):
        j = i + d
        if j < 0 or j >= len(self._picked):
            return
        self._picked[i], self._picked[j] = self._picked[j], self._picked[i]
        self._render_right()

    def _remove_pick(self, i):
        if 0 <= i < len(self._picked):
            self._picked.pop(i)
            pos = self.body.verticalScrollBar().value()
            self._render_left(keep_scroll=pos)
            self._render_right()

    def _pick_text(self):
        return ", ".join(x["text"] for x in self._picked if x.get("text"))

    def _copy_text(self):
        self._copy(self._pick_text())

    def _copy(self, text):
        if not text:
            return
        QApplication.clipboard().setText(text)
        self._flash("已复制到剪贴板")

    # ---------- 小工具 ----------
    def _toast(self, msg):
        self._flash(msg)

    def _flash(self, msg):
        self.lb_saved.setText(msg)
        self.lb_saved.show()
        self._auto_save_timer.start(1800)

    def _empty_to(self, flow, icon, title, sub):
        box = QFrame()
        box.setObjectName("wbEmpty")
        lay = QVBoxLayout(box)
        lay.setContentsMargins(20, 34, 20, 34)
        lay.setSpacing(6)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(_icon_label(icon, theme.current()["text_dim"], 32), 0, Qt.AlignmentFlag.AlignCenter)
        tl = QLabel(title)
        tl.setObjectName("wbEmptyTitle")
        lay.addWidget(tl, 0, Qt.AlignmentFlag.AlignCenter)
        sl = _WrapLabel(sub)
        sl.setObjectName("wbEmptySub")
        sl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(sl, 0)
        flow.add(box)


def ps_role_pixmap(file, size=64):
    """按库内文件名读角色参考图并生成缩略图 QPixmap（缺失返回 None）"""
    if not file:
        return None
    path = os.path.join(ps.role_image_dir(), os.path.basename(file))
    if not os.path.isfile(path):
        return None
    img = QImage(path)
    if img.isNull():
        return None
    pm = QPixmap.fromImage(img)
    return pm.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                     Qt.TransformationMode.SmoothTransformation)


class RolesPage(QWidget):
    """角色管理：左=角色列表（搜索 / 新建 / 编辑 / 删除），右=选中角色详情（信息、参考图、拼装提示词）"""

    THUMB = 48

    def __init__(self, wb):
        super().__init__()
        self.wb = wb
        self._rows = []
        self._cur_id = None
        self._image_paths = {}   # 详情图片原路径缓存 {file: path}
        self.setAcceptDrops(True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        tb = QFrame()
        tb.setObjectName("wbToolbar")
        tl = QHBoxLayout(tb)
        tl.setContentsMargins(16, 10, 16, 10)
        tl.setSpacing(10)
        self.tab_bar, self._tab_btns = _model_tabs(self, self.wb.set_model, self.wb.current_model())
        tl.addWidget(self.tab_bar)
        self.ed_search = SearchEdit("搜索角色名 / 备注…")
        self.ed_search.setFixedWidth(220)
        self.ed_search.textChanged.connect(self._on_search)
        tl.addWidget(self.ed_search)
        tl.addStretch(1)
        self.lb_saved = QLabel("")
        self.lb_saved.setObjectName("wbSaved")
        self.lb_saved.setFixedHeight(20)
        self.lb_saved.hide()
        tl.addWidget(self.lb_saved)
        self.btn_new = _btn("新建角色", self._new_role, "wbPrimary", "add", None, 16, 34)
        self.btn_new.setMinimumWidth(104)
        tl.addWidget(self.btn_new)
        lay.addWidget(tb)

        sp = QSplitter(Qt.Orientation.Horizontal)
        sp.setHandleWidth(12)
        sp.setChildrenCollapsible(False)
        sp.setStyleSheet("QSplitter { background: transparent; }"
                         "QSplitter::handle { background: transparent; }")

        # 左：角色列表
        self.left = _pane(self, "wbPane")
        ll = QVBoxLayout(self.left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(0)
        head = QFrame()
        head.setObjectName("wbPaneHead")
        head.setFixedHeight(40)
        hl = QHBoxLayout(head)
        hl.setContentsMargins(14, 0, 14, 0)
        hl.setSpacing(8)
        self.lb_l_title = QLabel("角色列表")
        self.lb_l_title.setObjectName("wbPaneTitle")
        hl.addWidget(self.lb_l_title)
        hl.addStretch(1)
        self.lb_l_count = QLabel("0 个")
        self.lb_l_count.setObjectName("wbPaneSub")
        hl.addWidget(self.lb_l_count)
        ll.addWidget(head)
        self.lbody = _FlowScroll()
        ll.addWidget(self.lbody, 1)
        sp.addWidget(self.left)

        sp.insertWidget(1, _SplitHandle())

        # 右：角色详情
        self.right = _pane(self, "wbPane")
        rl = QVBoxLayout(self.right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(0)
        dhead = QFrame()
        dhead.setObjectName("wbPaneHead")
        dhead.setFixedHeight(40)
        dhl = QHBoxLayout(dhead)
        dhl.setContentsMargins(14, 0, 12, 0)
        dhl.setSpacing(6)
        self.lb_r_title = QLabel("角色详情")
        self.lb_r_title.setObjectName("wbPaneTitle")
        dhl.addWidget(self.lb_r_title, 1)
        self.btn_edit = _btn("编辑角色", self._edit_role, "wbGhost", "edit", None, 14, 28)
        self.btn_del = _btn("删除", self._del_role, "wbDanger", None, None, 15, 28)
        dhl.addWidget(self.btn_edit)
        dhl.addWidget(self.btn_del)
        rl.addWidget(dhead)
        self.rbody = _FlowScroll()
        rl.addWidget(self.rbody, 1)
        sp.addWidget(self.right)
        sp.setSizes([400, 12, 560])
        lay.addWidget(sp, 1)

        self._flash_timer = QTimer(self)
        self._flash_timer.setSingleShot(True)
        self._flash_timer.timeout.connect(self.lb_saved.hide)
        self._refresh_toolbar_icons()

    def _refresh_toolbar_icons(self):
        t = theme.current()
        _icon_btn_set_style(self.btn_new, "add", t["on_accent"], 16)
        _icon_btn_set_style(self.btn_edit, "edit", t["accent_text"], 14)
        _icon_btn_set_style(self.btn_del, "delete", t["danger"], 14)

    def on_theme(self):
        self._refresh_toolbar_icons()
        self._reload_list()
        self._render_detail()

    def on_model_changed(self, mid):
        b = self._tab_btns.get(mid)
        if b is not None:
            b.setChecked(True)
        self._cur_id = None
        self._reload_list()
        self._render_detail()

    def reload(self):
        self._reload_list()
        self._render_detail()

    def _on_search(self):
        self._reload_list()

    def _flash(self, msg):
        self.lb_saved.setText(msg)
        self.lb_saved.show()
        self._flash_timer.start(1800)

    # ---------- 左侧列表 ----------
    def _reload_list(self):
        kw = self.ed_search.text().strip()
        # 角色管理不按顶部模型过滤：不同模型的角色都在这里统一管
        self._rows = ps.list_roles(ai_model=None, search=kw)
        self.lb_l_count.setText("%d 个" % len(self._rows))
        self.lbody.clear()
        if self._rows:
            for r in self._rows:
                self.lbody.add(self._role_card(r))
        else:
            tip = QLabel("还没有角色，点右上角「新建角色」或去「组装角色」拼一个")
            tip.setObjectName("wbEmptySub")
            tip.setWordWrap(True)
            self.lbody.add(tip)
        self.lbody.finish()

    def _role_card(self, r):
        t = theme.current()
        box = QFrame()
        box.setObjectName("wbRoleCard")
        box.setCursor(Qt.CursorShape.PointingHandCursor)
        box.setStyleSheet("QFrame#wbRoleCard { background: %s; border: 1px solid %s; border-radius: 10px; }"
                          "QFrame#wbRoleCard:hover { background: %s; }"
                          % (t["input_bg"] if r["id"] != self._cur_id else t["accent_soft"],
                             t["accent"] if r["id"] == self._cur_id else t["card_border"], t["row_hover"]))
        lay = QHBoxLayout(box)
        lay.setContentsMargins(10, 8, 8, 8)
        lay.setSpacing(10)
        th = QLabel()
        th.setFixedSize(self.THUMB, self.THUMB)
        th.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pm = ps_role_pixmap(r.get("cover"), self.THUMB)
        if pm is not None:
            th.setPixmap(pm)
            th.setStyleSheet("background: %s; border: 1px solid %s; border-radius: 8px;"
                             % (t["input_bg"], t["card_border"]))
        else:
            th.setPixmap(_icon_pix("sell", t["text_dim"], 24))
        th.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        lay.addWidget(th)
        col = QVBoxLayout()
        col.setSpacing(2)
        nm = QLabel(r["name"])
        nm.setStyleSheet("color: %s; font-size: 13px; font-weight: 600;" % t["text_strong"])
        nm.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        col.addWidget(nm)
        meta = ["%d 条" % r["item_count"]]
        if r.get("image_count"):
            meta.append("%d 张图" % r["image_count"])
        if r.get("notes"):
            meta.append(r["notes"].strip().splitlines()[0][:20])
        sub = _EllipsisLabel(" · ".join(meta))
        sub.setStyleSheet("color: %s; font-size: 11px;" % t["text_muted"])
        sub.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        col.addWidget(sub)
        lay.addLayout(col, 1)
        box.mousePressEvent = lambda e, rid=r["id"]: self._pick(rid)
        return box

    def _pick(self, rid):
        self._cur_id = rid
        self._reload_list()
        self._render_detail()

    # ---------- 右侧详情 ----------
    def _render_detail(self):
        self.rbody.clear()
        t = theme.current()
        r = ps.get_role(self._cur_id) if self._cur_id is not None else None
        if r is None:
            self._cur_id = None
            self.lb_r_title.setText("角色详情")
            self.btn_edit.setVisible(False)
            self.btn_del.setVisible(False)
            box = QFrame()
            box.setObjectName("wbEmpty")
            bl = QVBoxLayout(box)
            bl.setContentsMargins(20, 34, 20, 34)
            bl.setSpacing(6)
            bl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            bl.addWidget(_icon_label("folder", t["text_dim"], 30), 0, Qt.AlignmentFlag.AlignCenter)
            tl = QLabel("选择左侧的一个角色查看详情")
            tl.setObjectName("wbEmptyTitle")
            bl.addWidget(tl, 0, Qt.AlignmentFlag.AlignCenter)
            sl = QLabel("或者在「组装角色」拼出提示词后保存，角色会出现在这里统一管理")
            sl.setObjectName("wbEmptySub")
            sl.setWordWrap(True)
            sl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            bl.addWidget(sl, 0, Qt.AlignmentFlag.AlignCenter)
            self.rbody.add(box)
            self.rbody.finish()
            return
        self.btn_edit.setVisible(True)
        self.btn_del.setVisible(True)
        self.lb_r_title.setText(r["name"])
        self._image_paths = {}

        top = QFrame()
        top.setObjectName("wbCard")
        tl = QVBoxLayout(top)
        tl.setContentsMargins(14, 12, 14, 12)
        tl.setSpacing(6)
        row = QHBoxLayout()
        row.setSpacing(6)
        nm = QLabel(r["name"])
        nm.setStyleSheet("color: %s; font-size: 15px; font-weight: 600;" % t["text_strong"])
        row.addWidget(nm, 1)
        model = r.get("ai_model") or ""
        if model:
            bd = QLabel(ps.model_label(model))
            bd.setObjectName("wbBadge")
            row.addWidget(bd)
        tl.addLayout(row)
        if r.get("notes"):
            nt = QLabel(r["notes"])
            nt.setWordWrap(True)
            nt.setStyleSheet("color: %s; font-size: 12px;" % t["text_muted"])
            tl.addWidget(nt)
        full_text = ps.join_role_text(r["items"])
        meta = QLabel("拼装文本：%s" % (full_text or "（空）"))
        meta.setWordWrap(True)
        meta.setObjectName("wbDetailText")
        tl.addWidget(meta)
        bar = QHBoxLayout()
        bar.setSpacing(6)
        bar.addWidget(QLabel("创建于 %s" % (r.get("created_at") or "")[:16]))
        bar.addStretch(1)
        bar.addWidget(_btn("复制文本", lambda _c=False, s=full_text: self._copy(s), "wbCopy", "copy", None, 13, 24))
        tl.addLayout(bar)
        self.rbody.add(top)

        # 参考图墙
        img_head = QHBoxLayout()
        img_head.setSpacing(6)
        ih = QLabel("参考图 (%d)" % len(r["images"]))
        ih.setObjectName("wbSection")
        img_head.addWidget(ih)
        img_head.addStretch(1)
        img_head.addWidget(_btn("添加图片", self._add_images, "wbInline", "add", None, 14, 26))
        if r["images"]:
            img_head.addWidget(_btn("全部移除", self._clear_images, "wbDanger", None, None, 14, 26))
        iw = QWidget()
        iw.setObjectName("wbPromptHead")
        iw.setLayout(img_head)
        self.rbody.add(iw)
        if r["images"]:
            gridw = QWidget()
            gridw.setObjectName("wbChipWrap")
            gl = QGridLayout(gridw)
            gl.setContentsMargins(0, 0, 0, 0)
            gl.setSpacing(10)
            cols = 3
            for i, im in enumerate(r["images"]):
                gl.addWidget(self._image_tile(im), i // cols, i % cols)
                gl.setColumnStretch(i % cols, 1)
            self.rbody.add(gridw)
        else:
            tip = QLabel("还没有参考图，点「添加图片」或把图片拖进这个窗口")
            tip.setObjectName("wbEmptySub")
            self.rbody.add(tip)

        # 拼装提示词
        sec = QLabel("拼装提示词 (%d)" % len(r["items"]))
        sec.setObjectName("wbSection")
        self.rbody.add(sec)
        for i, it in enumerate(r["items"]):
            rowf = QFrame()
            rowf.setObjectName("wbListRow")
            rl = QHBoxLayout(rowf)
            rl.setContentsMargins(10, 7, 10, 7)
            rl.setSpacing(8)
            idx = QLabel(str(i + 1))
            idx.setFixedWidth(18)
            idx.setStyleSheet("color: %s; font-size: 11px;" % t["text_dim"])
            rl.addWidget(idx)
            tagn = QLabel(it["tag_name"] or "—")
            tagn.setObjectName("wbBadge")
            rl.addWidget(tagn)
            tx = QLabel(it["text"] or it["prompt_name"] or "")
            tx.setWordWrap(True)
            tx.setStyleSheet("color: %s; font-size: 12px;" % t["text"])
            tx.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            rl.addWidget(tx, 1)
            self.rbody.add(rowf)
        self.rbody.finish()

    def _image_tile(self, im):
        tile = QFrame()
        tile.setObjectName("wbImgTile")
        t = theme.current()
        tile.setStyleSheet("QFrame#wbImgTile { background: %s; border: 1px solid %s; border-radius: 10px; }"
                           % (t["input_bg"], t["card_border"]))
        tl = QVBoxLayout(tile)
        tl.setContentsMargins(4, 4, 4, 4)
        tl.setSpacing(4)
        pic = QLabel()
        pic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pic.setMinimumHeight(120)
        pic.setMaximumHeight(150)
        pm = ps_role_pixmap(im["file"], 220)
        if pm is not None:
            pic.setPixmap(pm.scaled(220, 140, Qt.AspectRatioMode.KeepAspectRatio,
                                    Qt.TransformationMode.SmoothTransformation))
            pic.setCursor(Qt.CursorShape.PointingHandCursor)
            pic.mousePressEvent = lambda e, f=im["file"]: self._preview_image(f)
        else:
            pic.setText("图片缺失")
        tl.addWidget(pic, 1)
        row = QHBoxLayout()
        row.setContentsMargins(2, 0, 2, 2)
        row.setSpacing(4)
        cap = _EllipsisLabel(os.path.basename(im["file"]))
        cap.setObjectName("wbMuted")
        row.addWidget(cap, 1)
        row.addWidget(_btn("移除", lambda _c=False, f=im["file"]: self._remove_image(f), "wbDanger", None, None, 15, 22))
        tl.addLayout(row)
        return tile

    def _preview_image(self, file):
        path = os.path.join(ps.role_image_dir(), file)
        if os.path.isfile(path):
            self.wb.show_image_preview(path, file)

    def _copy(self, text):
        if not text:
            return
        QApplication.clipboard().setText(text)
        self._flash("已复制到剪贴板")

    # ---------- 参考图 ----------
    def _add_images(self, files=None):
        if self._cur_id is None:
            return
        if files is None:
            files, _ = QFileDialog.getOpenFileNames(self, "选择角色参考图", "",
                                                    "图片 (*.png *.jpg *.jpeg *.webp *.bmp *.gif)")
        if files:
            self._import_images(files)

    def _import_images(self, files):
        role = ps.get_role(self._cur_id) if self._cur_id is not None else None
        if role is None:
            return
        added = 0
        for src in files:
            if not os.path.isfile(src):
                continue
            ext = os.path.splitext(src)[1].lower()
            if ext not in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"):
                continue
            try:
                name = "%s%s" % (uuid.uuid4().hex, ext)
                shutil.copyfile(src, os.path.join(ps.role_image_dir(), name))
            except OSError:
                continue
            ps.attach_role_image(role["id"], name, len(ps.get_role(role["id"])["images"]))
            added += 1
        if added:
            self._flash("已添加 %d 张参考图" % added)
            self._reload_list()
            self._render_detail()

    def _remove_image(self, file):
        if self._cur_id is None:
            return
        ps.remove_role_image(self._cur_id, file)
        self._flash("已移除图片")
        self._reload_list()
        self._render_detail()

    def _clear_images(self):
        role = ps.get_role(self._cur_id) if self._cur_id is not None else None
        if role is None or not role["images"]:
            return
        if not _confirm(self, "移除参考图", "移除角色「%s」的全部参考图？" % role["name"]):
            return
        ps.clear_role_images(role["id"])
        self._flash("已移除全部参考图")
        self._reload_list()
        self._render_detail()

    def dragEnterEvent(self, e):
        md = e.mimeData()
        if md is not None and md.hasUrls():
            e.acceptProposedAction()
        else:
            super().dragEnterEvent(e)

    def dropEvent(self, e):
        md = e.mimeData()
        files = [u.toLocalFile() for u in md.urls() if u.isLocalFile()] if md.hasUrls() else []
        if files and self._cur_id is not None:
            self._import_images(files)
        e.acceptProposedAction()

    # ---------- 新建 / 编辑 / 删除 ----------
    def _new_role(self):
        # 新建角色走组装页：拼提示词 + 命名 + 保存
        if hasattr(self.wb, "open_role_form"):
            self.wb.open_role_form(None)
        else:
            self.wb.show_page("assemble")

    def _edit_role(self):
        if self._cur_id is None:
            return
        if hasattr(self.wb, "open_role_form"):
            self.wb.open_role_form(self._cur_id)
        else:
            self.wb.show_page("assemble")

    def _del_role(self):
        if self._cur_id is None:
            return
        r = ps.get_role(self._cur_id)
        if r is None:
            self._render_detail()
            return
        if not _confirm(self, "删除角色", "删除角色「%s」？它的参考图和保存的提示词也会一起删掉。" % r["name"]):
            return
        ps.delete_role(self._cur_id)
        self._cur_id = None
        self._flash("已删除角色")
        self._reload_list()
        self._render_detail()


class IdeaPage(QWidget):
    """创意管理：左侧灵感列表（增删改 / 筛选 / 状态切换），右侧选中灵感的 AI 后续建议（预览不落库，确认可新建或续写大纲）"""

    def __init__(self, wb):
        super().__init__()
        self.wb = wb
        self._ideas = []
        self._idea_id = None
        self._suggestions = []
        self._pending_new_from_suggest = None
        self._busy = False
        self._sig = _Signal(self)
        self._sig.done.connect(self._on_ai_done)
        self._flash_timer = QTimer(self)
        self._flash_timer.setSingleShot(True)
        self._flash_timer.timeout.connect(lambda: self.lb_saved.hide())
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        tb = QFrame()
        tb.setObjectName("wbToolbar")
        tl = QHBoxLayout(tb)
        tl.setContentsMargins(16, 10, 16, 10)
        tl.setSpacing(10)
        self.lb_ai = QLabel("")
        self.lb_ai.setObjectName("wbMeta")
        self.lb_ai.setFixedHeight(22)
        tl.addWidget(self.lb_ai)
        tl.addStretch(1)
        self.lb_saved = QLabel("")
        self.lb_saved.setObjectName("wbSaved")
        self.lb_saved.setFixedHeight(20)
        self.lb_saved.hide()
        tl.addWidget(self.lb_saved)
        tl.addWidget(_btn("AI 模板设置", self._edit_templates, "wbGhost", "auto_awesome", None, 14, 32))
        lay.addWidget(tb)

        sp = QSplitter(Qt.Orientation.Horizontal)
        sp.setHandleWidth(12)
        sp.setChildrenCollapsible(False)
        sp.setStyleSheet("QSplitter { background: transparent; }"
                         "QSplitter::handle { background: transparent; }")

        # 左：灵感列表
        self.left = _pane(self, "wbPane")
        ll = QVBoxLayout(self.left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(0)
        lhead = QFrame()
        lhead.setObjectName("wbPaneHead")
        lhead.setFixedHeight(40)
        lhl = QHBoxLayout(lhead)
        lhl.setContentsMargins(14, 0, 10, 0)
        lhl.setSpacing(6)
        lt = QLabel("灵感")
        lt.setObjectName("wbPaneTitle")
        lhl.addWidget(lt)
        self.lb_l_count = QLabel("0 条")
        self.lb_l_count.setObjectName("wbPaneSub")
        lhl.addWidget(self.lb_l_count)
        lhl.addStretch(1)
        lhl.addWidget(_btn("新增灵感", self._new_idea, "wbPrimary", "add", None, 14, 28))
        ll.addWidget(lhead)
        frow = QHBoxLayout()
        frow.setContentsMargins(12, 8, 12, 6)
        frow.setSpacing(6)
        self.cb_filter = _Combo()
        self.cb_filter.setFixedHeight(30)
        self.cb_filter.addItem("全部状态", None)
        self.cb_filter.addItem("未用", "unused")
        self.cb_filter.addItem("已用", "used")
        self.cb_filter.currentIndexChanged.connect(self._on_filter)
        frow.addWidget(self.cb_filter)
        self.cb_tag = _Combo()
        self.cb_tag.setFixedHeight(30)
        self.cb_tag.addItem("全部标签", None)
        self.cb_tag.currentIndexChanged.connect(self._on_filter)
        frow.addWidget(self.cb_tag)
        self.ed_search = SearchEdit("搜索灵感…")
        self.ed_search.setFixedHeight(30)
        self.ed_search.textChanged.connect(self._on_filter)
        frow.addWidget(self.ed_search, 1)
        fw = QWidget()
        fw.setObjectName("wbPromptHead")
        fw.setLayout(frow)
        ll.addWidget(fw)
        self.lbody = _FlowScroll()
        ll.addWidget(self.lbody, 1)
        sp.addWidget(self.left)

        sp.insertWidget(1, _SplitHandle())

        # 右：AI 后续建议
        self.right = _pane(self, "wbPane")
        rl = QVBoxLayout(self.right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(0)
        rhead = QFrame()
        rhead.setObjectName("wbPaneHead")
        rhead.setFixedHeight(40)
        rhl = QHBoxLayout(rhead)
        rhl.setContentsMargins(14, 0, 10, 0)
        rhl.setSpacing(6)
        self.lb_r_title = QLabel("AI 后续建议")
        self.lb_r_title.setObjectName("wbPaneTitle")
        rhl.addWidget(self.lb_r_title, 1)
        self.btn_suggest = _btn("AI 生成建议", self._suggest_for_selected, "wbPrimary", "auto_awesome", None, 14, 28)
        self.btn_suggest.setMinimumWidth(112)
        rhl.addWidget(self.btn_suggest)
        rl.addWidget(rhead)
        # 大致方向输入：告诉 AI 想让建议往哪展开（可不填）
        self._dir_idea_id = None
        self._dir_box = QFrame()
        self._dir_box.setObjectName("wbChipBar")
        dl = QVBoxLayout(self._dir_box)
        dl.setContentsMargins(14, 8, 14, 4)
        dl.setSpacing(4)
        dcap = QLabel("大致方向（可选）：想给 AI 一点方向就写在这里，留空则自由发挥")
        dcap.setStyleSheet("color: %s; font-size: 11px; font-weight: 600;" % theme.current()["text_muted"])
        dl.addWidget(dcap)
        self.ed_direction = QPlainTextEdit()
        self.ed_direction.setPlaceholderText("例如：偏向悬疑反转；或：先写主角被迫隐藏身份…")
        self.ed_direction.setFixedHeight(60)
        dl.addWidget(self.ed_direction)
        self._dir_box.hide()
        rl.addWidget(self._dir_box)
        self.rbody = _FlowScroll()
        rl.addWidget(self.rbody, 1)
        sp.addWidget(self.right)
        sp.setSizes([560, 12, 480])
        lay.addWidget(sp, 1)

    # ---------- 公共 ----------
    def _ai_cfg(self):
        return getattr(self.wb.pet, "cfg", None) or {}

    def _flash(self, msg):
        self.lb_saved.setText(msg)
        self.lb_saved.show()
        self._flash_timer.start(2200)

    def _refresh_ai_label(self):
        st = prompt_ai.ai_state(self._ai_cfg())
        self.lb_ai.setText("AI：%s · %s" % (ai.provider_label(st["provider"]), st["model_label"])
                           if st["ready"] else "未配置 AI（到设置 → AI 填 Key）")

    def _edit_templates(self):
        d = _TemplateDialog(self.wb, self.wb)
        run_dialog(d)
        self._refresh_ai_label()

    def on_theme(self):
        self._refresh_ai_label()
        self._render_ideas()
        self._render_suggestions()

    def on_model_changed(self, mid):
        pass

    def reload(self):
        self._refresh_ai_label()
        self._refresh_tag_combo()
        self._render_ideas()
        self._render_suggestions()

    # ================= 左侧：灵感 =================
    def _refresh_tag_combo(self):
        cur = self.cb_tag.currentData()
        self.cb_tag.blockSignals(True)
        self.cb_tag.clear()
        self.cb_tag.addItem("全部标签", None)
        for tg in ps.idea_tags():
            self.cb_tag.addItem(tg, tg)
        i = self.cb_tag.findData(cur) if cur else 0
        self.cb_tag.setCurrentIndex(i if i >= 0 else 0)
        self.cb_tag.blockSignals(False)

    def _on_filter(self):
        self._render_ideas()

    def _render_ideas(self):
        status = self.cb_filter.currentData()
        tag = self.cb_tag.currentData()
        kw = self.ed_search.text().strip()
        self._ideas = ps.list_ideas(status=status, tag=tag, search=kw)
        self.lb_l_count.setText("%d 条" % len(self._ideas))
        if self._cur_idea() is None and self._ideas:
            self._idea_id = self._ideas[0]["id"]
        self.lbody.clear()
        if not self._ideas:
            box = QFrame()
            box.setObjectName("wbEmpty")
            bl = QVBoxLayout(box)
            bl.setContentsMargins(20, 28, 20, 28)
            bl.setSpacing(6)
            bl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            tl = QLabel("还没有灵感" if not (status or tag or kw) else "没有符合条件的灵感")
            tl.setObjectName("wbEmptyTitle")
            bl.addWidget(tl, 0, Qt.AlignmentFlag.AlignCenter)
            sl = QLabel("点右上角「新增灵感」记录一个想法，选中后让 AI 给出后续建议")
            sl.setObjectName("wbEmptySub")
            sl.setWordWrap(True)
            sl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            # 空状态卡片在窄容器里自动换行时高度不稳：显式放开垂直尺寸并按宽度算最小高度，避免第二行被裁
            sl.setMinimumHeight(40)
            sl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.MinimumExpanding)
            bl.addWidget(sl, 0)
            self.lbody.add(box)
        else:
            for r in self._ideas:
                self.lbody.add(self._idea_card(r))
        self.lbody.finish()

    def _cur_idea(self):
        if self._idea_id is None:
            return None
        for r in self._ideas:
            if r["id"] == self._idea_id:
                return r
        return None

    def _idea_card(self, r):
        t = theme.current()
        selected = r["id"] == self._idea_id
        card = QFrame()
        card.setObjectName("wbRoleCard")
        card.setCursor(Qt.CursorShape.PointingHandCursor)
        card.setStyleSheet(
            "QFrame#wbRoleCard { background: %s; border: 1px solid %s; border-radius: 10px; }"
            "QFrame#wbRoleCard:hover { background: %s; }"
            % (t["accent_soft"] if selected else t["input_bg"],
               t["accent"] if selected else t["card_border"], t["row_hover"]))
        cl = QVBoxLayout(card)
        cl.setContentsMargins(12, 10, 12, 10)
        cl.setSpacing(6)
        top = QHBoxLayout()
        top.setSpacing(6)
        liner = QLabel(r["one_liner"] or "（无一句话梗概）")
        liner.setStyleSheet("color: %s; font-size: 13px; font-weight: 600;" % t["text_strong"])
        liner.setWordWrap(True)
        liner.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        top.addWidget(liner, 1)
        used = r["status"] == "used"
        st = QLabel("已用" if used else "未用")
        st.setStyleSheet("background: %s; color: %s; border-radius: 5px; padding: 2px 6px; font-size: 11px;"
                         % (t["seg_bg"] if used else t["accent_soft"], t["text_muted"] if used else t["accent_text"]))
        top.addWidget(st, 0, Qt.AlignmentFlag.AlignTop)
        cl.addLayout(top)
        body = r["content"] or ""
        if body:
            tx = QLabel(body if len(body) <= 140 else body[:140] + "…")
            tx.setWordWrap(True)
            tx.setStyleSheet("color: %s; font-size: 12px;" % t["text"])
            cl.addWidget(tx)
        if r["tags"]:
            tags = [x.strip() for x in r["tags"].replace("，", ",").split(",") if x.strip()]
            tl = QHBoxLayout()
            tl.setSpacing(4)
            for tg in tags[:6]:
                lb = QLabel(tg)
                lb.setObjectName("wbBadge")
                tl.addWidget(lb)
            if len(tags) > 6:
                tl.addWidget(QLabel("…"))
            tl.addStretch(1)
            cl.addLayout(tl)
        row = QHBoxLayout()
        row.setSpacing(4)
        meta = QLabel((r["updated_at"] or "")[:16])
        meta.setStyleSheet("color: %s; font-size: 11px;" % t["text_dim"])
        meta.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        row.addWidget(meta)
        row.addStretch(1)
        for _w in (liner, tx if body else None, meta):
            if _w is not None:
                _w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        for lb in cl.findChildren(QLabel):
            lb.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        row.addWidget(_btn("标记已用" if not used else "标记未用",
                           lambda _c=False, rid=r["id"], u=used: self._toggle_idea_status(rid, not u),
                           "wbMini", None, None, 13, 24))
        row.addWidget(_btn("编辑", lambda _c=False, rid=r["id"]: self._edit_idea(rid), "wbMini", None, None, 13, 24))
        row.addWidget(_btn("删除", lambda _c=False, rid=r["id"], rn=r["one_liner"] or "灵感": self._del_idea(rid, rn),
                           "wbDanger", None, None, 13, 24))
        row.addWidget(_btn("AI 建议", lambda _c=False, rid=r["id"]: self._suggest_for(rid),
                           "wbEditChip", "auto_awesome", theme.current()["accent_text"], 13, 24))
        cl.addLayout(row)
        card.mousePressEvent = lambda e, rid=r["id"]: self._select_idea(rid)
        return card

    def _select_idea(self, idea_id):
        if self._idea_id != idea_id:
            self._idea_id = idea_id
            self._suggestions = []
            self._dir_idea_id = None
        self._render_ideas()
        self._render_suggestions()

    # ---------- 灵感 CRUD ----------
    def _idea_dialog(self, title, vals, ok_text="保存"):
        t = theme.current()
        d = _CenteredDialog(None, Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        d.setParent(self.window())
        d.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        d.setWindowTitle(title)
        d.setModal(True)
        wrap = QFrame()
        wrap.setObjectName("wbDlgPanel")
        _drop_shadow(wrap)
        outer = QVBoxLayout(d)
        outer.setContentsMargins(16, 16, 16, 20)
        outer.addWidget(wrap)
        lay = QVBoxLayout(wrap)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(10)
        head = QHBoxLayout()
        lb = QLabel(title)
        lb.setStyleSheet("color: %s; font-size: 15px; font-weight: 600;" % t["text_strong"])
        head.addWidget(lb)
        head.addStretch(1)
        close = QPushButton()
        close.setObjectName("wbClose")
        close.setFixedSize(28, 28)
        close.setCursor(Qt.CursorShape.PointingHandCursor)
        _icon_btn_set_style(close, "close", t["text"], 16)
        close.clicked.connect(d.reject)
        head.addWidget(close)
        lay.addLayout(head)
        cap = QLabel("一句话梗概（可选）")
        cap.setStyleSheet("color: %s; font-size: 12px; font-weight: 600;" % t["text_strong"])
        lay.addWidget(cap)
        ed_liner = QLineEdit(vals.get("one_liner", ""))
        ed_liner.setPlaceholderText("一句话说清这个点子")
        ed_liner.setFixedHeight(34)
        lay.addWidget(ed_liner)
        cap2 = QLabel('灵感正文 <span style="color:%s;">*</span>' % t["danger"])
        cap2.setStyleSheet("color: %s; font-size: 12px; font-weight: 600;" % t["text_strong"])
        lay.addWidget(cap2)
        ed_content = QPlainTextEdit(vals.get("content", ""))
        ed_content.setPlaceholderText("把灵感写下来：设定、场景、冲突、转折…")
        ed_content.setFixedHeight(140)
        lay.addWidget(ed_content)
        cap3 = QLabel("标签（逗号分隔）")
        cap3.setStyleSheet("color: %s; font-size: 12px; font-weight: 600;" % t["text_strong"])
        lay.addWidget(cap3)
        ed_tags = QLineEdit(vals.get("tags", ""))
        ed_tags.setPlaceholderText("如：都市, 悬疑, 校园")
        ed_tags.setFixedHeight(34)
        lay.addWidget(ed_tags)
        status_row = QHBoxLayout()
        status_row.setSpacing(8)
        status_row.addWidget(QLabel("状态："))
        cb_status = _Combo()
        cb_status.setFixedHeight(30)
        cb_status.addItem("未用", "unused")
        cb_status.addItem("已用", "used")
        cb_status.setCurrentIndex(1 if vals.get("status") == "used" else 0)
        status_row.addWidget(cb_status, 1)
        lay.addLayout(status_row)
        err = QLabel("")
        err.setStyleSheet("color: %s; font-size: 11px;" % t["danger"])
        lay.addWidget(err)
        row = QHBoxLayout()
        row.addStretch(1)
        cancel = QPushButton("取消")
        cancel.clicked.connect(d.reject)
        ok = QPushButton(ok_text)
        ok.setDefault(True)
        ok.clicked.connect(lambda: self._accept_idea_form(d, ed_content, err))
        row.addWidget(cancel)
        row.addWidget(ok)
        lay.addLayout(row)
        _style_dialog(d)
        d.setStyleSheet(d.styleSheet() + """
QPushButton#wbClose {{ background: transparent; border: none; border-radius: 7px; padding: 0; }}
QPushButton#wbClose:hover {{ background: %s; }}
QFrame#wbDlgPanel {{ background: %s; border: 1px solid %s; border-radius: 12px; }}
""" % (t["row_hover"], t["panel"], t["card_border"]))
        _sync_dialog_top(d, self.window())
        d._center_ref = self.window()
        d._manual_pos_on_show = False
        d._accept_fn = lambda: self._accept_idea_form(d, ed_content, err)
        d.resize(520, d.sizeHint().height())
        for _w in [wrap, lb, cap, cap2, cap3]:
            _w.mousePressEvent = lambda e, _d=d: _dlg_start_drag(_d, e)
            _w.mouseMoveEvent = lambda e, _d=d: _dlg_do_drag(_d, e)
            _w.mouseReleaseEvent = lambda e, _d=d: _dlg_end_drag(_d, e)
        ed_content.setFocus()
        return d, {"liner": ed_liner, "content": ed_content, "tags": ed_tags, "status": cb_status, "err": err}

    def _accept_idea_form(self, d, ed_content, err):
        if not ed_content.toPlainText().strip():
            err.setText("请先写灵感正文")
            ed_content.setFocus()
            return
        err.setText("")
        d.accept()

    def _new_idea(self):
        d, eds = self._idea_dialog("新增灵感", {"status": "unused"}, "保存")
        if run_dialog(d, self.window()) != QDialog.DialogCode.Accepted:
            return
        iid = ps.add_idea(content=eds["content"].toPlainText().strip(),
                          one_liner=eds["liner"].text().strip(),
                          tags=self._norm_tags(eds["tags"].text()),
                          status=eds["status"].currentData())
        self._idea_id = iid
        self._suggestions = []
        self._refresh_tag_combo()
        self._flash("已保存灵感")
        self._render_ideas()
        self._render_suggestions()

    def _edit_idea(self, idea_id):
        r = ps.get_idea(idea_id)
        if r is None:
            return
        d, eds = self._idea_dialog("编辑灵感", r, "保存修改")
        if run_dialog(d, self.window()) != QDialog.DialogCode.Accepted:
            return
        ps.update_idea(idea_id, content=eds["content"].toPlainText().strip(),
                       one_liner=eds["liner"].text().strip(),
                       tags=self._norm_tags(eds["tags"].text()),
                       status=eds["status"].currentData())
        self._refresh_tag_combo()
        self._flash("已保存修改")
        self._render_ideas()
        self._render_suggestions()

    def _norm_tags(self, s):
        return ",".join(x.strip() for x in (s or "").replace("，", ",").split(",") if x.strip())

    def _toggle_idea_status(self, idea_id, to_used):
        ps.set_idea_status(idea_id, "used" if to_used else "unused")
        self._flash("已标记为已用" if to_used else "已标记为未用")
        self._render_ideas()

    def _del_idea(self, idea_id, name):
        if not _confirm(self, "删除灵感", "删除灵感「%s」？" % (name or "未命名")):
            return
        ps.delete_idea(idea_id)
        if self._idea_id == idea_id:
            self._idea_id = None
            self._suggestions = []
        self._refresh_tag_combo()
        self._flash("已删除灵感")
        self._render_ideas()
        self._render_suggestions()

    # ================= 右侧：AI 建议 =================
    def _render_suggestions(self):
        self.rbody.clear()
        t = theme.current()
        idea = ps.get_idea(self._idea_id) if self._idea_id is not None else None
        self._dir_box.setVisible(idea is not None)
        if idea is None:
            self.lb_r_title.setText("AI 后续建议")
            self.btn_suggest.setEnabled(False)
            box = QFrame()
            box.setObjectName("wbEmpty")
            bl = QVBoxLayout(box)
            bl.setContentsMargins(20, 30, 20, 30)
            bl.setSpacing(6)
            bl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            tl = QLabel("先在左侧选中一条灵感")
            tl.setObjectName("wbEmptyTitle")
            bl.addWidget(tl, 0, Qt.AlignmentFlag.AlignCenter)
            sl = _WrapLabel("选中后点右上角「AI 生成建议」，AI 会给出几条后续发展建议")
            sl.setObjectName("wbEmptySub")
            sl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            bl.addWidget(sl, 0)
            self.rbody.add(box)
            self.rbody.finish()
            return
        self.btn_suggest.setEnabled(not self._busy)
        self.btn_suggest.setText("生成中…" if self._busy else "AI 生成建议")
        self.lb_r_title.setText("AI 后续建议 · %s" % (idea["one_liner"] or "灵感"))
        if getattr(self, "_dir_idea_id", None) != idea["id"]:
            # 换了一条灵感：方向框清空（方向不跨灵感复用）
            self._dir_idea_id = idea["id"]
            if getattr(self, "ed_direction", None) is not None:
                self.ed_direction.blockSignals(True)
                self.ed_direction.clear()
                self.ed_direction.blockSignals(False)
        src = QFrame()
        src.setObjectName("wbCard")
        sl = QVBoxLayout(src)
        sl.setContentsMargins(14, 10, 14, 10)
        sl.setSpacing(4)
        cap = QLabel("当前灵感（生成依据）")
        cap.setStyleSheet("color: %s; font-size: 11px; font-weight: 600;" % t["text_muted"])
        sl.addWidget(cap)
        cont = QLabel(idea["content"] or "（无正文）")
        cont.setWordWrap(True)
        cont.setStyleSheet("color: %s; font-size: 12px;" % t["text"])
        sl.addWidget(cont)
        self.rbody.add(src)
        if not self._suggestions:
            box = QFrame()
            box.setObjectName("wbEmpty")
            bl = QVBoxLayout(box)
            bl.setContentsMargins(20, 28, 20, 28)
            bl.setSpacing(6)
            bl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            tl = QLabel("还没有生成建议" if not self._busy else "AI 正在生成后续建议…")
            tl.setObjectName("wbEmptyTitle")
            bl.addWidget(tl, 0, Qt.AlignmentFlag.AlignCenter)
            sl2 = _WrapLabel("点右上角「AI 生成建议」，结果先在这里预览，确认后再新建或续写大纲")
            sl2.setObjectName("wbEmptySub")
            sl2.setAlignment(Qt.AlignmentFlag.AlignCenter)
            bl.addWidget(sl2, 0)
            self.rbody.add(box)
            self.rbody.finish()
            return
        sec = QLabel("建议列表（%d 条，先预览，确认后才会写入大纲）" % len(self._suggestions))
        sec.setObjectName("wbSection")
        self.rbody.add(sec)
        for i, s2 in enumerate(self._suggestions):
            self.rbody.add(self._suggestion_card(i, s2))
        self.rbody.finish()

    def _suggestion_card(self, i, s):
        t = theme.current()
        row = QFrame()
        row.setObjectName("wbListRow")
        rl = QHBoxLayout(row)
        rl.setContentsMargins(10, 8, 10, 8)
        rl.setSpacing(8)
        col = QVBoxLayout()
        col.setSpacing(2)
        ti = QLabel("%d. %s" % (i + 1, s.get("title") or "建议 %d" % (i + 1)))
        ti.setStyleSheet("color: %s; font-size: 13px; font-weight: 600;" % t["text_strong"])
        ti.setWordWrap(True)
        col.addWidget(ti)
        sm = QLabel(s.get("summary") or "")
        sm.setWordWrap(True)
        sm.setStyleSheet("color: %s; font-size: 12px;" % t["text"])
        col.addWidget(sm)
        ops = QHBoxLayout()
        ops.setSpacing(4)
        ops.addStretch(1)
        ops.addWidget(_btn("新建大纲", lambda _c=False, j=i: self._outline_from_suggestion(j), "wbMini", None, None, 12, 24))
        ops.addWidget(_btn("续写大纲", lambda _c=False, j=i: self._continue_pick_outline(j), "wbMini", None, None, 12, 24))
        col.addLayout(ops)
        rl.addLayout(col, 1)
        return row

    def _suggest_for_selected(self):
        if self._idea_id is None:
            self._flash("先在左侧选中一条灵感")
            return
        self._suggest_for(self._idea_id)

    def _suggest_for(self, idea_id):
        if self._busy:
            self._flash("AI 正在生成，请稍候…")
            return
        idea = ps.get_idea(idea_id)
        if idea is None:
            return
        st = prompt_ai.ai_state(self._ai_cfg())
        if not st["ready"]:
            _msg_box(self, "还没配置 AI", "请先在桌宠「设置 → AI」里填 API Key")
            return
        self._busy = True
        self._idea_id = idea_id
        self._suggestions = []
        self._dir_idea_id = idea_id
        direction = self.ed_direction.toPlainText().strip() if getattr(self, "ed_direction", None) is not None else ""
        self._flash("AI 正在生成后续建议…")
        self._render_ideas()
        self._render_suggestions()
        cfg = dict(self._ai_cfg())

        def worker():
            try:
                sug, model = prompt_ai.suggest_ideas(idea, cfg, direction=direction, role_id=None, template_id=None)
                self._sig.done.emit((True, ("suggest", sug, model, idea_id), None))
            except Exception as exc:
                self._sig.done.emit((False, None, str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def _on_ai_done(self, payload):
        ok, data, err = payload
        self._busy = False
        if not ok:
            self._flash("AI 生成失败：%s" % err)
            _msg_box(self, "AI 生成失败", err)
            self._render_suggestions()
            return
        if data[0] == "continue":
            _, title, body, model, outline_id, suggestion, idea_id, anchor = data
            self._show_continue_preview(outline_id, title, body, model, suggestion, idea_id, anchor)
            return
        if data[0] != "suggest":
            return
        _, sug, model, idea_id = data
        self._suggestions = sug
        self._idea_id = idea_id
        self._flash("已生成 %d 条建议（%s）" % (len(sug), model))
        self._render_ideas()
        self._render_suggestions()

    # ---------- 建议 → 新建 / 续写大纲（大纲在独立页面，完成后跳过去） ----------
    def _open_outline_page(self, outline_id=None, prefill=None):
        page = getattr(self.wb, "_pages", {}).get("outlines")
        self.wb.show_page("outlines")
        if page is not None:
            page.open_outline(outline_id, prefill=prefill)

    def _outline_from_suggestion(self, idx):
        if not (0 <= idx < len(self._suggestions)):
            return
        s = self._suggestions[idx]
        idea = ps.get_idea(self._idea_id) or {}
        self._pending_new_from_suggest = (self._idea_id, s)
        self._open_outline_page(None, prefill={
            "title": (idea.get("one_liner") or s.get("title") or "")[:50],
            "logline": s.get("summary") or "",
            "content": ""})

    def _continue_pick_outline(self, idx):
        if not (0 <= idx < len(self._suggestions)):
            return
        s = self._suggestions[idx]
        outlines = ps.list_outlines()
        if not outlines:
            if _confirm(self, "还没有大纲", "目前还没有大纲。要不要基于这条建议新建一个大纲？", ok_text="新建大纲"):
                self._outline_from_suggestion(idx)
            return
        t = theme.current()
        d = _CenteredDialog(None, Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        d.setParent(self.window())
        d.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        d.setWindowTitle("选择要续写的大纲")
        d.setModal(True)
        wrap = QFrame()
        wrap.setObjectName("wbDlgPanel")
        _drop_shadow(wrap)
        outer = QVBoxLayout(d)
        outer.setContentsMargins(16, 16, 16, 20)
        outer.addWidget(wrap)
        lay = QVBoxLayout(wrap)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(10)
        tl = QLabel("选择要续写的大纲")
        tl.setStyleSheet("color: %s; font-size: 15px; font-weight: 600;" % t["text_strong"])
        lay.addWidget(tl)
        tip = QLabel("基于建议「%s」：AI 会在所选大纲的基础上续写新节点，结果先预览，确认后才写入。"
                     % (s.get("title") or "建议"))
        tip.setWordWrap(True)
        tip.setStyleSheet("color: %s; font-size: 12px;" % t["text_muted"])
        lay.addWidget(tip)
        cb = _Combo()
        cb.setFixedHeight(34)
        for o in outlines:
            cb.addItem(o["title"] or "（未命名大纲）", o["id"])
        lay.addWidget(cb)
        dcap0 = QLabel("基于哪一章续写（不选则接在最后一章后面）")
        dcap0.setStyleSheet("color: %s; font-size: 12px; font-weight: 600;" % t["text_strong"])
        lay.addWidget(dcap0)
        cb_chap = _Combo()
        cb_chap.setFixedHeight(34)
        def _fill_chapters(oid):
            cb_chap.clear()
            chs = ps.list_chapters(oid) if oid else []
            if not chs:
                cb_chap.addItem("（还没有章节，直接写第一章）", None)
            else:
                for i, c in enumerate(chs):
                    cb_chap.addItem("基于：第 %d 章 · %s（续写它之后的一章）" % (i + 1, c["title"] or "未命名"), c["id"])
                cb_chap.setCurrentIndex(0)
        _fill_chapters(cb.currentData())
        cb.currentIndexChanged.connect(lambda _i: _fill_chapters(cb.currentData()))
        lay.addWidget(cb_chap)
        dcap = QLabel("续写方向（可选，告诉 AI 大致想往哪发展）")
        dcap.setStyleSheet("color: %s; font-size: 12px; font-weight: 600;" % t["text_strong"])
        lay.addWidget(dcap)
        ed_dir = QPlainTextEdit()
        ed_dir.setPlaceholderText("例如：先写反派登场施压，主角被迫隐瞒身份，结尾留一个反转钩子…")
        ed_dir.setFixedHeight(88)
        lay.addWidget(ed_dir)
        row = QHBoxLayout()
        row.addStretch(1)
        c = QPushButton("取消")
        c.clicked.connect(d.reject)
        ok = QPushButton("开始续写")
        ok.setDefault(True)
        ok.clicked.connect(d.accept)
        row.addWidget(c)
        row.addWidget(ok)
        lay.addLayout(row)
        _style_dialog(d)
        d.setStyleSheet(d.styleSheet() + "QFrame#wbDlgPanel { background: %s; border: 1px solid %s; border-radius: 12px; }"
                        % (t["panel"], t["card_border"]))
        _sync_dialog_top(d, self.window())
        d.resize(500, d.sizeHint().height())
        if run_dialog(d, self.window()) != QDialog.DialogCode.Accepted:
            return
        oid = cb.currentData()
        if oid is None:
            return
        anchor = cb_chap.currentData()
        direction = ed_dir.toPlainText().strip()
        self._do_continue(oid, s, direction=direction, anchor_chapter_id=anchor)

    def _do_continue(self, outline_id, suggestion, direction="", anchor_chapter_id=None):
        outline = ps.get_outline(outline_id)
        if outline is None:
            return
        st = prompt_ai.ai_state(self._ai_cfg())
        if not st["ready"]:
            _msg_box(self, "还没配置 AI", "请先在桌宠「设置 → AI」里填 API Key")
            return
        self._busy = True
        self._flash("AI 正在续写下一章…")
        cfg = dict(self._ai_cfg())
        self._cont_idea_id = self._idea_id

        def worker():
            try:
                title, body, model = prompt_ai.continue_outline(outline, suggestion, cfg, direction=direction,
                                                                after_chapter_id=anchor_chapter_id, role_id=None, template_id=None)
                self._sig.done.emit((True, ("continue", title, body, model, outline_id, suggestion, self._cont_idea_id, anchor_chapter_id), ""))
            except Exception as exc:
                self._sig.done.emit((False, None, str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def _show_continue_preview(self, outline_id, title, body, model, suggestion, idea_id=None, anchor=None):
        outline = ps.get_outline(outline_id)
        if outline is None:
            return
        t = theme.current()
        chapters = ps.list_chapters(outline_id)
        n = len(chapters) + 1
        for i, c in enumerate(chapters):
            if c["id"] == anchor:
                n = i + 2
                break
        if n > len(chapters) + 1:
            n = len(chapters) + 1
        d = _CenteredDialog(None, Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        d.setParent(self.window())
        d.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        d.setWindowTitle("下一章预览")
        d.setModal(True)
        wrap = QFrame()
        wrap.setObjectName("wbDlgPanel")
        _drop_shadow(wrap)
        outer = QVBoxLayout(d)
        outer.setContentsMargins(16, 16, 16, 20)
        outer.addWidget(wrap)
        lay = QVBoxLayout(wrap)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(10)
        tl = QLabel("下一章预览 · %s" % (outline["title"] or "未命名大纲"))
        tl.setStyleSheet("color: %s; font-size: 15px; font-weight: 600;" % t["text_strong"])
        lay.addWidget(tl)
        tip_txt = "AI（%s）%s续写了第 %d 章，确认后才会加入大纲，不会覆盖已有章节。" % (
            model, ("基于建议「%s」" % (suggestion.get("title") or "建议")) if suggestion else "", n)
        tip = _WrapLabel(tip_txt)
        tip.setObjectName("wbEmptySub")
        lay.addWidget(tip)
        cap = QLabel("章节标题（可改）")
        cap.setStyleSheet("color: %s; font-size: 12px; font-weight: 600;" % t["text_strong"])
        lay.addWidget(cap)
        ed_title = QLineEdit(title)
        ed_title.setFixedHeight(34)
        lay.addWidget(ed_title)
        cap2 = QLabel("本章内容（可改）")
        cap2.setStyleSheet("color: %s; font-size: 12px; font-weight: 600;" % t["text_strong"])
        lay.addWidget(cap2)
        ed = QPlainTextEdit(body)
        ed.setFixedHeight(280)
        lay.addWidget(ed)
        row = QHBoxLayout()
        row.addStretch(1)
        c = QPushButton("取消")
        c.clicked.connect(d.reject)
        ok = QPushButton("确认加入")
        ok.setDefault(True)
        ok.clicked.connect(d.accept)
        row.addWidget(c)
        row.addWidget(ok)
        lay.addLayout(row)
        _style_dialog(d)
        d.setStyleSheet(d.styleSheet() + "QFrame#wbDlgPanel { background: %s; border: 1px solid %s; border-radius: 12px; }"
                        % (t["panel"], t["card_border"]))
        _sync_dialog_top(d, self.window())
        d._center_ref = self.window()
        d.resize(660, d.sizeHint().height())
        if run_dialog(d, self.window()) != QDialog.DialogCode.Accepted:
            self._flash("已取消续写")
            return
        new_title = ed_title.text().strip() or title
        new_body = ed.toPlainText().strip()
        if not new_body:
            self._flash("续写内容为空，未写入")
            return
        ps.add_chapter(outline_id, title=new_title, content=new_body, created_by="ai", after_chapter_id=anchor)
        if idea_id is not None:
            ps.set_idea_status(idea_id, "used")
            self._idea_id = idea_id
        self._suggestions = []
        self._render_ideas()
        self._render_suggestions()
        self._flash("已加入新章节：%s" % new_title)
        self._open_outline_page(outline_id)


class OutlinePage(QWidget):
    """大纲管理：左侧大纲列表，右侧大纲编辑 + 章节列表（每章标题/内容可编辑，可基于某章让 AI 续写下一章并指明方向）"""

    def __init__(self, wb):
        super().__init__()
        self.wb = wb
        self._outlines = []
        self._outline_id = None
        self._ed_stash = None
        self._chapters = []        # 当前大纲的章节
        self._chap_forms = {}      # 章节编辑弹窗返回值
        self._curl_chapter_id = None
        self._sig = _Signal(self)
        self._sig.done.connect(self._on_continue_done)
        self._flash_timer = QTimer(self)
        self._flash_timer.setSingleShot(True)
        self._flash_timer.timeout.connect(lambda: self.lb_saved.hide())
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        tb = QFrame()
        tb.setObjectName("wbToolbar")
        tl = QHBoxLayout(tb)
        tl.setContentsMargins(16, 10, 16, 10)
        tl.setSpacing(10)
        self.lb_ai = QLabel("")
        self.lb_ai.setObjectName("wbMeta")
        self.lb_ai.setFixedHeight(22)
        tl.addWidget(self.lb_ai)
        tl.addStretch(1)
        self.lb_saved = QLabel("")
        self.lb_saved.setObjectName("wbSaved")
        self.lb_saved.setFixedHeight(20)
        self.lb_saved.hide()
        tl.addWidget(self.lb_saved)
        self.btn_new = _btn("新建大纲", self._new_outline, "wbPrimary", "add", None, 15, 32)
        self.btn_new.setMinimumWidth(100)
        tl.addWidget(self.btn_new)
        lay.addWidget(tb)

        sp = QSplitter(Qt.Orientation.Horizontal)
        sp.setHandleWidth(12)
        sp.setChildrenCollapsible(False)
        sp.setStyleSheet("QSplitter { background: transparent; }"
                         "QSplitter::handle { background: transparent; }")

        # 左：大纲列表
        self.left = _pane(self, "wbPane")
        ll = QVBoxLayout(self.left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(0)
        lhead = QFrame()
        lhead.setObjectName("wbPaneHead")
        lhead.setFixedHeight(40)
        lhl = QHBoxLayout(lhead)
        lhl.setContentsMargins(14, 0, 10, 0)
        lhl.setSpacing(6)
        lt = QLabel("大纲")
        lt.setObjectName("wbPaneTitle")
        lhl.addWidget(lt)
        self.lb_l_count = QLabel("0 个")
        self.lb_l_count.setObjectName("wbPaneSub")
        lhl.addWidget(self.lb_l_count)
        lhl.addStretch(1)
        self.ed_search = SearchEdit("搜索大纲…")
        self.ed_search.setFixedWidth(140)
        self.ed_search.setFixedHeight(28)
        self.ed_search.textChanged.connect(self._on_search)
        lhl.addWidget(self.ed_search)
        ll.addWidget(lhead)
        self.lbody = _FlowScroll()
        ll.addWidget(self.lbody, 1)
        sp.addWidget(self.left)

        sp.insertWidget(1, _SplitHandle())

        # 右：大纲编辑 + 章节
        self.right = _pane(self, "wbPane")
        rl = QVBoxLayout(self.right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(0)
        rhead = QFrame()
        rhead.setObjectName("wbPaneHead")
        rhead.setFixedHeight(40)
        rhl = QHBoxLayout(rhead)
        rhl.setContentsMargins(14, 0, 10, 0)
        rhl.setSpacing(6)
        self.lb_r_title = QLabel("编辑大纲")
        self.lb_r_title.setObjectName("wbPaneTitle")
        rhl.addWidget(self.lb_r_title, 1)
        self.btn_del = _btn("删除", self._del_outline, "wbDanger", None, None, 14, 28)
        rhl.addWidget(self.btn_del)
        rl.addWidget(rhead)
        self.rbody = _FlowScroll()
        rl.addWidget(self.rbody, 1)
        sp.addWidget(self.right)
        sp.setSizes([400, 12, 640])
        lay.addWidget(sp, 1)
        self._build_editor()
        self._set_editing(False)

    def _ai_cfg(self):
        return getattr(self.wb.pet, "cfg", None) or {}

    def _flash(self, msg):
        self.lb_saved.setText(msg)
        self.lb_saved.show()
        self._flash_timer.start(2400)

    def _refresh_ai_label(self):
        st = prompt_ai.ai_state(self._ai_cfg())
        self.lb_ai.setText("AI：%s · %s" % (ai.provider_label(st["provider"]), st["model_label"])
                           if st["ready"] else "未配置 AI（到设置 → AI 填 Key）")

    def on_theme(self):
        self._stash_editor()
        self._refresh_ai_label()
        self._render_list()
        if self._outline_id is not None:
            self._restore_editor(self._outline_id)
            self._render_chapters(keep_chap=None)

    def on_model_changed(self, mid):
        pass

    def reload(self):
        self._stash_editor()
        self._refresh_ai_label()
        self._render_list()
        if self._outline_id is not None:
            self._restore_editor(self._outline_id)

    # ---------- 编辑区暂存 ----------
    def _stash_editor(self):
        if hasattr(self, "ed_title"):
            self._ed_stash = {"title": self.ed_title.text(), "logline": self.ed_logline.text(),
                              "content": self.ed_content.toPlainText()}

    def _restore_editor(self, outline_id, prefill=None):
        st = self._ed_stash
        self._ed_stash = None
        if st is not None:
            self.ed_title.setText(st["title"]); self.ed_logline.setText(st["logline"])
            self.ed_content.setPlainText(st["content"])
            return
        if outline_id is not None:
            o = ps.get_outline(outline_id)
            if o is not None:
                self.ed_title.setText(o["title"] or "")
                self.ed_logline.setText(o["logline"] or "")
                self.ed_content.setPlainText(o["content"] or "")
        elif prefill:
            self.ed_title.setText(prefill.get("title") or "")
            self.ed_logline.setText(prefill.get("logline") or "")
            self.ed_content.setPlainText(prefill.get("content") or "")
        else:
            self.ed_title.clear(); self.ed_logline.clear(); self.ed_content.clear()

    def _build_editor(self):
        c1 = QLabel("故事标题")
        c1.setObjectName("wbFormCap")
        self.rbody.add(c1)
        self.ed_title = QLineEdit()
        self.ed_title.setPlaceholderText("大纲标题")
        self.ed_title.setFixedHeight(34)
        self.rbody.add(self.ed_title)
        c2 = QLabel("一句话故事")
        c2.setObjectName("wbFormCap")
        self.rbody.add(c2)
        self.ed_logline = QLineEdit()
        self.ed_logline.setPlaceholderText("用一句话概括这个故事")
        self.ed_logline.setFixedHeight(34)
        self.rbody.add(self.ed_logline)
        c3 = QLabel("整篇设定 / 备注（可选；正文按章节在下方单独管理）")
        c3.setObjectName("wbFormCap")
        self.rbody.add(c3)
        self.ed_content = QPlainTextEdit()
        self.ed_content.setPlaceholderText("世界观、主线备注、整篇设定…")
        self.ed_content.setFixedHeight(70)
        self.rbody.add(self.ed_content)
        row = QHBoxLayout()
        row.setSpacing(6)
        row.addStretch(1)
        self.btn_cancel = _btn("清空/取消", self._new_outline, "wbLinkBtn", None, None, 14, 30)
        row.addWidget(self.btn_cancel)
        self.btn_save = _btn("新建大纲", self._save_outline_clicked, "wbPrimary", "save", None, 15, 32)
        self.btn_save.setMinimumWidth(104)
        row.addWidget(self.btn_save)
        hw = QWidget()
        hw.setObjectName("wbPromptHead")
        hw.setLayout(row)
        self.rbody.add(hw)
        # 章节区（仅编辑态显示）
        self._chap_head = QWidget()
        self._chap_head.setObjectName("wbPromptHead")
        chl = QHBoxLayout(self._chap_head)
        chl.setContentsMargins(0, 12, 0, 0)
        chl.setSpacing(8)
        self.lb_chap_title = QLabel("章节 (0)")
        self.lb_chap_title.setObjectName("wbSection")
        chl.addWidget(self.lb_chap_title)
        chl.addStretch(1)
        chl.addWidget(_btn("新增章节", self._add_chapter, "wbInline", "add", None, 14, 28))
        self.rbody.add(self._chap_head)
        self._chap_holder = _FlowScroll()
        self._chap_holder.setMinimumHeight(120)
        self._chap_holder.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.rbody.add(self._chap_holder, 1)
        self.rbody.finish()

    def _render_chapters(self, keep_chap=None):
        self._chap_holder.clear()
        if self._outline_id is None:
            return
        self._chapters = ps.list_chapters(self._outline_id)
        self.lb_chap_title.setText("章节 (%d)" % len(self._chapters))
        if not self._chapters:
            box = QFrame()
            box.setObjectName("wbEmpty")
            bl = QVBoxLayout(box)
            bl.setContentsMargins(16, 18, 16, 18)
            bl.setSpacing(4)
            tl = QLabel("还没有章节")
            tl.setObjectName("wbEmptyTitle")
            bl.addWidget(tl, 0, Qt.AlignmentFlag.AlignCenter)
            sl = _WrapLabel("点「新增章节」手写，或基于某章让 AI 续写下一章")
            sl.setObjectName("wbEmptySub")
            sl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            bl.addWidget(sl, 0)
            self._chap_holder.add(box)
        else:
            for i, c in enumerate(self._chapters):
                self._chap_holder.add(self._chapter_card(i, c))
        self._chap_holder.finish()

    def _chapter_card(self, i, c):
        t = theme.current()
        sel = c["id"] == self._curl_chapter_id
        card = QFrame()
        card.setObjectName("wbRoleCard")
        card.setStyleSheet(
            "QFrame#wbRoleCard { background: %s; border: 1px solid %s; border-radius: 10px; }"
            % (t["accent_soft"] if sel else t["input_bg"], t["accent"] if sel else t["card_border"]))
        cl = QVBoxLayout(card)
        cl.setContentsMargins(12, 9, 10, 9)
        cl.setSpacing(4)
        top = QHBoxLayout()
        top.setSpacing(6)
        nm = QLabel("第 %d 章 · %s" % (i + 1, c["title"] or "未命名"))
        nm.setStyleSheet("color: %s; font-size: 13px; font-weight: 600;" % t["text_strong"])
        nm.setWordWrap(True)
        top.addWidget(nm, 1)
        if c.get("created_by") == "ai":
            bd = QLabel("AI")
            bd.setObjectName("wbBadge")
            top.addWidget(bd)
        cl.addLayout(top)
        body = (c.get("content") or "").strip()
        if body:
            tx = QLabel(body if len(body) <= 120 else body[:120] + "…")
            tx.setWordWrap(True)
            tx.setStyleSheet("color: %s; font-size: 12px;" % t["text"])
            cl.addWidget(tx)
        ops = QHBoxLayout()
        ops.setSpacing(4)
        ops.addWidget(_btn("编辑", lambda _c=False, cid=c["id"]: self._edit_chapter(cid), "wbMini", None, None, 12, 24))
        ops.addWidget(_btn("续写下一章", lambda _c=False, cid=c["id"]: self._continue_after(cid),
                           "wbEditChip", "auto_awesome", t["accent_text"], 12, 24))
        ops.addStretch(1)
        ops.addWidget(_btn("删除", lambda _c=False, cid=c["id"], tt=c["title"]: self._del_chapter(cid, tt),
                           "wbDanger", None, None, 12, 24))
        cl.addLayout(ops)
        return card

    def _set_editing(self, on):
        self.btn_del.setVisible(on)
        self.btn_cancel.setVisible(on)
        self.btn_save.setText("保存修改" if on else "新建大纲")
        self.lb_r_title.setText("编辑大纲" if on else "新建大纲")
        self._chap_head.setVisible(on)
        self._chap_holder.setVisible(on)

    # ---------- 列表 ----------
    def _on_search(self):
        self._render_list()

    def _render_list(self):
        kw = self.ed_search.text().strip()
        self._outlines = ps.list_outlines(search=kw)
        self.lb_l_count.setText("%d 个" % len(self._outlines))
        self.lbody.clear()
        if not self._outlines:
            box = QFrame()
            box.setObjectName("wbEmpty")
            bl = QVBoxLayout(box)
            bl.setContentsMargins(20, 26, 20, 26)
            bl.setSpacing(6)
            bl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            tl = QLabel("还没有大纲" if not kw else "没有符合条件的大纲")
            tl.setObjectName("wbEmptyTitle")
            bl.addWidget(tl, 0, Qt.AlignmentFlag.AlignCenter)
            sl = _WrapLabel("点右上角「新建大纲」手写，或在「创意管理」里让 AI 给建议后基于建议新建")
            sl.setObjectName("wbEmptySub")
            sl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            bl.addWidget(sl, 0)
            self.lbody.add(box)
        else:
            for o in self._outlines:
                self.lbody.add(self._outline_card(o))
        self.lbody.finish()

    def _outline_card(self, o):
        t = theme.current()
        selected = o["id"] == self._outline_id
        card = QFrame()
        card.setObjectName("wbRoleCard")
        card.setCursor(Qt.CursorShape.PointingHandCursor)
        card.setStyleSheet(
            "QFrame#wbRoleCard { background: %s; border: 1px solid %s; border-radius: 10px; }"
            "QFrame#wbRoleCard:hover { background: %s; }"
            % (t["accent_soft"] if selected else t["input_bg"],
               t["accent"] if selected else t["card_border"], t["row_hover"]))
        cl = QVBoxLayout(card)
        cl.setContentsMargins(12, 9, 10, 9)
        cl.setSpacing(3)
        top = QHBoxLayout()
        top.setSpacing(8)
        ti = QLabel(o["title"] or "（未命名大纲）")
        ti.setStyleSheet("color: %s; font-size: 13px; font-weight: 600;" % t["text_strong"])
        top.addWidget(ti, 1)
        up = QLabel((o["updated_at"] or "")[:16])
        up.setStyleSheet("color: %s; font-size: 11px;" % t["text_dim"])
        top.addWidget(up)
        cl.addLayout(top)
        if o["logline"]:
            lg = QLabel(o["logline"])
            lg.setWordWrap(True)
            lg.setStyleSheet("color: %s; font-size: 12px;" % t["text_muted"])
            cl.addWidget(lg)
        row = QHBoxLayout()
        row.setSpacing(4)
        row.addWidget(QLabel("%d 章" % o.get("chapter_count", 0)))
        row.addStretch(1)
        row.addWidget(_btn("删除", lambda _c=False, oid=o["id"], tt=o["title"]: self._del_outline_by(oid, tt),
                           "wbDanger", None, None, 13, 24))
        cl.addLayout(row)
        for lb in card.findChildren(QLabel):
            lb.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        card.mousePressEvent = lambda e, oid=o["id"]: self.open_outline(oid)
        return card

    # ---------- 打开 / 新建 / 保存 / 删除 ----------
    def open_outline(self, outline_id=None, prefill=None):
        self._ed_stash = None
        if outline_id is None:
            self._outline_id = None
            self._curl_chapter_id = None
            self._set_editing(False)
            self._restore_editor(None, prefill=prefill)
            self.ed_title.setFocus()
        else:
            if ps.get_outline(outline_id) is None:
                return
            self._outline_id = outline_id
            self._curl_chapter_id = None
            self._set_editing(True)
            self._restore_editor(outline_id)
            self._render_chapters()
        self._render_list()
        try:
            self.rbody.verticalScrollBar().setValue(0)
        except Exception:
            pass

    def _new_outline(self):
        self.open_outline(None)

    def _save_outline_clicked(self):
        title = self.ed_title.text().strip()
        if not title:
            self._flash("先填一个大纲标题")
            self.ed_title.setFocus()
            return
        logline = self.ed_logline.text().strip()
        content = self.ed_content.toPlainText()
        if self._outline_id is None:
            oid = ps.add_outline(title, logline, content)
            self._outline_id = oid
            self._set_editing(True)
            self._render_chapters()
            self._flash("已新建大纲")
            # 从创意页 AI 建议新建的：把那条灵感标为已用并清掉建议
            page = getattr(self.wb, "_pages", {}).get("ideas")
            pend = getattr(page, "_pending_new_from_suggest", None) if page is not None else None
            if pend:
                idea_id = pend[0]
                ps.set_idea_status(idea_id, "used")
                page._pending_new_from_suggest = None
                page._render_ideas()
        else:
            ps.update_outline(self._outline_id, title=title, logline=logline, content=content)
            self._flash("已保存大纲")
        self._render_list()

    def _del_outline(self):
        if self._outline_id is not None:
            self._del_outline_by(self._outline_id, self.ed_title.text().strip() or "未命名大纲")

    def _del_outline_by(self, oid, title):
        if not _confirm(self, "删除大纲", "删除大纲「%s」？它下面的章节也会一起删掉。" % (title or "未命名")):
            return
        ps.delete_outline(oid)
        if self._outline_id == oid:
            self._outline_id = None
            self._set_editing(False)
            self._ed_stash = None
            self._restore_editor(None)
        self._flash("已删除大纲")
        self._render_list()

    # ---------- 章节 CRUD ----------
    def _chapter_dialog(self, title, vals, ok_text="保存"):
        """章节编辑弹窗：标题 / 本章内容"""
        t = theme.current()
        d = _CenteredDialog(None, Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        d.setParent(self.window())
        d.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        d.setWindowTitle(title)
        d.setModal(True)
        wrap = QFrame()
        wrap.setObjectName("wbDlgPanel")
        _drop_shadow(wrap)
        outer = QVBoxLayout(d)
        outer.setContentsMargins(16, 16, 16, 20)
        outer.addWidget(wrap)
        lay = QVBoxLayout(wrap)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(10)
        head = QHBoxLayout()
        lb = QLabel(title)
        lb.setStyleSheet("color: %s; font-size: 15px; font-weight: 600;" % t["text_strong"])
        head.addWidget(lb)
        head.addStretch(1)
        close = QPushButton()
        close.setObjectName("wbClose")
        close.setFixedSize(28, 28)
        close.setCursor(Qt.CursorShape.PointingHandCursor)
        _icon_btn_set_style(close, "close", t["text"], 16)
        close.clicked.connect(d.reject)
        head.addWidget(close)
        lay.addLayout(head)
        cap = QLabel("章节标题（可选）")
        cap.setStyleSheet("color: %s; font-size: 12px; font-weight: 600;" % t["text_strong"])
        lay.addWidget(cap)
        ed_title = QLineEdit(vals.get("title", ""))
        ed_title.setPlaceholderText("如：第 2 章 黑市交易")
        ed_title.setFixedHeight(34)
        lay.addWidget(ed_title)
        cap2 = QLabel("本章内容")
        cap2.setStyleSheet("color: %s; font-size: 12px; font-weight: 600;" % t["text_strong"])
        lay.addWidget(cap2)
        ed_body = QPlainTextEdit(vals.get("content", ""))
        ed_body.setPlaceholderText("这一章发生了什么：事件、人物行动、冲突、结尾钩子…")
        ed_body.setFixedHeight(170)
        lay.addWidget(ed_body)
        row = QHBoxLayout()
        row.addStretch(1)
        c = QPushButton("取消")
        c.clicked.connect(d.reject)
        ok = QPushButton(ok_text)
        ok.setDefault(True)
        ok.clicked.connect(lambda: self._accept_chapter_form(d, ed_body))
        row.addWidget(c)
        row.addWidget(ok)
        lay.addLayout(row)
        _style_dialog(d)
        d.setStyleSheet(d.styleSheet() + """
QPushButton#wbClose {{ background: transparent; border: none; border-radius: 7px; padding: 0; }}
QPushButton#wbClose:hover {{ background: %s; }}
QFrame#wbDlgPanel {{ background: %s; border: 1px solid %s; border-radius: 12px; }}
""" % (t["row_hover"], t["panel"], t["card_border"]))
        _sync_dialog_top(d, self.window())
        d._center_ref = self.window()
        d.resize(520, d.sizeHint().height())
        for _w in [wrap, lb, cap, cap2]:
            _w.mousePressEvent = lambda e, _d=d: _dlg_start_drag(_d, e)
            _w.mouseMoveEvent = lambda e, _d=d: _dlg_do_drag(_d, e)
            _w.mouseReleaseEvent = lambda e, _d=d: _dlg_end_drag(_d, e)
        ed_body.setFocus()
        return d, {"title": ed_title, "content": ed_body}

    def _accept_chapter_form(self, d, ed_body):
        if not ed_body.toPlainText().strip():
            self._flash("先写本章内容")
            ed_body.setFocus()
            return
        d.accept()

    def _add_chapter(self):
        if self._outline_id is None:
            return
        n = len(ps.list_chapters(self._outline_id)) + 1
        d, eds = self._chapter_dialog("新增章节", {"title": "第 %d 章" % n}, "添加")
        if run_dialog(d, self.window()) != QDialog.DialogCode.Accepted:
            return
        ps.add_chapter(self._outline_id, title=eds["title"].text().strip() or "第 %d 章" % n,
                       content=eds["content"].toPlainText().strip(), created_by="manual")
        self._render_chapters()
        self._flash("已新增章节")

    def _edit_chapter(self, cid):
        c = ps.get_chapter(cid)
        if c is None:
            return
        d, eds = self._chapter_dialog("编辑章节", c, "保存修改")
        if run_dialog(d, self.window()) != QDialog.DialogCode.Accepted:
            return
        ps.update_chapter(cid, title=eds["title"].text().strip() or c["title"] or "未命名",
                          content=eds["content"].toPlainText().strip())
        self._render_chapters()
        self._render_list()
        self._flash("已保存章节")

    def _del_chapter(self, cid, title):
        if not _confirm(self, "删除章节", "删除章节「%s」？" % (title or "未命名")):
            return
        ps.delete_chapter(cid)
        self._render_chapters()
        self._render_list()
        self._flash("已删除章节")

    # ---------- AI：选一章续写下一章 ----------
    def _continue_after(self, chapter_id=None):
        if self._outline_id is None:
            self._flash("先选中一个大纲")
            return
        chapters = ps.list_chapters(self._outline_id)
        if not chapters:
            self._flash("先给我写一章 / 新增一章，再基于它续写下一章")
            return
        t = theme.current()
        cur_cid = chapter_id if chapter_id is not None else (self._curl_chapter_id or chapters[-1]["id"])
        d = _CenteredDialog(None, Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        d.setParent(self.window())
        d.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        d.setWindowTitle("续写下一章")
        d.setModal(True)
        wrap = QFrame()
        wrap.setObjectName("wbDlgPanel")
        _drop_shadow(wrap)
        outer = QVBoxLayout(d)
        outer.setContentsMargins(16, 16, 16, 20)
        outer.addWidget(wrap)
        lay = QVBoxLayout(wrap)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(10)
        tl = QLabel("续写下一章")
        tl.setStyleSheet("color: %s; font-size: 15px; font-weight: 600;" % t["text_strong"])
        lay.addWidget(tl)
        tip = _WrapLabel("AI 会基于所选章节及之前的剧情，接着写「下一章」；结果先预览，确认后才写入大纲。")
        tip.setObjectName("wbEmptySub")
        lay.addWidget(tip)
        dcap0 = QLabel("基于哪一章续写")
        dcap0.setStyleSheet("color: %s; font-size: 12px; font-weight: 600;" % t["text_strong"])
        lay.addWidget(dcap0)
        cb = _Combo()
        cb.setFixedHeight(34)
        for i, c in enumerate(chapters):
            cb.addItem("第 %d 章 · %s" % (i + 1, c["title"] or "未命名"), c["id"])
        cb.setCurrentIndex(max(0, cb.findData(cur_cid)))
        lay.addWidget(cb)
        dcap = QLabel("续写方向（可选，告诉 AI 下一章大致想往哪发展）")
        dcap.setStyleSheet("color: %s; font-size: 12px; font-weight: 600;" % t["text_strong"])
        lay.addWidget(dcap)
        ed_dir = QPlainTextEdit()
        ed_dir.setPlaceholderText("例如：主角被反派发现，被迫离开黑市；结尾出现新的神秘买家…")
        ed_dir.setFixedHeight(90)
        lay.addWidget(ed_dir)
        row = QHBoxLayout()
        row.addStretch(1)
        c = QPushButton("取消")
        c.clicked.connect(d.reject)
        ok = QPushButton("开始续写")
        ok.setDefault(True)
        ok.clicked.connect(d.accept)
        row.addWidget(c)
        row.addWidget(ok)
        lay.addLayout(row)
        _style_dialog(d)
        d.setStyleSheet(d.styleSheet() + "QFrame#wbDlgPanel { background: %s; border: 1px solid %s; border-radius: 12px; }"
                        % (t["panel"], t["card_border"]))
        _sync_dialog_top(d, self.window())
        d._center_ref = self.window()
        d.resize(520, d.sizeHint().height())
        if run_dialog(d, self.window()) != QDialog.DialogCode.Accepted:
            return
        anchor = cb.currentData()
        self._do_continue(self._outline_id, anchor, suggestion=None, direction=ed_dir.toPlainText().strip())

    def _do_continue(self, outline_id, anchor_chapter_id=None, suggestion=None, direction=""):
        outline = ps.get_outline(outline_id)
        if outline is None:
            return
        st = prompt_ai.ai_state(self._ai_cfg())
        if not st["ready"]:
            _msg_box(self, "还没配置 AI", "请先在桌宠「设置 → AI」里填 API Key")
            return
        self._flash("AI 正在续写下一章…")
        cfg = dict(self._ai_cfg())
        self._pending_anchor = anchor_chapter_id
        self._pending_dir = direction
        self._pending_suggestion = suggestion
        self.btn_del.setEnabled(True)

        def worker():
            try:
                title, body, model = prompt_ai.continue_outline(outline, suggestion or {}, cfg,
                                                                direction=direction, after_chapter_id=anchor_chapter_id)
                self._sig.done.emit((True, (title, body, model, outline_id, suggestion, anchor_chapter_id), ""))
            except Exception as exc:
                self._sig.done.emit((False, None, str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def _on_continue_done(self, payload):
        ok, data, err = payload
        if not ok:
            self._flash("AI 续写失败：%s" % err)
            _msg_box(self, "AI 续写失败", err)
            return
        title, body, model, outline_id, suggestion, anchor = data
        self._show_continue_preview(outline_id, title, body, model, anchor, suggestion)

    def _show_continue_preview(self, outline_id, title, body, model, anchor=None, suggestion=None):
        outline = ps.get_outline(outline_id)
        if outline is None:
            return
        t = theme.current()
        chapters = ps.list_chapters(outline_id)
        n = len(chapters) + 1
        prev_name = ""
        for c in chapters:
            if c["id"] == anchor:
                prev_name = c["title"] or "上一章"
                n = chapters.index(c) + 2
                break
        d = _CenteredDialog(None, Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        d.setParent(self.window())
        d.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        d.setWindowTitle("下一章预览")
        d.setModal(True)
        wrap = QFrame()
        wrap.setObjectName("wbDlgPanel")
        _drop_shadow(wrap)
        outer = QVBoxLayout(d)
        outer.setContentsMargins(16, 16, 16, 20)
        outer.addWidget(wrap)
        lay = QVBoxLayout(wrap)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(10)
        tl = QLabel("下一章预览 · %s" % (outline["title"] or "未命名大纲"))
        tl.setStyleSheet("color: %s; font-size: 15px; font-weight: 600;" % t["text_strong"])
        lay.addWidget(tl)
        tip_txt = "AI（%s）%s续写了第 %d 章，确认后才会写入大纲，不会覆盖已有章节。" % (
            model, ("基于「%s」" % prev_name) if prev_name else "", n)
        tip = _WrapLabel(tip_txt)
        tip.setObjectName("wbEmptySub")
        lay.addWidget(tip)
        cap = QLabel("章节标题（可改）")
        cap.setStyleSheet("color: %s; font-size: 12px; font-weight: 600;" % t["text_strong"])
        lay.addWidget(cap)
        ed_title = QLineEdit(title)
        ed_title.setFixedHeight(34)
        lay.addWidget(ed_title)
        cap2 = QLabel("本章内容（可改）")
        cap2.setStyleSheet("color: %s; font-size: 12px; font-weight: 600;" % t["text_strong"])
        lay.addWidget(cap2)
        ed = QPlainTextEdit(body)
        ed.setFixedHeight(280)
        lay.addWidget(ed)
        row = QHBoxLayout()
        row.addStretch(1)
        c = QPushButton("取消")
        c.clicked.connect(d.reject)
        ok = QPushButton("确认加入")
        ok.setDefault(True)
        ok.clicked.connect(d.accept)
        row.addWidget(c)
        row.addWidget(ok)
        lay.addLayout(row)
        _style_dialog(d)
        d.setStyleSheet(d.styleSheet() + "QFrame#wbDlgPanel { background: %s; border: 1px solid %s; border-radius: 12px; }"
                        % (t["panel"], t["card_border"]))
        _sync_dialog_top(d, self.window())
        d._center_ref = self.window()
        d.resize(660, d.sizeHint().height())
        if run_dialog(d, self.window()) != QDialog.DialogCode.Accepted:
            self._flash("已取消续写")
            return
        new_title = ed_title.text().strip() or title
        new_body = ed.toPlainText().strip()
        if not new_body:
            self._flash("续写内容为空，未写入")
            return
        ps.add_chapter(outline_id, title=new_title, content=new_body, created_by="ai", after_chapter_id=anchor)
        self._outline_id = outline_id
        self._set_editing(True)
        self._restore_editor(outline_id)
        self._render_chapters()
        self._render_list()
        self._flash("已加入新章节：%s" % new_title)


class ExtractPage(QWidget):
    """提取文本：粘贴一段文字 → AI 提取提示词词汇（尽量对齐现有标签）→ 勾选后保存到提示词库"""

    def __init__(self, wb):
        super().__init__()
        self.wb = wb
        self._items = []          # [{tag,name,text,note,match_tag_id,saved}]
        self._busy = False
        self._model = ""
        self._sig = _Signal(self)
        self._sig.done.connect(self._on_ai_done)
        self._flash_timer = QTimer(self)
        self._flash_timer.setSingleShot(True)
        self._flash_timer.timeout.connect(lambda: self.lb_saved.hide())
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        tb = QFrame()
        tb.setObjectName("wbToolbar")
        tl = QHBoxLayout(tb)
        tl.setContentsMargins(16, 10, 16, 10)
        tl.setSpacing(10)
        self.lb_ai = QLabel("")
        self.lb_ai.setObjectName("wbMeta")
        self.lb_ai.setFixedHeight(22)
        tl.addWidget(self.lb_ai)
        tl.addStretch(1)
        self.lb_saved = QLabel("")
        self.lb_saved.setObjectName("wbSaved")
        self.lb_saved.setFixedHeight(20)
        self.lb_saved.hide()
        tl.addWidget(self.lb_saved)
        tl.addWidget(_btn("AI 模板设置", self._edit_templates, "wbGhost", "auto_awesome", None, 14, 32))
        lay.addWidget(tb)

        sp = QSplitter(Qt.Orientation.Horizontal)
        sp.setHandleWidth(12)
        sp.setChildrenCollapsible(False)
        sp.setStyleSheet("QSplitter { background: transparent; }"
                         "QSplitter::handle { background: transparent; }")

        # 左：粘贴输入
        left = _pane(self, "wbPane")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(0)
        head, self.lb_l_title, self.lb_l_sub, _ = _pane_head("粘贴文本", "")
        ll.addWidget(head)
        body = _FlowScroll()
        ll.addWidget(body, 1)
        cap = QLabel("把一段文字贴进来，AI 会提取里面的提示词词汇，并尽量对应到你的标签")
        cap.setObjectName("wbEmptySub")
        cap.setWordWrap(True)
        cap.setAlignment(Qt.AlignmentFlag.AlignLeft)
        body.add(cap)
        self.ed_text = QPlainTextEdit()
        self.ed_text.setPlaceholderText("例如：银发少女，穿白色连衣裙，站在黄昏的海边，长发被风吹起…")
        self.ed_text.setMinimumHeight(260)
        body.add(self.ed_text, 1)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.lb_len = QLabel("")
        self.lb_len.setStyleSheet("color: %s; font-size: 11px;" % theme.current()["text_muted"])
        row.addWidget(self.lb_len)
        row.addStretch(1)
        row.addWidget(_btn("清空", self._clear_text, "wbLinkBtn", None, None, 14, 30))
        self.btn_extract = _btn("AI 提取词汇", self._extract, "wbPrimary", "auto_awesome", None, 15, 32)
        self.btn_extract.setMinimumWidth(118)
        row.addWidget(self.btn_extract)
        hw = QWidget()
        hw.setObjectName("wbPromptHead")
        hw.setLayout(row)
        body.add(hw)
        body.finish()
        self.ed_text.textChanged.connect(self._on_text_changed)
        self._on_text_changed()
        sp.addWidget(left)

        sp.insertWidget(1, _SplitHandle())

        # 右：提取结果
        right = _pane(self, "wbPane")
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(0)
        rhead = QFrame()
        rhead.setObjectName("wbPaneHead")
        rhead.setFixedHeight(40)
        rhl = QHBoxLayout(rhead)
        rhl.setContentsMargins(14, 0, 10, 0)
        rhl.setSpacing(6)
        self.lb_r_title = QLabel("提取结果")
        self.lb_r_title.setObjectName("wbPaneTitle")
        rhl.addWidget(self.lb_r_title, 1)
        self.lb_r_count = QLabel("0 条")
        self.lb_r_count.setObjectName("wbMeta")
        self.lb_r_count.setFixedHeight(22)
        rhl.addWidget(self.lb_r_count)
        self.lb_r_tip = QLabel("逐条确认后加入提示词库")
        self.lb_r_tip.setStyleSheet("color: %s; font-size: 11px;" % theme.current()["text_muted"])
        rhl.addWidget(self.lb_r_tip)
        rl.addWidget(rhead)
        self.rbody = _FlowScroll()
        rl.addWidget(self.rbody, 1)
        sp.addWidget(right)
        sp.setSizes([460, 12, 620])
        lay.addWidget(sp, 1)
        self._refresh_ai_label()
        self._render_results()

    # ---------- 公共 ----------
    def _ai_cfg(self):
        return getattr(self.wb.pet, "cfg", None) or {}

    def _flash(self, msg):
        self.lb_saved.setText(msg)
        self.lb_saved.show()
        self._flash_timer.start(2400)

    def _refresh_ai_label(self):
        st = prompt_ai.ai_state(self._ai_cfg())
        self.lb_ai.setText("AI：%s · %s" % (ai.provider_label(st["provider"]), st["model_label"])
                           if st["ready"] else "未配置 AI（到设置 → AI 填 Key）")

    def _edit_templates(self):
        d = _TemplateDialog(self.wb, self.wb)
        run_dialog(d)
        self._refresh_ai_label()

    def on_theme(self):
        self._refresh_ai_label()
        self._render_results()

    def on_model_changed(self, mid):
        pass

    def reload(self):
        self._refresh_ai_label()
        self._render_results()

    def _on_text_changed(self):
        n = len(self.ed_text.toPlainText().strip())
        self.lb_len.setText("%d 字符" % n)

    def _clear_text(self):
        self.ed_text.clear()
        self._items = []
        self._render_results()

    # ---------- AI 提取 ----------
    def _extract(self):
        if self._busy:
            self._flash("AI 正在提取，请稍候…")
            return
        text = self.ed_text.toPlainText().strip()
        if not text:
            self._flash("先粘贴一段文本")
            self.ed_text.setFocus()
            return
        st = prompt_ai.ai_state(self._ai_cfg())
        if not st["ready"]:
            _msg_box(self, "还没配置 AI", "请先在桌宠「设置 → AI」里填 API Key")
            return
        model = self.wb.current_model()
        tags = ps.list_all_tags(ai_model=model)
        self._busy = True
        self.btn_extract.setEnabled(False)
        self.btn_extract.setText("提取中…")
        self._flash("AI 正在提取提示词词汇…")
        cfg = dict(self._ai_cfg())

        def worker():
            try:
                words, m = prompt_ai.extract_prompt_words(text, cfg, tags=tags)
                self._sig.done.emit((True, (words, m, model, tags), ""))
            except Exception as exc:
                self._sig.done.emit((False, None, str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def _on_ai_done(self, payload):
        ok, data, err = payload
        self._busy = False
        self.btn_extract.setEnabled(True)
        self.btn_extract.setText("AI 提取词汇")
        if not ok:
            self._flash("提取失败：%s" % err)
            _msg_box(self, "AI 提取失败", err)
            return
        words, model_label, model, tags = data
        self._model = model_label
        by_name = {t["name"].strip().lower(): t for t in tags}
        items = []
        for w in words:
            w = dict(w)
            tname = (w.get("tag") or "").strip()
            hit = by_name.get(tname.lower()) if tname else None
            # 名称也试一下匹配（模型可能把 tag 写成了某个标签名的一部分）
            if hit is None and tname:
                for t in tags:
                    if tname.lower() in t["name"].lower() or t["name"].lower() in tname.lower():
                        hit = t
                        break
            w["match_tag_id"] = hit["id"] if hit else None
            w["tag"] = hit["name"] if hit else tname
            w["checked"] = bool(w.get("text"))
            w["saved"] = False
            items.append(w)
        self._items = items
        self._flash("共提取 %d 条词汇（%s）" % (len(items), model_label))
        self._render_results()

    # ---------- 结果渲染 ----------
    def _render_results(self):
        self.rbody.clear()
        t = theme.current()
        n = len(self._items)
        n_saved = sum(1 for x in self._items if x.get("saved"))
        self.lb_r_count.setText("%d 条" % n if not n_saved else "%d 条 · 已加入 %d" % (n, n_saved))
        self.lb_l_sub.setText("%d 个标签" % len(ps.list_all_tags(ai_model=self.wb.current_model())))
        if not n:
            box = QFrame()
            box.setObjectName("wbEmpty")
            bl = QVBoxLayout(box)
            bl.setContentsMargins(20, 30, 20, 30)
            bl.setSpacing(6)
            bl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            bl.addWidget(_icon_label("auto_awesome", t["text_dim"], 28), 0, Qt.AlignmentFlag.AlignCenter)
            tl = QLabel("还没有提取结果" if not self._busy else "AI 正在提取…")
            tl.setObjectName("wbEmptyTitle")
            bl.addWidget(tl, 0, Qt.AlignmentFlag.AlignCenter)
            sl = _WrapLabel("在左侧粘贴文本，点「AI 提取词汇」，提取结果会逐条列在这里，确认哪条就点右边的「确定」加入提示词库")
            sl.setObjectName("wbEmptySub")
            sl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            bl.addWidget(sl, 0)
            self.rbody.add(box)
            self.rbody.finish()
            return
        models = ps.models_available()
        model_labels = dict(models)
        for i, it in enumerate(self._items):
            self.rbody.add(self._item_row(i, it, model_labels))
        self.rbody.finish()

    def _item_row(self, i, it, model_labels):
        t = theme.current()
        saved = bool(it.get("saved"))
        row = QFrame()
        row.setObjectName("wbListRow")
        row._ext_row_idx = i
        row._ext_ed_text = None
        row._ext_cb = None
        row._ext_ed_new_tag = None
        rl = QHBoxLayout(row)
        rl.setContentsMargins(10, 8, 8, 8)
        rl.setSpacing(8)

        col = QVBoxLayout()
        col.setSpacing(4)
        top = QHBoxLayout()
        top.setSpacing(6)
        # 提示词文本：可直接编辑
        ed_text = QLineEdit(it.get("text") or "")
        ed_text.setPlaceholderText("提示词文本")
        ed_text.setFixedHeight(30)
        ed_text.setEnabled(not saved)
        ed_text.textChanged.connect(lambda v, k=i: self._on_text_edit(k, v))
        top.addWidget(ed_text, 1)
        if it.get("name"):
            nm = QLabel(it["name"])
            nm.setStyleSheet("color: %s; font-size: 11px;" % t["text_muted"])
            top.addWidget(nm, 0, Qt.AlignmentFlag.AlignTop)
        col.addLayout(top)

        if it.get("note"):
            nt = QLabel(it["note"])
            nt.setStyleSheet("color: %s; font-size: 11px;" % t["text_muted"])
            nt.setWordWrap(True)
            col.addWidget(nt)

        # 标签对应：下拉框列出当前模型的标签 + 「新建标签：...」项
        cb = _Combo()
        cb.setFixedHeight(28)
        cb.setEnabled(not saved)
        for tid, tname in [(x["id"], x["name"]) for x in ps.list_all_tags(ai_model=self.wb.current_model())]:
            cb.addItem(tname, tid)
        cb.addItem("＋ 新建标签…", -1)
        if it.get("match_tag_id") is None:
            cb.setCurrentIndex(cb.count() - 1)
        else:
            idx = cb.findData(it["match_tag_id"])
            if idx >= 0:
                cb.setCurrentIndex(idx)
        cb.currentIndexChanged.connect(lambda idx, k=i, c=cb: self._on_tag_pick(k, c))
        top2 = QHBoxLayout()
        top2.setSpacing(6)
        lbl = QLabel("标签")
        lbl.setStyleSheet("color: %s; font-size: 11px;" % t["text_muted"])
        top2.addWidget(lbl)
        top2.addWidget(cb, 1)
        # 当选中「新建标签」时，旁边出现可编辑的新标签名输入框
        ed_new_tag = QLineEdit(it.get("tag") or "" if it.get("match_tag_id") is None else "")
        ed_new_tag.setPlaceholderText("新标签名")
        ed_new_tag.setFixedHeight(28)
        ed_new_tag.setEnabled(not saved)
        ed_new_tag.setVisible(it.get("match_tag_id") is None)
        ed_new_tag.textChanged.connect(lambda v, k=i: self._on_new_tag_edit(k, v))
        top2.addWidget(ed_new_tag, 1)
        col.addLayout(top2)
        rl.addLayout(col, 1)

        # 右侧：每条单独的“添加”按钮；已添加的显示“已加入”
        btn = _btn("已加入" if saved else "添加", (lambda _c=False, k=i: self._save_one(k)),
                   "wbMini" if saved else "wbPrimary", None, None, 13, 28)
        btn.setMinimumWidth(64)
        btn.setEnabled(not saved)
        if saved:
            btn.setStyleSheet("color: %s; font-size: 12px;" % t["text_muted"])
        rl.addWidget(btn, 0, Qt.AlignmentFlag.AlignVCenter)
        row._ext_ed_text = ed_text
        row._ext_cb = cb
        row._ext_ed_new_tag = ed_new_tag
        return row

    def _on_text_edit(self, i, val):
        if 0 <= i < len(self._items):
            self._items[i]["text"] = val or ""

    def _on_new_tag_edit(self, i, val):
        if 0 <= i < len(self._items) and self._items[i].get("match_tag_id") is None:
            self._items[i]["tag"] = (val or "").strip()

    def _row_widgets(self):
        """当前渲染出来的每行控件引用：[(ed_text, cb, ed_new_tag)]，给切换标签时显隐新标签名输入框用"""
        out = []
        for ch in self.rbody._box.findChildren(object):
            if hasattr(ch, "_ext_row_idx"):
                out.append(ch)
        return out

    def _on_tag_pick(self, i, cb):
        if not (0 <= i < len(self._items)):
            return
        tid = cb.currentData()
        it = self._items[i]
        if tid and tid != -1:
            tg = ps.get_tag(tid)
            it["match_tag_id"] = tid
            it["tag"] = tg["name"] if tg else it.get("tag")
        else:
            it["match_tag_id"] = None
            if it.get("match_tag_id") is None and not (it.get("tag") or "").strip():
                it["tag"] = (it.get("name") or "").strip() or "未命名标签"
        # 只切新标签名输入框的显隐，不重建整页（否则下拉框会收起、输入框失焦）
        for row in self._row_widgets():
            if getattr(row, "_ext_row_idx", None) == i:
                ed_nt = getattr(row, "_ext_ed_new_tag", None)
                if ed_nt is not None:
                    ed_nt.setVisible(it.get("match_tag_id") is None)
                    if it.get("match_tag_id") is None:
                        ed_nt.setText(it.get("tag") or "")
                        ed_nt.setFocus()
                break

    # ---------- 保存（逐条确认） ----------
    def _reset_r_tip(self):
        try:
            self.lb_r_tip.setText("逐条确认后加入提示词库")
            self.lb_r_tip.setStyleSheet("color: %s; font-size: 11px;" % theme.current()["text_muted"])
        except Exception:
            pass

    def _save_one(self, i):
        if not (0 <= i < len(self._items)):
            return
        it = self._items[i]
        if it.get("saved"):
            return
        text = (it.get("text") or "").strip()
        if not text:
            self._flash("这条是空的，改一下再保存")
            return
        model = self.wb.current_model()
        tid = it.get("match_tag_id")
        tag = ps.get_tag(tid) if tid else None
        new_tag = False
        if tag is None or tag.get("ai_model") != model:
            # 没匹配到已有标签：按名字在建一个（已有同名就直接用）
            name = (it.get("tag") or "").strip() or "未分类"
            if name.startswith("＋ 新建标签："):
                name = name.split("＋ 新建标签：", 1)[1].strip() or "未分类"
            same = [x for x in ps.list_all_tags(ai_model=model) if x["name"] == name]
            if same:
                tid = same[0]["id"]
                tag = same[0]
            else:
                tid = ps.add_tag(None, name, note="由文本提取自动创建", ai_model=model)
                new_tag = True
            it["tag"] = name
            it["match_tag_id"] = tid
        # 同一标签下已有完全相同文本就跳过，避免重复
        for p in ps.list_prompts(tid):
            if (p.get("text") or "").strip().lower() == text.lower():
                it["saved"] = True
                self._flash("这条已在「%s」下，不用重复加入" % (tag["name"] if tag else it.get("tag")))
                self._render_results()
                return
        name2 = (it.get("name") or text[:24]).strip()
        ps.add_prompt(tid, name=name2, text=text, note=it.get("note", ""))
        it["saved"] = True
        try:
            self.lb_r_tip.setText("已加入提示词库")
            self.lb_r_tip.setStyleSheet("color: %s; font-size: 11px; font-weight: 600;" % theme.current()["accent_text"])
            QTimer.singleShot(2200, self._reset_r_tip)
        except Exception:
            pass
        self._flash("已加入「%s」%s" % (it.get("tag") or "提示词库", "（新建了标签）" if new_tag else ""))
        self._render_results()
        # 刷新其它相关页面
        for key in ("tagprompt", "tags", "assemble"):
            page = getattr(self.wb, "_pages", {}).get(key)
            if page is not None and page is not self:
                try:
                    if hasattr(page, "reload"):
                        page.reload()
                except Exception:
                    pass


# ============================================================
# 页面四：提示词优化（组装 / 粘贴 → AI 优化 → 复制 / 保存记录）
# ============================================================
class OptimizePage(QWidget):
    """提示词优化：左=输入与来源，右=AI 优化结果（对比原文）与拼装记录"""

    def __init__(self, wb):
        super().__init__()
        self.wb = wb
        self._busy = False
        self._role_id = None
        self._text = ""
        self._result = None
        self._result_raw = ""
        self._result_model = ""
        self._result_meta = ""
        self._sig = _Signal(self)
        self._sig.done.connect(self._on_done)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        tb = QFrame()
        tb.setObjectName("wbToolbar")
        tl = QHBoxLayout(tb)
        tl.setContentsMargins(16, 10, 16, 10)
        tl.setSpacing(10)
        self.lb_ai = QLabel("")
        self.lb_ai.setObjectName("wbMeta")
        self.lb_ai.setFixedHeight(22)
        tl.addWidget(self.lb_ai)
        tl.addStretch(1)
        self.cb_role = _Combo()
        self.cb_role.setFixedHeight(32)
        self.cb_role.setMinimumWidth(180)
        tl.addWidget(QLabel("带入角色："))
        tl.addWidget(self.cb_role)
        self.btn_load_role = _btn("带入拼装", self._load_role_text, "wbGhost", "add", None, 14, 32)
        tl.addWidget(self.btn_load_role)
        self.btn_tpl = _btn("AI 模板设置", self._edit_templates, "wbGhost", "auto_awesome", None, 14, 32)
        tl.addWidget(self.btn_tpl)
        lay.addWidget(tb)

        sp = QSplitter(Qt.Orientation.Horizontal)
        sp.setHandleWidth(12)
        sp.setChildrenCollapsible(False)
        sp.setStyleSheet("QSplitter { background: transparent; }"
                         "QSplitter::handle { background: transparent; }")

        # 左：输入
        left = _pane(self, "wbPane")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(0)
        head, self.lb_l_title, self.lb_l_sub, _ = _pane_head("提示词输入", "")
        self.lb_l_title.setText("原始提示词")
        ll.addWidget(head)
        self.body = _FlowScroll()
        ll.addWidget(self.body, 1)
        sp.addWidget(left)
        sp.insertWidget(1, _SplitHandle())

        # 右：结果 + 记录
        right = _pane(self, "wbPane")
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(0)
        head2 = QFrame()
        head2.setObjectName("wbPaneHead")
        head2.setFixedHeight(40)
        hl = QHBoxLayout(head2)
        hl.setContentsMargins(16, 0, 16, 0)
        hl.setSpacing(8)
        self.lb_r_title = QLabel("优化结果")
        self.lb_r_title.setObjectName("wbPaneTitle")
        self.lb_r_title.setFixedHeight(22)
        hl.addWidget(self.lb_r_title, 0, Qt.AlignmentFlag.AlignVCenter)
        self.lb_r_meta = QLabel("")
        self.lb_r_meta.setObjectName("wbMeta")
        self.lb_r_meta.setFixedHeight(22)
        hl.addWidget(self.lb_r_meta, 0, Qt.AlignmentFlag.AlignVCenter)
        hl.addStretch(1)
        self.lb_saved = QLabel("")
        self.lb_saved.setObjectName("wbSaved")
        self.lb_saved.setFixedHeight(20)
        self.lb_saved.hide()
        hl.addWidget(self.lb_saved)
        rl.addWidget(head2)
        self.rbody = _FlowScroll()
        rl.addWidget(self.rbody, 1)
        sp.addWidget(right)
        sp.setSizes([520, 12, 470])
        lay.addWidget(sp, 1)
        self._flash_timer = QTimer(self)
        self._flash_timer.setSingleShot(True)
        self._flash_timer.timeout.connect(self.lb_saved.hide)

    # ---------- 刷新 ----------
    def reload(self):
        if getattr(self, "ed_text", None) is not None:
            self._text = self.ed_text.toPlainText()
        st = prompt_ai.ai_state(self._ai_cfg())
        if st["ready"]:
            self.lb_ai.setText("AI：%s · %s" % (ai.provider_label(st["provider"]), st["model_label"]))
        else:
            self.lb_ai.setText("未配置 AI（到设置 → AI 填 Key）")
        # 角色下拉
        cur = self.cb_role.currentData() if self.cb_role.count() else None
        self.cb_role.blockSignals(True)
        self.cb_role.clear()
        self.cb_role.addItem("— 不选（手动写） —", None)
        for r in ps.list_roles(ai_model=self.wb.current_model()):
            self.cb_role.addItem("%s（%d 项）" % (r["name"], r["item_count"]), r["id"])
        if cur is not None:
            i = self.cb_role.findData(cur)
            if i >= 0:
                self.cb_role.setCurrentIndex(i)
        self.cb_role.blockSignals(False)
        self._render_left()
        self._render_right()

    def on_model_changed(self, mid):
        self._role_id = None
        self.reload()

    def on_theme(self):
        self.reload()

    def _ai_cfg(self):
        return getattr(self.wb.pet, "cfg", None) or {}

    # ---------- 左侧输入 ----------
    def _render_left(self):
        self.body.clear()
        t = theme.current()
        # 当前带入的角色
        if self._role_id is not None:
            r = ps.get_role(self._role_id)
            if r is None:
                self._role_id = None
            else:
                card = QFrame()
                card.setObjectName("wbCard")
                cl = QVBoxLayout(card)
                cl.setContentsMargins(14, 10, 14, 10)
                cl.setSpacing(6)
                top = QHBoxLayout()
                nm = QLabel("%s · %d 个取值" % (r["name"], len(r["items"])))
                nm.setStyleSheet("color: %s; font-size: 12px; font-weight: 600;" % t["text_strong"])
                top.addWidget(nm, 1)
                top.addWidget(_btn("取消带入", self._unload_role, "wbDanger", None, None, 15, 24))
                cl.addLayout(top)
                for it in r["items"][:12]:
                    line = QLabel("· " + (it["text"] or it["prompt_name"]))
                    line.setStyleSheet("color: %s; font-size: 12px;" % t["text"])
                    line.setWordWrap(True)
                    cl.addWidget(line)
                if len(r["items"]) > 12:
                    more = QLabel("… 还有 %d 条" % (len(r["items"]) - 12))
                    more.setStyleSheet("color: %s; font-size: 11px;" % t["text_muted"])
                    cl.addWidget(more)
                self.body.add(card)

        # 输入框
        box = QFrame()
        box.setObjectName("wbCard")
        cl = QVBoxLayout(box)
        cl.setContentsMargins(14, 12, 14, 12)
        cl.setSpacing(8)
        cap = QLabel("原始提示词（逗号分隔的短语或整段描述）")
        cap.setStyleSheet("color: %s; font-size: 12px; font-weight: 600;" % t["text_strong"])
        cl.addWidget(cap)
        self.ed_text = QPlainTextEdit(self._text or "")
        self.ed_text.setPlaceholderText("例如：silver hair, long flowing hair, blue eyes, white dress, standing in a garden")
        self.ed_text.setFixedHeight(150)
        cl.addWidget(self.ed_text)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.lb_len = QLabel("")
        self.lb_len.setStyleSheet("color: %s; font-size: 11px;" % t["text_muted"])
        row.addWidget(self.lb_len)
        row.addStretch(1)
        self.btn_opt = _btn("AI 优化提示词", self._optimize, "wbPrimary", "auto_awesome", None, 15, 32)
        self.btn_opt.setMinimumWidth(128)
        row.addWidget(self.btn_opt)
        cl.addLayout(row)
        self.ed_text.textChanged.connect(self._on_text_changed)
        self._on_text_changed()
        self.body.add(box)

        # 保存当前草稿为记录
        row2 = QHBoxLayout()
        row2.setSpacing(6)
        row2.addStretch(1)
        row2.addWidget(_btn("把原文存为记录", self._save_raw, "wbGhost", "save", None, 14, 28))
        hw = QWidget()
        hw.setLayout(row2)
        hw.setObjectName("wbPromptHead")
        self.body.add(hw)
        self.body.finish()

    def _on_text_changed(self):
        n = len(self.ed_text.toPlainText().strip())
        self.lb_len.setText("%d 字符" % n)

    def _unload_role(self):
        self._role_id = None
        self._text = ""
        self._render_left()

    def _load_role_text(self):
        rid = self.cb_role.currentData()
        if not rid:
            self._flash("先选一个角色")
            return
        r = ps.get_role(rid)
        if r is None:
            return
        self._role_id = rid
        self._text = ps.join_role_text(r["items"], r.get("base_desc") or "")
        self._render_left()
        self._flash("已带入角色「%s」" % r["name"])

    # ---------- 右侧结果 + 记录 ----------
    def _render_right(self):
        self.rbody.clear()
        t = theme.current()
        result = getattr(self, "_result", None)
        self.lb_r_meta.setText(self._result_meta or "")
        self.lb_r_meta.setVisible(bool(self._result_meta))

        if result:
            card = QFrame()
            card.setObjectName("wbPromptCard")
            cl = QVBoxLayout(card)
            cl.setContentsMargins(12, 10, 12, 12)
            cl.setSpacing(8)
            top = QHBoxLayout()
            nm = QLabel("优化后")
            nm.setStyleSheet("color: %s; font-size: 12px; font-weight: 600;" % t["accent_text"])
            top.addWidget(nm)
            top.addStretch(1)
            self.lb_r_meta2 = QLabel(self._result_model or "")
            self.lb_r_meta2.setStyleSheet("color: %s; font-size: 11px;" % t["text_muted"])
            top.addWidget(self.lb_r_meta2)
            cl.addLayout(top)
            txt = QFrame()
            txt.setObjectName("wbPromptText")
            tl = QVBoxLayout(txt)
            tl.setContentsMargins(10, 8, 10, 8)
            vl = QLabel(result)
            vl.setObjectName("wbPromptTextLabel")
            vl.setWordWrap(True)
            vl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            tl.addWidget(vl)
            cl.addWidget(txt)
            row = QHBoxLayout()
            row.setSpacing(6)
            row.addStretch(1)
            row.addWidget(_btn("复制", lambda: self._copy(result), "wbCopy", None, None, 15, 26))
            row.addWidget(_btn("再优化一次", self._optimize, "wbMini", None, None, 15, 26))
            row.addWidget(_btn("保存为记录", lambda: self._save_record(result), "wbPrimary", "save", None, 14, 28))
            cl.addLayout(row)
            self.rbody.add(card)
            if self._result_raw and self._result_raw != result:
                old = QLabel("原文：%s" % self._result_raw)
                old.setWordWrap(True)
                old.setStyleSheet("color: %s; font-size: 11px;" % t["text_muted"])
                self.rbody.add(old)
        else:
            self._empty_right()
            self.rbody.finish()

        # 拼装记录
        records = ps.list_assemblies(30)
        sec = QLabel("拼装记录 (%d)" % len(records))
        sec.setObjectName("wbSection")
        self.rbody.add(sec)
        if not records:
            tip = QLabel("还没有拼装记录。优化或保存后会出现在这里。")
            tip.setObjectName("wbEmptySub")
            self.rbody.add(tip)
        for rec in records:
            self.rbody.add(self._record_card(rec))
        self.rbody.finish()

    def _empty_right(self):
        box = QFrame()
        box.setObjectName("wbEmpty")
        lay = QVBoxLayout(box)
        lay.setContentsMargins(20, 36, 20, 36)
        lay.setSpacing(6)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(_icon_label("auto_awesome", theme.current()["text_dim"], 34), 0, Qt.AlignmentFlag.AlignCenter)
        tl = QLabel("写一段提示词，点「AI 优化提示词」")
        tl.setObjectName("wbEmptyTitle")
        lay.addWidget(tl, 0, Qt.AlignmentFlag.AlignCenter)
        sl = QLabel("会按当前 AI 配置润色原文；也可先带入一个已保存的角色")
        sl.setObjectName("wbEmptySub")
        sl.setWordWrap(True)
        sl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(sl, 0, Qt.AlignmentFlag.AlignCenter)
        self.rbody.add(box)

    def _record_card(self, rec):
        t = theme.current()
        card = QFrame()
        card.setObjectName("wbPromptCard")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(12, 8, 12, 10)
        cl.setSpacing(6)
        top = QHBoxLayout()
        top.setSpacing(6)
        title = _EllipsisLabel(rec["title"] or ("角色：" + (rec["role_name"] or "未命名")))
        title.setStyleSheet("color: %s; font-size: 12px; font-weight: 600;" % t["text_strong"])
        top.addWidget(title, 1)
        when = QLabel((rec["created_at"] or "")[5:16])
        when.setStyleSheet("color: %s; font-size: 11px;" % t["text_dim"])
        top.addWidget(when)
        top.addWidget(_btn("复制", lambda _c=False, x=rec: self._copy(self._record_text(x)), "wbCopy", None, None, 15, 24))
        top.addWidget(_btn("带入", lambda _c=False, x=rec: self._use_record(x), "wbMini", None, None, 15, 24))
        top.addWidget(_btn("删除", lambda _c=False, x=rec: self._del_record(x), "wbDanger", None, None, 15, 24))
        cl.addLayout(top)
        body = QLabel(self._record_text(rec)[:160] or "（空）")
        body.setWordWrap(True)
        body.setStyleSheet("color: %s; font-size: 12px;" % t["text"])
        cl.addWidget(body)
        return card

    @staticmethod
    def _record_text(rec):
        return (rec.get("ai_text") or "").strip() or (rec.get("raw_text") or "").strip()

    def _copy(self, text):
        cb = QApplication.clipboard()
        if cb is not None:
            cb.setText(text or "")
        self._flash("已复制")

    def _use_record(self, rec):
        self._text = self._record_text(rec)
        self._result = None
        self._result_raw = ""
        self._render_left()
        self._render_right()
        self._flash("已带入记录到输入框")

    def _del_record(self, rec):
        if not _confirm(self, "删除记录", "删除这条拼装记录？"):
            return
        ps.delete_assembly(rec["id"])
        self._render_right()
        self._flash("已删除记录")

    # ---------- AI 优化 ----------
    def _optimize(self):
        if self._busy:
            return
        text = self.ed_text.toPlainText().strip() if getattr(self, "ed_text", None) is not None else (self._text or "")
        if not text:
            self._flash("先写一段提示词")
            return
        st = prompt_ai.ai_state(self._ai_cfg())
        if not st["ready"]:
            self._flash("还没配置 AI：请到 设置 → AI 填 API Key")
            return
        self._text = text
        self._busy = True
        self.btn_opt.setEnabled(False)
        self.btn_opt.setText("优化中…")
        cfg = dict(self._ai_cfg())
        self._sig.pending_raw = text

        def worker():
            try:
                out, model = prompt_ai.optimize(text, cfg)
                self._sig.done.emit((True, out, model, text))
            except Exception as exc:
                self._sig.done.emit((False, str(exc), "", text))

        threading.Thread(target=worker, daemon=True).start()

    def _on_done(self, payload):
        ok, data, model, raw = payload
        self._busy = False
        if getattr(self, "btn_opt", None) is not None:
            self.btn_opt.setEnabled(True)
            self.btn_opt.setText("AI 优化提示词")
        if not ok:
            self._flash("AI 优化失败：%s" % data)
            _msg_box(self, "AI 优化失败", data)
            return
        self._result = data
        self._result_raw = raw
        self._result_model = model
        self._result_meta = "AI 已优化"
        self._render_right()
        self._flash("AI 已优化")

    # ---------- 保存记录 ----------
    def _save_raw(self):
        text = self.ed_text.toPlainText().strip() if getattr(self, "ed_text", None) is not None else (self._text or "")
        if not text:
            self._flash("输入框是空的")
            return
        self._save_record("", raw=text)
        self._flash("已保存原文为记录")

    def _save_record(self, optimized, raw=None):
        raw_text = self.ed_text.toPlainText().strip() if raw is None and getattr(self, "ed_text", None) is not None else (raw or "")
        if not raw_text and not optimized:
            self._flash("没有可保存的内容")
            return
        role_name, rid = "", None
        if self._role_id is not None:
            r = ps.get_role(self._role_id)
            if r is not None:
                role_name, rid = r["name"], r["id"]
        title = role_name or (raw_text[:28] + ("…" if len(raw_text) > 28 else "")) or "未命名提示词"
        ps.add_assembly(rid, title, raw_text, ai_text=optimized or "", ai_model=self._result_model if optimized else "",
                        role_name=role_name)
        self._result_meta = "AI 已优化 · 已保存记录" if optimized else "已保存记录"
        self._render_right()
        self._flash("已写入拼装记录")

    # ---------- AI 模板设置 ----------
    def _edit_templates(self):
        d = _TemplateDialog(self, self)
        run_dialog(d)
        self.reload()

    def _flash(self, msg):
        self.lb_saved.setText(msg)
        self.lb_saved.show()
        self._flash_timer.start(1800)


class _TemplateDialog(_CenteredDialog):
    """AI 提示词模板管理：列表 + 编辑 + 设为启用 + 删除"""

    def __init__(self, parent, page):
        super().__init__(parent)
        self.page = page
        self.setWindowTitle("AI 提示词模板")
        self.setModal(True)
        _sync_dialog_top(self, parent)
        self._cur_id = None
        self._rows = []
        t = theme.current()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 14)
        lay.setSpacing(10)
        tl = QLabel("AI 提示词模板")
        tl.setStyleSheet("color: %s; font-size: 14px; font-weight: 600;" % t["text_strong"])
        lay.addWidget(tl)
        tip = QLabel("优化提示词时用「启用」的那一套；同一时刻只启用一套。")
        tip.setStyleSheet("color: %s; font-size: 12px;" % t["text_muted"])
        lay.addWidget(tip)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.cb = _Combo()
        self.cb.setFixedHeight(32)
        self.cb.currentIndexChanged.connect(self._on_pick)
        row.addWidget(self.cb, 1)
        row.addWidget(_btn("新建", self._new, "wbGhost", "add", None, 14, 32))
        self.btn_enable = _btn("设为启用", self._enable, "wbGhost", None, None, 15, 32)
        row.addWidget(self.btn_enable)
        self.btn_del = _btn("删除", self._del, "wbDangerOutline", "delete", None, 14, 32)
        row.addWidget(self.btn_del)
        lay.addLayout(row)

        cap = QLabel("模板名称")
        cap.setStyleSheet("color: %s; font-size: 12px; font-weight: 600;" % t["text_strong"])
        lay.addWidget(cap)
        self.ed_name = QLineEdit()
        self.ed_name.setFixedHeight(34)
        lay.addWidget(self.ed_name)
        cap2 = QLabel("系统提示词（发给 AI 的行为规范）")
        cap2.setStyleSheet("color: %s; font-size: 12px; font-weight: 600;" % t["text_strong"])
        lay.addWidget(cap2)
        self.ed_prompt = QPlainTextEdit()
        self.ed_prompt.setFixedHeight(230)
        lay.addWidget(self.ed_prompt)
        btns = QHBoxLayout()
        btns.addStretch(1)
        c = QPushButton("取消")
        c.clicked.connect(self.reject)
        s = QPushButton("保存模板")
        s.setDefault(True)
        s.clicked.connect(self._save)
        btns.addWidget(c)
        btns.addWidget(s)
        lay.addLayout(btns)
        _style_dialog(self)
        self.resize(560, 520)
        self._reload()

    def _reload(self):
        self._rows = ps.list_ai_templates()
        self.cb.blockSignals(True)
        self.cb.clear()
        for r in self._rows:
            self.cb.addItem(("[启用] " if r["enabled"] else "") + r["name"], r["id"])
        self.cb.blockSignals(False)
        if self._rows:
            idx = 0
            if self._cur_id is not None:
                i = self.cb.findData(self._cur_id)
                if i >= 0:
                    idx = i
            self.cb.setCurrentIndex(idx)
            self._on_pick(idx)
        else:
            self._cur_id = None
            self.ed_name.clear(); self.ed_prompt.clear()

    def _on_pick(self, idx):
        if idx < 0 or idx >= len(self._rows):
            return
        r = self._rows[idx]
        self._cur_id = r["id"]
        self.ed_name.setText(r["name"])
        self.ed_prompt.setPlainText(r["system_prompt"] or "")
        self.btn_enable.setEnabled(not r["enabled"])
        self.btn_del.setEnabled(True)

    def _new(self):
        self._cur_id = 0  # 0 = 新建
        self.ed_name.clear()
        self.ed_prompt.setPlainText(ps.DEFAULT_OPTIMIZE_TEMPLATE)
        self.btn_enable.setEnabled(False)
        self.btn_del.setEnabled(False)
        self.ed_name.setFocus()

    def _save(self):
        name = self.ed_name.text().strip()
        if not name:
            self.ed_name.setFocus()
            return
        tid = self._cur_id if self._cur_id else None
        new_id = ps.save_ai_template(tid, name, self.ed_prompt.toPlainText().strip(), "optimize", 1)
        if tid is None and len(ps.list_ai_templates()) == 1:
            ps.set_active_ai_template(new_id)
        self._cur_id = new_id
        self._reload()

    def _enable(self):
        if self._cur_id:
            ps.set_active_ai_template(self._cur_id)
            self._reload()

    def _del(self):
        if not self._cur_id:
            return
        tpl = ps.get_ai_template(self._cur_id)
        if tpl is None:
            return
        if not _confirm(self, "删除模板", "删除模板「%s」？" % tpl["name"]):
            return
        ps.delete_ai_template(self._cur_id)
        self._cur_id = None
        self._reload()


class _RoleSaveDialog(_CenteredDialog):
    """保存角色弹窗：录入角色名（必填）和备注，点确定才保存"""

    def __init__(self, parent, name="", note=""):
        super().__init__(None, Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        top = parent.window() if parent is not None else None
        self.setParent(top)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("保存角色")
        self.setModal(True)
        t = theme.current()
        wrap = QFrame()
        wrap.setObjectName("wbDlgPanel")
        _drop_shadow(wrap)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 16, 16, 20)
        outer.addWidget(wrap)
        lay = QVBoxLayout(wrap)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(10)

        head = QHBoxLayout()
        ic = _icon_label("save", t["accent_text"], 16)
        ibox = QFrame()
        ibox.setFixedSize(28, 28)
        ibl = QVBoxLayout(ibox)
        ibl.setContentsMargins(0, 0, 0, 0)
        ibl.addWidget(ic, 0, Qt.AlignmentFlag.AlignCenter)
        ibox.setStyleSheet("background: %s; border-radius: 8px;" % t["accent_soft"])
        head.addWidget(ibox)
        lb = QLabel("保存角色")
        lb.setStyleSheet("color: %s; font-size: 15px; font-weight: 600;" % t["text_strong"])
        head.addWidget(lb)
        head.addStretch(1)
        close = QPushButton()
        close.setObjectName("wbClose")
        close.setFixedSize(28, 28)
        close.setCursor(Qt.CursorShape.PointingHandCursor)
        _icon_btn_set_style(close, "close", t["text"], 16)
        close.clicked.connect(self.reject)
        head.addWidget(close)
        lay.addLayout(head)

        cap = QLabel('角色名 <span style="color:%s;">*</span>' % t["danger"])
        cap.setStyleSheet("color: %s; font-size: 12px; font-weight: 600;" % t["text_strong"])
        lay.addWidget(cap)
        self.ed_name = QLineEdit(name or "")
        self.ed_name.setPlaceholderText("如：角色6-银发")
        self.ed_name.setFixedHeight(36)
        lay.addWidget(self.ed_name)

        cap2 = QLabel("备注")
        cap2.setStyleSheet("color: %s; font-size: 12px; font-weight: 600;" % t["text_strong"])
        lay.addWidget(cap2)
        self.ed_note = QPlainTextEdit(note or "")
        self.ed_note.setPlaceholderText("可选备注，方便以后找")
        self.ed_note.setFixedHeight(70)
        lay.addWidget(self.ed_note)

        self.lb_err = QLabel("")
        self.lb_err.setStyleSheet("color: %s; font-size: 11px;" % t["danger"])
        lay.addWidget(self.lb_err)

        row = QHBoxLayout()
        row.addStretch(1)
        cancel = QPushButton("取消")
        cancel.clicked.connect(self.reject)
        ok = QPushButton("确定保存")
        ok.setDefault(True)
        ok.clicked.connect(self._accept)
        row.addWidget(cancel)
        row.addWidget(ok)
        lay.addLayout(row)

        _style_dialog(self)
        self.setStyleSheet(self.styleSheet() + """
QPushButton#wbClose {{ background: transparent; border: none; border-radius: 7px; padding: 0; }}
QPushButton#wbClose:hover {{ background: %s; }}
QFrame#wbDlgPanel {{ background: %s; border: 1px solid %s; border-radius: 12px; }}
""" % (t["row_hover"], t["panel"], t["card_border"]))
        _sync_dialog_top(self, top)
        self.resize(480, self.sizeHint().height())
        for _w in [wrap, lb, cap, cap2]:
            _w.mousePressEvent = lambda e, _d=self: _dlg_start_drag(_d, e)
            _w.mouseMoveEvent = lambda e, _d=self: _dlg_do_drag(_d, e)
            _w.mouseReleaseEvent = lambda e, _d=self: _dlg_end_drag(_d, e)
        self.ed_name.setFocus()
        self.ed_name.selectAll()

    def name(self):
        return self.ed_name.text().strip()

    def note(self):
        return self.ed_note.toPlainText().strip()

    def _accept(self):
        if not self.name():
            self.lb_err.setText("请先填写角色名")
            self.ed_name.setFocus()
            return
        self.lb_err.setText("")
        self.accept()


class _ImagePreview(_CenteredDialog):
    """参考图放大预览：自适应屏幕、滚轮 / 滑块缩放、可拖动、Esc 关闭"""

    def __init__(self, parent, path, title=""):
        super().__init__(parent)
        self.setWindowTitle(title or "图片预览")
        self.setModal(False)
        self._path = path
        # 先读成 QImage 再转 QPixmap，兼容路径里的中文
        img = QImage(path)
        self._pm = QPixmap.fromImage(img) if not img.isNull() else QPixmap()
        self._scale = 1.0
        self._drag = None
        _sync_dialog_top(self, parent)
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, False)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 10)
        lay.setSpacing(8)
        scr = QApplication.primaryScreen().availableGeometry() if QApplication.primaryScreen() else None
        max_w = int((scr.width() if scr else 1280) * 0.72)
        max_h = int((scr.height() if scr else 800) * 0.72)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(False)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.scroll.setObjectName("wbPreviewScroll")
        self.canvas = QLabel()
        self.canvas.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.canvas.setObjectName("wbPreviewCanvas")
        if not self._pm.isNull():
            fit = min(max_w / max(1, self._pm.width()), max_h / max(1, self._pm.height()), 1.0)
            self._fit_w = int(self._pm.width() * fit)
            self._fit_h = int(self._pm.height() * fit)
            self._scale = 1.0
            self.canvas.setFixedSize(self._fit_w, self._fit_h)
            self._apply_scale()
        else:
            self.canvas.setText("图片无法加载")
            self.canvas.setMinimumSize(320, 220)
        self.canvas.setCursor(Qt.CursorShape.OpenHandCursor)
        self.canvas.mousePressEvent = self._press
        self.canvas.mouseMoveEvent = self._move
        self.canvas.mouseReleaseEvent = self._release
        self.scroll.setWidget(self.canvas)
        self.scroll.setFixedSize(self._fit_w + 8 if not self._pm.isNull() else 360,
                                 self._fit_h + 8 if not self._pm.isNull() else 260)
        self.scroll.wheelEvent = self._scroll_wheel
        lay.addWidget(self.scroll, 1)

        bar = QHBoxLayout()
        bar.setSpacing(6)
        self.lb_info = QLabel("")
        self.lb_info.setObjectName("wbMuted")
        bar.addWidget(self.lb_info, 1)
        bar.addWidget(_btn("−", lambda: self._zoom(0.8), "wbInline", None, None, 14, 26))
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(20, 400)
        self.slider.setValue(100)
        self.slider.setFixedWidth(140)
        self.slider.valueChanged.connect(lambda v: self._set_zoom(v / 100.0))
        bar.addWidget(self.slider)
        bar.addWidget(_btn("+", lambda: self._zoom(1.25), "wbInline", None, None, 14, 26))
        bar.addWidget(_btn("适应窗口", self._fit, "wbInline", None, None, 14, 26))
        bar.addWidget(_btn("原始大小", self._actual, "wbInline", None, None, 14, 26))
        lay.addLayout(bar)
        self._apply_text()

        # 打开后居中到父窗口（showEvent 里再按真实外框校正一次）
        self._fixed_size = True
        self._center_ref = parent.window() if parent is not None else None
        center_dialog(self, self._center_ref)

    def _apply_scale(self):
        if self._pm.isNull():
            return
        w = max(1, int(self._pm.width() * self._scale))
        h = max(1, int(self._pm.height() * self._scale))
        # 窗口不跟着画布撑大：画布比可视区大时在滚动区里滚动（否则放大后窗口会越长越大）
        self.canvas.setFixedSize(w, h)
        self.canvas.setPixmap(self._pm.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio,
                                              Qt.TransformationMode.SmoothTransformation))

    def _apply_text(self):
        if self._pm.isNull():
            return
        self.lb_info.setText("%s  ·  %d×%d  ·  %d%%" % (os.path.basename(self._path), self._pm.width(),
                                                       self._pm.height(), round(self._scale * 100)))

    def _set_zoom(self, s):
        s = max(0.2, min(4.0, float(s)))
        self._scale = s
        self.slider.blockSignals(True)
        self.slider.setValue(int(round(s * 100)))
        self.slider.blockSignals(False)
        self._apply_scale()
        self._apply_text()

    def _zoom(self, f):
        self._set_zoom(self._scale * f)

    def _fit(self):
        self._set_zoom(1.0)

    def _actual(self):
        if self._pm.isNull():
            return
        self._set_zoom(1.0 / max(1e-6, self._fit_w / max(1, self._pm.width())))

    def _press(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self.canvas.setCursor(Qt.CursorShape.ClosedHandCursor)

    def _move(self, e):
        if self._drag is not None and e.buttons() & Qt.MouseButton.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag)

    def _release(self, e):
        self._drag = None
        self.canvas.setCursor(Qt.CursorShape.OpenHandCursor)

    def _scroll_wheel(self, e):
        # 滚轮缩放而不是滚动（滚轮事件发给滚动区视口，所以拦在这里）
        self.wheelEvent(e)

    def wheelEvent(self, e):
        dy = e.angleDelta().y()
        if dy:
            self._zoom(1.1 if dy > 0 else 1 / 1.1)
            e.accept()


def _msg_box(parent, title, text):
    """提示框（工作台置顶时跟着置顶，否则普通弹窗）"""
    t = theme.current()
    d = _CenteredDialog(parent)
    d.setWindowTitle(title)
    d.setModal(True)
    _sync_dialog_top(d, parent)
    lay = QVBoxLayout(d)
    lay.setContentsMargins(20, 18, 20, 16)
    lay.setSpacing(8)
    tl = QLabel(title)
    tl.setStyleSheet("color: %s; font-size: 15px; font-weight: 600;" % t["text_strong"])
    lay.addWidget(tl)
    ml = QLabel(str(text))
    ml.setWordWrap(True)
    ml.setStyleSheet("color: %s; font-size: 13px;" % t["text"])
    lay.addWidget(ml)
    row = QHBoxLayout()
    row.addStretch(1)
    ok = QPushButton("知道了")
    ok.setDefault(True)
    ok.clicked.connect(d.accept)
    row.addWidget(ok)
    lay.addLayout(row)
    _style_dialog(d)
    d.resize(400, d.sizeHint().height())
    run_dialog(d)
