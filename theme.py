# -*- coding: utf-8 -*-
"""软件风格主题：白色亚克力（默认）/ 黑色亚克力。

配色 token 借自 CatNap! 的 Win11 Fluent 分层规范（surface_lowest → surface_highest），
强调色统一是蓝色系，和桌宠原本的蓝白风格一致；黑色亚克力换成 Win11 暗色强调色 #60CDFF。
界面 QSS 由 generate_qss() 从当前主题生成，换主题时只需重新 setStyleSheet。
"""
from __future__ import annotations

THEMES = {
    "white_acrylic": {
        "id": "white_acrylic",
        "name": "白色亚克力",
        "desc": "Win11 白色 Mica，白色卡片 + 蓝色强调",
        "dark": False,
        "surface_lowest": "#f4f6fb",
        "surface_low": "#fafbfe",
        "surface": "#ffffff",
        "surface_high": "#ffffff",
        "surface_highest": "#eef1f6",
        "panel": "#ffffff",
        "panel_border": "#e6eaf2",
        "card": "#ffffff",
        "card_border": "#e9edf5",
        "hair": "#eef1f6",
        "text": "#22252b",
        "text_strong": "#1a1a1a",
        "text_muted": "#98a0b3",
        "text_dim": "#9aa1b1",
        "accent": "#5686fe",
        "accent_hover": "#4575ed",
        "accent_pressed": "#3a66d9",
        "on_accent": "#ffffff",
        "accent_soft": "#eef3ff",
        "accent_text": "#3a66d9",
        "input_bg": "#fafbfe",
        "input_border": "#e6eaf2",
        "track_off": "#d9dee9",
        "toggle_knob": "#ffffff",
        "row_hover": "#f4f7fd",
        "divider": "#f0f3f8",
        "menu_bg": "#ffffff",
        "menu_border": "#e6eaf2",
        "menu_selected_bg": "#eef3ff",
        "menu_selected_text": "#3a66d9",
        "menu_text": "#2a2e37",
        "bubble_top": "#ffffff",
        "bubble_bottom": "#f1f7ff",
        "bubble_border": "#d8e6f6",
        "bubble_inner_top": "#fcfcfe",
        "bubble_inner_bottom": "#f0f2f8",
        "bubble_inner_border": "#e1e5ee",
        "notice_top": "#ffffff",
        "notice_bottom": "#eaf4ff",
        "notice_border": "#c6dbf7",
        "shadow": (28, 58, 110),
        "task_card": "#ffffff",
        "task_card_hover": "#ffffff",
        "task_border": "#d3dcec",
        "task_border_hover": "#b9cdf3",
        "task_row": "#f5faff",
        "task_row_hover": "#ffffff",
        "task_row_border": "#dce8fb",
        "task_badge": "#ff5a5f",
        "scroll": "#d7dfec",
        "scroll_hover": "#c3cee0",
        "log_bg": "#fafbfe",
        "log_border": "#e9edf5",
        "seg_bg": "#f1f4fa",
        "seg_text": "#6b7280",
        "seg_checked_bg": "#ffffff",
        "seg_checked_text": "#3a66d9",
        "ghost_hover": "#eef3ff",
        "close_hover_bg": "#f3f5f9",
        "close_hover_text": "#4b5563",
        "primary_disabled_bg": "#dbe3f5",
        "seg_active": "#ffffff",
        "danger": "#d93025",
        "danger_soft": "#fdecec",
        "dashed": "#dde3ee",
    },
    "black_acrylic": {
        "id": "black_acrylic",
        "name": "黑色亚克力",
        "desc": "Win11 暗色亚克力，深色菜单 + 青色强调",
        "dark": True,
        "surface_lowest": "#0e0e0e",
        "surface_low": "#171718",
        "surface": "#202020",
        "surface_high": "#262626",
        "surface_highest": "#303030",
        "panel": "#1a1a1b",
        "panel_border": "#3e484e",
        "card": "#202020",
        "card_border": "#2e2e2e",
        "hair": "#2e2e2e",
        "text": "#e5e2e1",
        "text_strong": "#f3f1f0",
        "text_muted": "#a0abb2",
        "text_dim": "#889299",
        "accent": "#60cdff",
        "accent_hover": "#7bd7ff",
        "accent_pressed": "#4fbee8",
        "on_accent": "#003548",
        "accent_soft": "rgba(96, 205, 255, 0.14)",
        "accent_text": "#60cdff",
        "input_bg": "#0e0e0e",
        "input_border": "#3e484e",
        "track_off": "#4a4a4a",
        "toggle_knob": "#e5e2e1",
        "row_hover": "#24343c",
        "divider": "#2e2e2e",
        "menu_bg": "#262626",
        "menu_border": "#4e5a61",
        "menu_selected_bg": "#24343c",
        "menu_selected_text": "#b4e4ff",
        "menu_text": "#e5e2e1",
        "bubble_top": "#262626",
        "bubble_bottom": "#1c1c1d",
        "bubble_border": "#3e484e",
        "bubble_inner_top": "#2b2b2c",
        "bubble_inner_bottom": "#1e1e1f",
        "bubble_inner_border": "#3a3a3b",
        "notice_top": "#262626",
        "notice_bottom": "#1a2a33",
        "notice_border": "#3e5a66",
        "shadow": (0, 0, 0),
        "task_card": "#202020",
        "task_card_hover": "#262626",
        "task_border": "#3e484e",
        "task_border_hover": "#4e5a61",
        "task_row": "rgba(255, 255, 255, 0.06)",
        "task_row_hover": "#2a2a2b",
        "task_row_border": "#3e484e",
        "task_badge": "#ff5a5f",
        "scroll": "#3a3a3a",
        "scroll_hover": "#4a4a4a",
        "log_bg": "#171718",
        "log_border": "#2e2e2e",
        "seg_bg": "#171718",
        "seg_text": "#a0abb2",
        "seg_checked_bg": "#303030",
        "seg_checked_text": "#60cdff",
        "ghost_hover": "#24343c",
        "close_hover_bg": "#2a2a2b",
        "close_hover_text": "#e5e2e1",
        "primary_disabled_bg": "#303030",
        "seg_active": "#303030",
        "danger": "#f28b82",
        "danger_soft": "#3b2020",
        "dashed": "#3e484e",
    },
}

