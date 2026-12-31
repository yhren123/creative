# -*- coding: utf-8 -*-
"""翻译浮窗：不挡主界面、可拖动，右上角钉子点了才置顶。

上：输入框（任意语言）；下：译文；语言下拉默认「自动 → 中文」，支持英/日/中互换；
按钮「翻译」走当前 AI 配置（ai.chat），没配 Key 时给一句提示。
窗口无边框，标题条可拖，右上角「✕」关闭；再次从工作台/托盘打开时复用同一个实例。
"""
from __future__ import annotations

import threading

from PySide6.QtCore import Qt, Signal, QObject
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                               QPlainTextEdit, QComboBox, QFrame)


class _Sig(QObject):
    done = Signal(str, bool)     # (text, ok)


class TranslateFloat(QWidget):
    """翻译浮窗，只由托盘右键开关，位置记住"""

    visibilityChanged = Signal(bool)

    LANGS = [("自动 → 中文", "auto", "zh"),
             ("中文 → English", "zh", "en"),
             ("English → 中文", "en", "zh"),
             ("中文 → 日本語", "ja", "zh"),
             ("日本語 → 中文", "ja", "zh")]

    def __init__(self, pet):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint)
        self.pet = pet
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("翻译")
        self._drag = None
        self._busy = False
        self._sig = _Sig(self)
        self._sig.done.connect(self._on_done)
        self._build()
        self.resize(400, 380)

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 14, 14, 14)
        outer.setSpacing(0)

        self.panel = QFrame()
        self.panel.setObjectName("tpanel")
        lay = QVBoxLayout(self.panel)
        lay.setContentsMargins(14, 10, 14, 12)
        lay.setSpacing(8)
        outer.addWidget(self.panel)

        head = QHBoxLayout()
        head.setSpacing(6)
        title = QLabel("翻译")
        title.setObjectName("ttitle")
        head.addWidget(title)
        head.addStretch(1)
        self.btn_pin = QPushButton()
        self.btn_pin.setObjectName("tpin")
        self.btn_pin.setCheckable(True)
        self.btn_pin.setFixedSize(26, 26)
        self.btn_pin.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_pin.setToolTip("置顶窗口")
        self.btn_pin.toggled.connect(self._on_pin)
        head.addWidget(self.btn_pin)
        close = QPushButton("✕")
        close.setObjectName("tclose")
        close.setFixedSize(24, 24)
        close.setCursor(Qt.CursorShape.PointingHandCursor)
        close.clicked.connect(self.hide)
        head.addWidget(close)
        lay.addLayout(head)

        self.cb_lang = QComboBox()
        self.cb_lang.setObjectName("tcombo")
        for name, src, dst in self.LANGS:
            self.cb_lang.addItem(name, (src, dst))
        lay.addWidget(self.cb_lang)

        self.src = QPlainTextEdit()
        self.src.setObjectName("tinput")
        self.src.setPlaceholderText("把要翻译的文字贴进来…")
        self.src.setFixedHeight(96)
        lay.addWidget(self.src)

        row = QHBoxLayout()
        row.addStretch(1)
        self.btn_swap = QPushButton("交换")
        self.btn_swap.setObjectName("tghost")
        self.btn_swap.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_swap.clicked.connect(self._swap)
        row.addWidget(self.btn_swap)
        self.btn_go = QPushButton("翻译")
        self.btn_go.setObjectName("tprimary")
        self.btn_go.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_go.clicked.connect(self._translate)
        row.addWidget(self.btn_go)
        lay.addLayout(row)

        self.dst = QPlainTextEdit()
        self.dst.setObjectName("toutput")
        self.dst.setReadOnly(True)
        self.dst.setPlaceholderText("译文会出现在这里")
        lay.addWidget(self.dst, 1)

        self.lb_state = QLabel("")
        self.lb_state.setObjectName("tstate")
        lay.addWidget(self.lb_state)

    def apply_theme(self):
        from theme import current
        t = current()
        self.panel.setStyleSheet(f"""
        QFrame#tpanel {{
            background: {t["panel"]}; border: 1px solid {t["panel_border"]}; border-radius: 12px;
        }}
        QLabel#ttitle {{ color: {t["text_strong"]}; font-size: 13px; font-weight: 600; }}
        QLabel#tstate {{ color: {t["text_dim"]}; font-size: 11px; }}
        QPlainTextEdit#tinput, QPlainTextEdit#toutput {{
            background: {t["input_bg"]}; border: 1px solid {t["input_border"]};
            border-radius: 8px; padding: 6px 8px; color: {t["text"]}; font-size: 13px;
        }}
        QPlainTextEdit#tinput:focus {{ border-color: {t["accent"]}; }}
        QComboBox#tcombo {{
            background: {t["input_bg"]}; border: 1px solid {t["input_border"]};
            border-radius: 8px; padding: 5px 8px; color: {t["text"]}; font-size: 12px;
        }}
        QComboBox#tcombo QAbstractItemView {{
            background: {t["menu_bg"]}; color: {t["text"]};
            selection-background-color: {t["menu_selected_bg"]}; selection-color: {t["menu_selected_text"]};
        }}
        QPushButton#tprimary {{
            background: {t["accent"]}; color: {t["on_accent"]}; border: none;
            border-radius: 8px; padding: 6px 18px; font-size: 12px; font-weight: 600;
        }}
        QPushButton#tprimary:hover {{ background: {t["accent_hover"]}; }}
        QPushButton#tprimary:disabled {{ background: {t["primary_disabled_bg"]}; color: {t["text_dim"]}; }}
        QPushButton#tghost {{
            background: transparent; color: {t["accent_text"]}; border: none;
            border-radius: 7px; padding: 5px 9px; font-size: 12px;
        }}
        QPushButton#tghost:hover {{ background: {t["ghost_hover"]}; }}
        QPushButton#tghost:checked {{ background: {t["accent_soft"]}; }}
        QPushButton#tpin {{
            background: transparent; border: none; border-radius: 6px; padding: 0;
        }}
        QPushButton#tpin:hover {{ background: {t["ghost_hover"]}; }}
        QPushButton#tpin:checked {{ background: {t["accent_soft"]}; }}
        QPushButton#tclose {{
            background: transparent; color: {t["text_dim"]}; border: none; border-radius: 6px;
            font-size: 12px;
        }}
        QPushButton#tclose:hover {{ background: {t["close_hover_bg"]}; color: {t["close_hover_text"]}; }}
        """)
        self._refresh_icon()

    def _on_pin(self, on):
        on = bool(on)
        was_visible = self.isVisible()
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, on)
        if was_visible:
            self.show()
            self.raise_()
        self._refresh_icon()
        self.btn_pin.setToolTip("取消置顶" if on else "置顶窗口")

    def _refresh_icon(self):
        from theme import current
        import workbench
        t = current()
        on = self.btn_pin.isChecked()
        workbench._icon_btn_set_style(self.btn_pin, "push_pin",
                                      t["accent_text"] if on else t["text_dim"], 16)

    def _swap(self):
        src, dst = self.cb_lang.currentData()
        if src == "auto":
            src, dst = "zh", "en"
        idx = self.cb_lang.findData((dst, src))
        if idx >= 0:
            self.cb_lang.setCurrentIndex(idx)
        self.src.setPlainText(self.dst.toPlainText())
        self.dst.clear()

    def _translate(self):
        if self._busy:
            return
        text = self.src.toPlainText().strip()
        if not text:
            self.lb_state.setText("先输入要翻译的文字")
            return
        key = self.pet._ai_key() if hasattr(self.pet, "_ai_key") else ""
        if not key:
            self.lb_state.setText("先在「设置 → AI」填 API Key 才能翻译")
            return
        src, dst = self.cb_lang.currentData()
        names = {"zh": "中文", "en": "English", "ja": "日本語", "auto": "自动识别的语言"}
        system = ("你是一个翻译引擎。把用户输入翻译成%s。只输出译文，不要解释、不要加引号、不要备注。"
                  % names.get(dst, "中文"))
        if src == "auto":
            system += " 若输入本身就是%s，则翻译成 English。" % names.get(dst, "中文")
        self._busy = True
        self.btn_go.setEnabled(False)
        self.lb_state.setText("翻译中…")
        cfg = getattr(self.pet, "cfg", {}) or {}
        model = cfg.get("ai_model") or "deepseek-flash"
        provider = cfg.get("ai_provider") or "deepseek"

        def worker():
            try:
                import ai
                out, _u, dt = ai.chat(key, [{"role": "system", "content": system},
                                           {"role": "user", "content": text}],
                                      model=model, thinking=False, max_tokens=1024,
                                      temperature=0.3, timeout=30.0, provider=provider)
                self._sig.done.emit(out, True)
            except Exception as ex:
                self._sig.done.emit(str(ex), False)

        threading.Thread(target=worker, daemon=True).start()

    def _on_done(self, text, ok):
        self._busy = False
        self.btn_go.setEnabled(True)
        if ok:
            self.dst.setPlainText(text)
            self.lb_state.setText("翻译完成")
        else:
            self.lb_state.setText("翻译失败：%s" % text[:60])

    # ---- 拖动 ----
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            w = self.childAt(e.position().toPoint())
            if w is None or not w.isWidgetType() or w.objectName() not in ("tprimary", "tghost", "tclose", "tinput", "toutput", "tcombo"):
                self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._drag is not None and e.buttons() & Qt.MouseButton.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag)
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        self._drag = None
        super().mouseReleaseEvent(e)

    def popup(self):
        """显示并按上次位置摆放（默认屏幕右侧中间）"""
        self.apply_theme()
        if not self.isVisible() and hasattr(self, "_pos") and self._pos is not None:
            self.move(self._pos)
        elif not self.isVisible():
            scr = self.screen()
            from PySide6.QtWidgets import QApplication
            geo = (QApplication.primaryScreen().availableGeometry()
                   if scr is None else scr.availableGeometry())
            self.move(geo.right() - self.width() - 40, geo.top() + 120)
        self.show()
        self.raise_()
        self.activateWindow()
        self.src.setFocus()

    def showEvent(self, e):
        super().showEvent(e)
        self.visibilityChanged.emit(True)

    def hideEvent(self, e):
        super().hideEvent(e)
        self.visibilityChanged.emit(False)

    def closeEvent(self, e):
        self._pos = self.pos()
        e.ignore()
        self.hide()