DEFAULT_THEME = "white_acrylic"
_current = THEMES[DEFAULT_THEME]


def theme_ids():
    return list(THEMES)


def get_theme(theme_id=None):
    if not theme_id:
        return THEMES[DEFAULT_THEME]
    return THEMES.get(theme_id, THEMES[DEFAULT_THEME])


def set_current_theme(theme_id):
    global _current
    _current = get_theme(theme_id)
    return _current


def current():
    return _current


def is_dark():
    return bool(_current.get("dark"))


def label_list():
    return [(tid, t["name"]) for tid, t in THEMES.items()]


def _qss_settings(t):
    return f"""
QDialog {{ background: transparent; font-family: "Microsoft YaHei UI"; }}
QFrame#panel {{
    background: {t["panel"]};
    border: 1px solid {t["panel_border"]};
    border-radius: 14px;
}}
QLabel#title {{ color: {t["text_strong"]}; font-size: 15px; font-weight: 600; }}
QPushButton#tab {{
    border: none; background: transparent; color: {t["text_muted"]};
    font-size: 13px; padding: 5px 8px 7px 8px;
    border-bottom: 2px solid transparent;
}}
QPushButton#tab:hover {{ color: {t["text"]}; }}
QPushButton#tab:checked {{
    color: {t["accent_text"]}; border-bottom: 2px solid {t["accent"]}; font-weight: 600;
}}
QLabel#chip {{
    background: {t["accent_soft"]}; color: {t["accent_text"]};
    border-radius: 7px; padding: 3px 9px; font-size: 12px;
}}
QLabel#cmd {{
    background: {t["input_bg"]}; border: 1px solid {t["card_border"]}; border-radius: 8px;
    padding: 7px 9px; color: {t["text_muted"]}; font-size: 11px;
    font-family: Consolas, "Courier New", monospace;
}}
QLabel#section {{ color: {t["text_muted"]}; font-size: 12px; }}
QLabel#rowTitle {{ color: {t["text"]}; font-size: 13px; }}
QLabel#rowDesc {{ color: {t["text_dim"]}; font-size: 11px; }}
QFrame#card {{ background: {t["card"]}; border: 1px solid {t["card_border"]}; border-radius: 12px; }}
QFrame#extCard {{ background: {t["card"]}; border: 1px solid {t["card_border"]}; border-radius: 12px; }}
QFrame#extCard:hover {{ border-color: {t["accent"]}; background: {t["surface_high"]}; }}
QLabel#chevron {{ color: {t["text_dim"]}; font-size: 16px; }}
QLabel#extTitle {{ color: {t["text"]}; font-size: 13px; }}
QPlainTextEdit#testerLog, QPlainTextEdit#testerText {{
    background: {t["input_bg"]}; border: 1px solid {t["card_border"]}; border-radius: 9px;
    padding: 6px 8px; color: {t["text"]}; font-size: 12px;
}}
QPlainTextEdit#testerLog {{ font-family: Consolas, "Courier New", monospace; font-size: 11px; }}
QPlainTextEdit#testerText QScrollBar:vertical {{
    background: transparent; width: 8px; margin: 3px 2px 3px 0;
}}
QPlainTextEdit#testerText QScrollBar::handle:vertical {{
    background: {t["scroll"]}; border-radius: 4px; min-height: 18px;
}}
QPlainTextEdit#testerText QScrollBar::handle:vertical:hover {{ background: {t["scroll_hover"]}; }}
QPlainTextEdit#testerText QScrollBar::add-line:vertical,
QPlainTextEdit#testerText QScrollBar::sub-line:vertical {{ height: 0; }}
QPlainTextEdit#testerText QScrollBar::add-page:vertical,
QPlainTextEdit#testerText QScrollBar::sub-page:vertical {{ background: transparent; }}
QPushButton#tester {{
    border: 1px solid {t["input_border"]}; background: {t["card"]}; color: {t["accent_text"]};
    font-size: 12px; border-radius: 8px; padding: 7px 10px;
}}
QPushButton#tester:hover {{ background: {t["accent_soft"]}; }}
QPushButton#tester:disabled {{ color: {t["text_dim"]}; border-color: {t["hair"]}; }}
QFrame#seg {{ background: {t["seg_bg"]}; border-radius: 9px; }}
QFrame#seg QPushButton {{
    border: none; background: transparent; color: {t["seg_text"]};
    font-size: 13px; border-radius: 7px;
}}
QFrame#seg QPushButton:hover {{ color: {t["accent_text"]}; }}
QFrame#seg QPushButton:checked {{ background: {t["seg_checked_bg"]}; color: {t["seg_checked_text"]}; font-weight: 600; }}
QLineEdit#key {{
    border: 1px solid {t["input_border"]}; border-radius: 9px; padding: 8px 10px;
    font-size: 13px; color: {t["text"]}; background: {t["input_bg"]};
}}
QLineEdit#key:focus {{ border-color: {t["accent"]}; background: {t["surface"]}; }}
QLineEdit {{
    border: 1px solid {t["input_border"]}; border-radius: 8px; padding: 6px 9px;
    font-size: 13px; color: {t["text"]}; background: {t["input_bg"]};
    selection-background-color: {t["accent"]}; selection-color: {t["on_accent"]};
    placeholder-text-color: {t["text_dim"]};
}}
QLineEdit:focus {{ border-color: {t["accent"]}; background: {t["surface"]}; }}
QPlainTextEdit {{
    background: {t["input_bg"]}; border: 1px solid {t["input_border"]}; border-radius: 8px;
    color: {t["text"]}; font-size: 13px;
    selection-background-color: {t["accent"]}; selection-color: {t["on_accent"]};
}}
QPlainTextEdit:focus {{ border-color: {t["accent"]}; }}
QLabel {{ color: {t["text"]}; background: transparent; }}
QCheckBox {{ color: {t["text"]}; }}
QCheckBox::indicator {{
    width: 14px; height: 14px; border-radius: 4px;
    border: 1px solid {t["input_border"]}; background: {t["input_bg"]};
}}
QCheckBox::indicator:checked {{ background: {t["accent"]}; border-color: {t["accent"]}; }}
QComboBox#key {{
    border: 1px solid {t["input_border"]}; border-radius: 9px; padding: 6px 10px;
    font-size: 13px; color: {t["text"]}; background: {t["input_bg"]};
}}
QComboBox#key:focus {{ border-color: {t["accent"]}; background: {t["surface"]}; }}
QComboBox#key::drop-down {{ border: none; width: 24px; }}
QComboBox#key QAbstractItemView {{
    background: {t["menu_bg"]}; border: 1px solid {t["menu_border"]}; border-radius: 8px;
    padding: 4px; outline: none;
    selection-background-color: {t["menu_selected_bg"]}; selection-color: {t["menu_selected_text"]};
}}
QPushButton#close {{
    border: none; background: transparent; color: {t["text_dim"]};
    font-size: 14px; border-radius: 7px;
}}
QPushButton#close:hover {{ background: {t["close_hover_bg"]}; color: {t["close_hover_text"]}; }}
QPushButton#primary {{
    border: none; background: {t["accent"]}; color: {t["on_accent"]};
    font-size: 13px; font-weight: 600; border-radius: 9px; padding: 9px 22px;
}}
QPushButton#primary:hover {{ background: {t["accent_hover"]}; }}
QPushButton#primary:pressed {{ background: {t["accent_pressed"]}; }}
QPushButton#ghost {{
    border: none; background: transparent; color: {t["accent_text"]};
    font-size: 12px; padding: 4px 8px; border-radius: 7px;
}}
QPushButton#ghost:hover {{ background: {t["ghost_hover"]}; }}
"""


def _qss_log(t):
    return f"""
QListWidget {{
    background: {t["log_bg"]}; border: 1px solid {t["log_border"]}; border-radius: 10px;
    font-size: 12px; outline: none; color: {t["text"]};
}}
QListWidget::item {{ padding: 6px 8px; border-radius: 7px; color: {t["text"]}; }}
QListWidget::item:hover {{ background: {t["row_hover"]}; }}
QListWidget::item:selected {{ background: {t["accent_soft"]}; color: {t["accent_text"]}; }}
QPushButton#logBtn {{
    border: 1px solid {t["input_border"]}; background: {t["card"]}; color: {t["accent_text"]};
    font-size: 12px; border-radius: 8px; padding: 6px 12px;
}}
QPushButton#logBtn:hover {{ background: {t["accent_soft"]}; }}
QPushButton#logTab {{
    border: none; background: {t["seg_bg"]}; color: {t["seg_text"]};
    font-size: 12px; border-radius: 8px; padding: 5px 12px;
}}
QPushButton#logTab:hover {{ color: {t["accent_text"]}; }}
QPushButton#logTab:checked {{ background: {t["accent_soft"]}; color: {t["accent_text"]}; font-weight: 600; }}
QPushButton#sideTab {{
    border: none; background: transparent; color: {t["text"]};
    font-size: 13px; text-align: left; padding: 0 12px; border-radius: 8px;
}}
QPushButton#sideTab:hover {{ background: {t["row_hover"]}; }}
QPushButton#sideTab:checked {{ background: {t["accent_soft"]}; color: {t["accent_text"]}; font-weight: 600; }}
"""


def _qss_menu(t):
    return f"""
QMenu {{
    background: {t["menu_bg"]};
    border: 1px solid {t["menu_border"]};
    border-radius: 10px;
    padding: 6px;
    font-family: "Microsoft YaHei UI";
}}
QMenu::item {{
    background: transparent;
    color: {t["menu_text"]};
    font-size: 13px;
    padding: 7px 24px 7px 14px;
    border-radius: 7px;
    margin: 1px 0px;
}}
QMenu::item:selected {{ background: {t["menu_selected_bg"]}; color: {t["menu_selected_text"]}; }}
QMenu::item:disabled {{ color: {t["text_dim"]}; }}
QMenu::separator {{ height: 1px; background: {t["divider"]}; margin: 5px 8px; }}
"""


def _qss_bubble(t):
    return f"""
QLabel#badge {{
    background: {t["accent"]}; color: {t["on_accent"]}; font-size: 11px;
    border-radius: 9px; padding: 3px 9px;
}}
QLabel#from {{ color: {t["text_strong"]}; font-size: 12px; font-weight: 600; }}
QLabel#time {{ color: {t["text_dim"]}; font-size: 11px; }}
QLabel#fileIcon {{
    background: {t["accent_soft"]}; border: 1px solid {t["bubble_border"]}; border-radius: 8px;
    color: {t["accent_text"]}; font-size: 10px; font-weight: 600;
}}
QLabel#fileName {{ color: {t["text_strong"]}; font-size: 12px; font-weight: 600; }}
QLabel#fileSize {{ color: {t["text_dim"]}; font-size: 11px; }}
QFrame#attachBox {{
    background: {t["task_row"]};
    border: 1px solid {t["task_row_border"]}; border-radius: 10px;
}}
QPushButton#openBtn {{
    background: {t["accent"]}; color: {t["on_accent"]}; border: none;
    border-radius: 8px; font-size: 12px; padding: 6px 14px;
}}
QPushButton#openBtn:hover {{ background: {t["accent_hover"]}; }}
QPushButton#openBtn:pressed {{ background: {t["accent_pressed"]}; }}
QPushButton#confirmBtn {{
    background: {t["card"]}; color: {t["accent_text"]}; border: 1px solid {t["bubble_border"]};
    border-radius: 9px; font-size: 12px; padding: 5px 16px;
}}
QPushButton#confirmBtn:hover {{ background: {t["accent_soft"]}; }}
QPushButton#confirmBtn:pressed {{ background: {t["accent_soft"]}; }}
QPushButton#allReadBtn {{
    background: {t["accent"]}; color: {t["on_accent"]}; border: none;
    border-radius: 9px; font-size: 12px; padding: 5px 14px;
}}
QPushButton#allReadBtn:hover {{ background: {t["accent_hover"]}; }}
QPushButton#allReadBtn:pressed {{ background: {t["accent_pressed"]}; }}
QFrame#taskBox {{
    background: {t["task_row"]};
    border: 1px solid {t["task_row_border"]}; border-radius: 10px;
}}
QLabel#taskCap {{ color: {t["accent_text"]}; font-size: 11px; font-weight: 600; }}
QLabel#taskText {{ color: {t["text"]}; font-size: 12px; }}
"""


def _qss_task(t):
    return f"""
QLabel#taskTitle {{ color: {t["text_strong"]}; font-size: 14px; font-weight: 600; }}
QLabel#taskCount {{
    background: {t["accent"]}; color: {t["on_accent"]};
    border-radius: 8px; padding: 1px 7px; font-size: 11px; font-weight: 600;
}}
QFrame#taskRow {{
    background: {t["task_row"]};
    border: 1px solid {t["task_row_border"]}; border-radius: 10px;
}}
QFrame#taskRow:hover {{ background: {t["task_row_hover"]}; border-color: {t["task_row_border"]}; }}
QLabel#taskRowText {{ color: {t["text"]}; font-size: 12px; }}
QLabel#taskRowMeta {{ color: {t["text_dim"]}; font-size: 11px; }}
QPushButton#taskDone {{
    background: {t["card"]}; color: {t["accent_text"]}; border: 1px solid {t["bubble_border"]};
    border-radius: 8px; font-size: 11px; padding: 4px 11px;
}}
QPushButton#taskDone:hover {{ background: {t["accent_soft"]}; border-color: {t["accent"]}; }}
QPushButton#taskDone:pressed {{ background: {t["accent_soft"]}; }}
QPushButton#taskClose {{
    border: none; background: transparent; color: {t["text_dim"]};
    font-size: 13px; border-radius: 7px;
}}
QPushButton#taskClose:hover {{ background: {t["accent_soft"]}; color: {t["accent_text"]}; }}
QLabel#taskEmpty {{ color: {t["text_dim"]}; font-size: 12px; }}
QLabel#taskHint {{ color: {t["text_dim"]}; font-size: 11px; }}
QFrame#taskRule {{ background: {t["card_border"]}; border: none; }}
QPushButton#taskAll {{
    border: none; background: transparent; color: {t["accent_text"]};
    font-size: 11px; padding: 3px 7px; border-radius: 6px;
}}
QPushButton#taskAll:hover {{ background: {t["accent_soft"]}; }}
QScrollArea, QScrollArea > QWidget, QScrollArea > QWidget > QWidget {{
    background: transparent; border: none;
}}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px 0; }}
QScrollBar::handle:vertical {{ background: {t["scroll"]}; border-radius: 4px; min-height: 18px; }}
QScrollBar::handle:vertical:hover {{ background: {t["scroll_hover"]}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
"""


def _qss_chat(t):
    return f"""
QDialog {{ background: transparent; font-family: "Microsoft YaHei UI"; }}
QFrame#panel {{ background: {t["panel"]}; border: 1px solid {t["panel_border"]}; border-radius: 14px; }}
QLabel#title {{ color: {t["text_strong"]}; font-size: 14px; font-weight: 600; }}
QLabel#me {{
    background: {t["accent"]}; color: {t["on_accent"]}; border-radius: 11px;
    padding: 7px 11px; font-size: 13px;
}}
QLabel#pet {{
    background: {t["seg_bg"]}; color: {t["text"]}; border-radius: 11px;
    padding: 7px 11px; font-size: 13px;
}}
QLabel#sys {{ color: {t["text_dim"]}; font-size: 11px; }}
QLineEdit#chatIn {{
    border: 1px solid {t["input_border"]}; border-radius: 16px; padding: 7px 12px;
    font-size: 13px; color: {t["text"]}; background: {t["input_bg"]};
}}
QLineEdit#chatIn:focus {{ border-color: {t["accent"]}; background: {t["surface"]}; }}
QPushButton#send {{
    border: none; background: {t["accent"]}; color: {t["on_accent"]}; border-radius: 15px;
    font-size: 14px; font-weight: 600;
}}
QPushButton#send:hover {{ background: {t["accent_hover"]}; }}
QPushButton#send:disabled {{ background: {t["primary_disabled_bg"]}; color: {t["text_dim"]}; }}
QPushButton#close {{
    border: none; background: transparent; color: {t["text_dim"]};
    font-size: 13px; border-radius: 6px;
}}
QPushButton#close:hover {{ background: {t["close_hover_bg"]}; color: {t["close_hover_text"]}; }}
QPushButton#ghost {{
    border: none; background: transparent; color: {t["accent_text"]};
    font-size: 12px; padding: 3px 7px; border-radius: 6px;
}}
QPushButton#ghost:hover {{ background: {t["ghost_hover"]}; }}
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget, QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px 2px 2px 0; }}
QScrollBar::handle:vertical {{ background: {t["scroll"]}; border-radius: 4px; min-height: 20px; }}
QScrollBar::handle:vertical:hover {{ background: {t["scroll_hover"]}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
"""


def settings_qss(theme_id=None):
    return _qss_settings(theme_id if isinstance(theme_id, dict) else get_theme(theme_id))


def log_qss(theme_id=None):
    return _qss_log(theme_id if isinstance(theme_id, dict) else get_theme(theme_id))


def menu_qss(theme_id=None):
    return _qss_menu(theme_id if isinstance(theme_id, dict) else get_theme(theme_id))


def bubble_qss(theme_id=None):
    return _qss_bubble(theme_id if isinstance(theme_id, dict) else get_theme(theme_id))


def task_qss(theme_id=None):
    return _qss_task(theme_id if isinstance(theme_id, dict) else get_theme(theme_id))


def chat_qss(theme_id=None):
    return _qss_chat(theme_id if isinstance(theme_id, dict) else get_theme(theme_id))
