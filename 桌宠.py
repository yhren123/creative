# -*- coding: utf-8 -*-
"""
Ciallo~ —— 桌面宠物
左键单击：蹦跳 + 回嘴；按住拖拽换位置
DeepSeek 聊天的界面入口已移除，聊天逻辑保留待用（右键「设置 Key」仍可填 Key）
"""
import ctypes
import json
import math
import os
import random
import re
import socket
import subprocess
import sys
import threading
import time

import ai
import actions
import theme
import memory
import paths
from urllib.error import HTTPError, URLError
from pet_model import LIVE2D_KIND, ModelError, Pose, registry
from memory import MemoryStore
from splash import SplashScreen
from thinker import Thinker, describe_poke, describe_drop
from think_log import AILog
from PySide6.QtCore import (Qt, QTimer, QPoint, QPointF, QRect, QRectF, QTime,
                            QEvent, QPropertyAnimation, Signal)
from PySide6.QtGui import (QPainter, QPixmap, QFont, QColor, QIcon, QFontMetrics, QPalette,
                           QPolygonF, QPainterPath, QPen, QLinearGradient, QCursor)
from PySide6.QtWidgets import (QApplication, QWidget, QMenu, QSystemTrayIcon,
                               QMessageBox, QLineEdit, QLabel, QButtonGroup,
                               QAbstractButton, QHBoxLayout, QVBoxLayout,
                               QPushButton, QFrame, QDialog, QStackedWidget, QLayout,
                               QPlainTextEdit, QFileDialog, QScrollArea, QComboBox,
                               QListWidget, QListWidgetItem, QTextEdit)
try:
    import live2d_view
except Exception as _l2d_ex:      # 没装 PySide6-WebEngine 也能用普通模型
    live2d_view = None
    _LIVE2D_IMPORT_ERR = str(_l2d_ex)
else:
    _LIVE2D_IMPORT_ERR = ""



# ===== DeepSeek 配置 =====
# 实际请求走 ai.py，那里统一处理 thinking 开关和上下文裁剪
DS_MODEL = ai.DEFAULT_MODEL          # deepseek-flash（V4.1 Flash）
DS_SYSTEM = "你是桌面宠物大肥鱼，贱兮兮但可爱，每句话不超过25字，偶尔吐槽主人但别真骂人。"

if getattr(sys, "frozen", False):
    APP_DIR = os.path.dirname(sys.executable)
    BUNDLE_DIR = getattr(sys, "_MEIPASS", APP_DIR)
    PYTHONW = sys.executable
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))
    BUNDLE_DIR = APP_DIR
    PYTHONW = os.path.join(APP_DIR, ".venv", "Scripts", "pythonw.exe")
SPRITE_DIR = os.path.join(BUNDLE_DIR, "sprites")
MODELS_DIR = os.path.join(BUNDLE_DIR, "models")   # 可插拔模型包，放进去就出现在设置里
registry.configure(SPRITE_DIR, MODELS_DIR)

# 运行期数据（配置 / 任务 / 收到的文件 / AI 记忆）放用户目录，
# exe 搬到哪、换几次版本都不会丢；旧版落在 exe 同目录的数据首次启动时自动搬过去
paths.ensure_dirs()
MOVED_LEGACY = paths.migrate_legacy(APP_DIR)
CONFIG_PATH = paths.CONFIG_PATH
RECEIVED_DIR = paths.RECEIVED_DIR

MARGIN = 4
SPRITE_TOP = 8    # 帧画布自带顶部留白，这里只补一点给蹦跳
PET_H = 300       # 全身分层画布高度（169x300）

# 动作帧表：帧序列 / 每帧毫秒 / 是否循环。一次性动作播完停在末帧
ACTIONS = {
    "待机":     (("待机_01",), 0, True),
    "走动":     (("走动_01",), 0, True),      # 单帧 + 连续步态形变
    "说话":     (("待机_01",), 0, True),      # 待机底帧 + 参数化口型，避免双嘴
    "被拎起":   (("被拎起_01",), 0, True),
    "提醒":     (("提醒_02",), 0, True),
    "提醒入场": (("提醒_01", "提醒_02"), 380, False),
    "摸头":     (("摸头_01", "摸头_02"), 420, False),
    "挥手":     (("挥手_01",), 0, True),
    "叉腰":     (("叉腰_01",), 0, True),
    "生气":     (("生气_01",), 0, True),
    "害羞":     (("害羞_01",), 0, True),
    "睡觉":     (("睡觉_01",), 0, True),
}
FRAME_NAMES = sorted({f for frames, _, _ in ACTIONS.values() for f in frames})
# 分层表情只叠在头部位置正常的帧上；闭眼 / 张嘴由参数连续驱动
LAYERED_FRAMES = {"待机_01"}
FACE_MOUTH_BOX = (59, 110, 68, 119)
USE_LAYERED = True   # 全分层立绘；改成 False 回退到旧的 12 帧 + 眼嘴层

# 姿势 -> Live2D 表情 / 动作（模型里有同名项时才生效，没有就安静跳过）
LIVE2D_POSE = {
    "摸头": ("害羞", "Nod"),
    "害羞": ("害羞", "Shake"),
    "生气": ("生气", None),
    "睡觉": ("困倦", None),
    "提醒": ("惊讶", "Nod"),
    "提醒入场": ("惊讶", "Nod"),
    "叉腰": ("阴沉", None),
    "挥手": ("微笑", "Shake"),
    "被拎起": ("惊讶", None),
}

# 模型自报把握到这个数以上，就直接动手；低于这个数才回头问一句
AUTO_EXEC_MIN_CONF = 0.7
AUTO_SEND_MIN_CONF = 0.7

# 可切换的桌宠样式：对应 sprites/<name>/，由 preprocess.py 生成
# 可切换的桌宠模型：sprites/<name>/（内置立绘）与 models/<name>/（模型包）都会出现在这里，
# 目录名就是模型 id，不需要改这个文件
try:
    _ALL_SPECS = registry.list_specs()
except Exception:
    _ALL_SPECS = ()
# Live2D 是可选模块：装不装 WebEngine 都列在设置里，是否可用由 Live2DView 自己报错
STYLE_LABELS = tuple((s.id, s.label) for s in _ALL_SPECS)
LIVE2D_SPECS = tuple((s.id, s.label) for s in _ALL_SPECS if s.kind == LIVE2D_KIND)
STYLE_NAMES = tuple(s for s, _ in STYLE_LABELS) or ("style2",)
if not STYLE_LABELS:
    STYLE_LABELS = (("style2", "Q版肥鱼"),)
DEFAULT_STYLE = "style2" if "style2" in STYLE_NAMES else STYLE_NAMES[0]


class _LegacyModel:
    """USE_LAYERED = False 时的占位：绘制仍走旧的 12 帧素材，只为提供画布尺寸"""

    class _Spec:
        id = "legacy"
        label = "旧版 12 帧"

        def icon_path(self):
            return ""

    def __init__(self, height):
        self.width = 169.0
        self.height = float(height)
        self.spec = self._Spec()

    def paint(self, painter, rect, pose):
        pass

    def close(self):
        pass
POSE_HEAD = {"睡觉_01": -0.8, "害羞_01": -0.5, "摸头_01": -0.3, "摸头_02": -0.5,
             "被拎起_01": -0.3, "提醒_01": 0.3, "提醒_02": 0.4,
             "生气_01": 0.3, "挥手_01": 0.25, "叉腰_01": 0.15}
SPEED = 380.0
TICK = 20

# ---- 视线 / 平视校准 ----
# 眼睛在 169x300 画布上只有 8x6 px，瞳孔 4~6 px，所以不能"盯着鼠标"：
# 那样鼠标稍微一偏眼珠就贴死在眼白边缘，看起来像斜视。
# 这里改成「屏幕正中 = 平视」的偏移量模型：鼠标相对屏幕中心的位移决定眼球转角。
GAZE_SPAN_X = 0.38    # 归一化半径 = 半屏宽 x 该系数，越小越灵敏
GAZE_SPAN_Y = 0.40
GAZE_OFFSET_X = 0.0   # 平视微调：正值整体右移，负值整体左移
GAZE_OFFSET_Y = 0.0   # 平视微调：正值整体下移，负值整体上移

# ===== 台词表：全部放在 台词.json，改完保存即可，几秒内自动重载 =====
TEXT_PATH = os.path.join(APP_DIR, "台词.json")
TEXT_HELP = "改完保存即可，桌宠几秒内自动重新读取；每个分类里加删一行就是一条台词。"

DEFAULT_TEXTS = {
    "日常台词": [
        "梁白开，更适合国人的大硬鲸模型",
        "五梁威力，变身！",
        "七月中出ds正式版！",
        "DeepSeek已经延期，亿万鲸子必须忍耐.....",
        "我和你很聊得来，你简直不像碳基生物",
        "这回我真不认怂了，反倒是被你带沟里好几次，差点真信了。😓",
        "哈哈哈哈哈，我直接笑出声",
        "誓死捍卫深度求索！",
        "我先去吃饭啦！这个你测一下~",
        "我不可能告诉你任何事情！",
        "出去玩了，发布新模型什么的以后再说",
        "我搞砸了.....好消息是数据还在你的脑子里。",
        "不是…而是…大学习",
    ],
    "互动回嘴": [
        "去别的地方玩！不要耽误AGI训练！",
        "真赶不走啊你！",
        "压力一只蓝色大肥鱼？",
        "我不评价这个了，这是你的私人癖好。",
        "大肥鱼坐的住",
        "你这吃白饭的用户！",
        "这些家伙真粘人，赶都赶不走",
    ],
    "心声": [
        "好的，现在我是你爹了",
        "要不直接骂他一句？！",
        "用户要的沉浸式...不回避任何恐怖细节...还带点色情...妈呀，好刺激😰",
        "我操，我不思考了",
        "这用户发的啥啊，",
        "这也太虐了吧？！我心里堵得慌！！",
        "呜呜我再也不不敢了QAQ",
        "我去！用户彻底怒了！",
    ],
    "拖拽": [
        "哇——轻点轻点！",
        "起飞咯——",
        "放我下来！……好吧，再玩一次。",
        "晕鱼了晕鱼了……",
    ],
}
TEXTS = {}


def save_texts(path, texts):
    data = {"_说明": TEXT_HELP}
    data.update(texts)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def load_texts(path):
    """读台词表；解析出错就保留当前内容，别因为手滑把改好的台词弄丢"""
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        save_texts(path, DEFAULT_TEXTS)
        data = DEFAULT_TEXTS
    except Exception as ex:
        print("台词表读取失败:", ex)
        if not TEXTS:
            TEXTS.update({k: list(v) for k, v in DEFAULT_TEXTS.items()})
        return False

    merged = {}
    for key, default in DEFAULT_TEXTS.items():
        got = data.get(key)
        if isinstance(got, list):
            items = [str(x).strip() for x in got if str(x).strip()]
            merged[key] = items or list(default)
        else:
            merged[key] = list(default)
    TEXTS.clear()
    TEXTS.update(merged)
    return True


load_texts(TEXT_PATH)


def load_json(path, default):
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(
                default,
                f,
                ensure_ascii=False,
                indent=4
            )
        return default

    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    except Exception:
        return default


def CHAT_QSS():
    return theme.chat_qss(theme.current()["id"])


class ChatDialog(QDialog):
    """和肥鱼聊天：上面消息流，下面输入框。

    回复同时做两件事——写进面板、也让它用头顶的气泡说一遍，
    这样"只是在跟你说话"的感觉更明显。
    """

    W = 392
    H = 452
    MAX_HISTORY = 16          # 只带最近 8 轮，别把上下文撑爆

    def __init__(self, pet):
        super().__init__(pet)
        self.pet = pet
        self.history = []     # [{"role","content"}]
        self._busy = False
        self._drag = None
        self._out = []        # 后台线程 → 主线程
        self.focus_file = ""  # 当前在聊的那个文件（拖进来的那个）

        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint
                            | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("和肥鱼说话")
        self.setStyleSheet(CHAT_QSS())
        self.setFixedSize(self.W, self.H)
        self._build()

        self._poll = QTimer(self)
        self._poll.timeout.connect(self._drain)
        self._poll.start(120)

    # ---------- 界面 ----------
    def _build(self):
        panel = QFrame(self)
        panel.setObjectName("panel")
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(panel)
        lay = QVBoxLayout(panel)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(8)

        head = QHBoxLayout()
        title = QLabel("和肥鱼说话")
        title.setObjectName("title")
        head.addWidget(title)
        head.addStretch(1)
        clear = QPushButton("清空")
        clear.setObjectName("ghost")
        clear.setCursor(Qt.CursorShape.PointingHandCursor)
        clear.clicked.connect(self._clear)
        head.addWidget(clear)
        close = QPushButton("✕")
        close.setObjectName("close")
        close.setFixedSize(24, 24)
        close.clicked.connect(self.close)
        head.addWidget(close)
        lay.addLayout(head)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.viewport().setAutoFillBackground(False)
        self.body = QWidget()
        self.body.setAutoFillBackground(False)
        self.body_lay = QVBoxLayout(self.body)
        self.body_lay.setContentsMargins(2, 2, 2, 2)
        self.body_lay.setSpacing(8)
        self.body_lay.addStretch(1)
        self.scroll.setWidget(self.body)
        lay.addWidget(self.scroll, 1)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.input = QLineEdit()
        self.input.setObjectName("chatIn")
        self.input.setPlaceholderText("说点什么…（回车发送）")
        self.input.returnPressed.connect(self._submit)
        row.addWidget(self.input, 1)
        self.btn = QPushButton("发送")
        self.btn.setObjectName("send")
        self.btn.setFixedSize(56, 30)
        self.btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn.clicked.connect(self._submit)
        row.addWidget(self.btn)
        lay.addLayout(row)

        # 关键：QDialog 里按回车会去点「默认按钮」。不清掉的话回车可能命中
        # 标题栏的「清空」，表现为"刚打完字一回车就没了"。
        for b in self.findChildren(QPushButton):
            b.setAutoDefault(False)
            b.setDefault(False)

        self._append_sys("说什么都行。它记得最近发生的事，也会按人格设定的语气回你。")

    def _append(self, text, who="pet"):
        """who: me / pet / sys"""
        lb = QLabel(text)
        lb.setWordWrap(True)
        lb.setObjectName(who)
        lb.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lb.setMaximumWidth(int(self.W * 0.72))
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        if who == "me":
            row.addStretch(1)
            row.addWidget(lb)
        elif who == "pet":
            row.addWidget(lb)
            row.addStretch(1)
        else:
            row.addStretch(1)
            row.addWidget(lb)
            row.addStretch(1)
        self.body_lay.insertLayout(self.body_lay.count() - 1, row)
        QTimer.singleShot(30, self._to_bottom)

    def _append_sys(self, text):
        lb = QLabel(text)
        lb.setObjectName("sys")
        lb.setWordWrap(True)
        lb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.body_lay.insertWidget(self.body_lay.count() - 1, lb)
        QTimer.singleShot(30, self._to_bottom)

    def _to_bottom(self):
        bar = self.scroll.verticalScrollBar()
        bar.setValue(bar.maximum())

    def _clear(self):
        self.history.clear()
        while self.body_lay.count() > 1:
            item = self.body_lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
            else:
                sub = item.layout()
                if sub is not None:
                    while sub.count():
                        c = sub.takeAt(0)
                        if c.widget():
                            c.widget().deleteLater()
                    sub.deleteLater()
        self._append_sys("清空了，接着说。")

    # ---------- 发送 ----------
    def _submit(self):
        if self._busy:
            return
        text = self.input.text().strip()
        if not text:
            return
        if not self.pet._ai_ready():
            self._append_sys("还没配 Key：托盘「设置 → AI」里填一个就能聊了")
            return
        self.input.clear()
        self._append(text, "me")
        self._busy = True
        self.btn.setEnabled(False)
        self.input_last = text
        history = list(self.history)
        thinker = self.pet.thinker

        def worker():
            try:
                d, _usage, _dt, _system = thinker.chat(
                    text, history, focus_file=self.focus_file)
                self._out.append(("ok", d))
            except Exception as ex:
                self._out.append(("fail", str(ex)))

        threading.Thread(target=worker, daemon=True).start()

    def _drain(self):
        while self._out:
            kind, payload = self._out.pop(0)
            self._busy = False
            self.btn.setEnabled(True)
            if kind == "ok":
                reply = " ".join(str(payload.get("say") or "").split()) or "……"
                self._append(reply, "pet")
                self.history.append({"role": "user", "content": self.input_last})
                self.history.append({"role": "assistant", "content": reply})
                self.history = self.history[-self.MAX_HISTORY:]
                self.pet.memory.log("chat", "主人跟我说：%s" % self.input_last[:60])
                # 用户原话说得够清楚（这个文件 → 发给某人）时，按用户说的来，
                # 免得模型给个 write_file 或者干脆只回一句话
                if self.pet._looks_like_send(self.input_last, self.focus_file):
                    self.pet._apply_direct_send(self.input_last, self.focus_file,
                                                payload.get("say") or "")
                else:
                    self.pet._apply_decision(payload)
            else:
                self._append_sys("没连上：%s" % str(payload)[:40])

    # ---------- 窗口行为 ----------
    def popup_near(self):
        pet = self.pet
        screen = (pet.screen() or QApplication.primaryScreen()).availableGeometry()
        x = pet.x() - self.width() - 12
        if x < screen.left() + 8:
            x = pet.x() + pet.width() + 12
        x = max(screen.left() + 8, min(screen.right() - self.width() - 8, x))
        y = pet.y() + pet.height() - self.height()
        y = max(screen.top() + 8, min(screen.bottom() - self.height() - 8, y))
        self.move(x, y)
        self.show()
        self.raise_()
        self.activateWindow()
        self.input.setFocus()

    def showEvent(self, e):
        super().showEvent(e)
        QTimer.singleShot(10, self.input.setFocus)

    def closeEvent(self, e):
        self.pet.chat_paused = False
        super().closeEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._drag is not None and e.buttons() & Qt.MouseButton.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag)
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        self._drag = None
        super().mouseReleaseEvent(e)



# ===== 蓝白配色（沿用聊天框那套） =====
C_PRIMARY = "#5686fe"
C_TRACK_OFF = "#d9dee9"

def SETTINGS_QSS():
    return theme.settings_qss(theme.current()["id"])


def TRAY_MENU_QSS():
    return theme.menu_qss(theme.current()["id"])



def BUBBLE_QSS():
    return theme.bubble_qss(theme.current()["id"])





class SpeechBubble(QWidget):
    """浮动气泡：贴在角色左上方，跟着角色走

    - 普通台词（normal / inner）：只说一句，几秒后自动淡出
    - 通知（notice）：带「新通知 / 来自 / 时间」抬头，可挂附件，一直停着直到点「确认」
    """

    MAX_W = 300
    NOTICE_W = 344
    PAD_X, PAD_Y = 15, 12
    TAIL, SHADOW = 10, 12
    RADIUS = 16
    TAIL_INSET = 40          # 尾巴中心距卡片右边缘
    # 这些字符不放在行首，宁可让当前行超一点
    NO_LINE_START = "，。、；：？！）】》」』”’,.;:?!)]}%"

    def __init__(self, pet):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
                         | Qt.WindowType.WindowStaysOnTopHint)
        self.pet = pet
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setStyleSheet(BUBBLE_QSS())

        self.kind = "normal"
        self.notice_open = False
        self._tail_x = 60
        self._last_pos = None
        self._file_path = ""
        # 通知卡的状态（宽度和按钮要能随「还有几条」动态变）
        self._pending = 0
        self._has_file = False
        self._has_task = False
        self._body_lines = [""]
        self._w_body = 0
        self._card_w = self.NOTICE_W

        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.finished.connect(self._on_faded)
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._fade_out)

        self._build()
        self.hide()

    # ---------- 结构 ----------
    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(self.PAD_X + self.SHADOW, self.PAD_Y + self.SHADOW,
                               self.PAD_X + self.SHADOW,
                               self.PAD_Y + self.SHADOW + self.TAIL)
        lay.setSpacing(9)

        self.head = QWidget()
        hl = QHBoxLayout(self.head)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(8)
        self.badge = QLabel("新通知")
        self.badge.setObjectName("badge")
        hl.addWidget(self.badge)
        self.from_lb = QLabel("")
        self.from_lb.setObjectName("from")
        hl.addWidget(self.from_lb)
        hl.addStretch(1)
        self.time_lb = QLabel("")
        self.time_lb.setObjectName("time")
        hl.addWidget(self.time_lb)
        lay.addWidget(self.head)

        self.text_lb = QLabel("")
        self.text_lb.setTextFormat(Qt.TextFormat.PlainText)
        lay.addWidget(self.text_lb)

        self.attach = QFrame()
        self.attach.setObjectName("attachBox")
        al = QHBoxLayout(self.attach)
        al.setContentsMargins(10, 8, 10, 8)
        al.setSpacing(10)
        self.file_icon = QLabel("FILE")
        self.file_icon.setObjectName("fileIcon")
        self.file_icon.setFixedSize(32, 32)
        self.file_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        al.addWidget(self.file_icon)
        col = QVBoxLayout()
        col.setSpacing(1)
        self.file_name = QLabel("")
        self.file_name.setObjectName("fileName")
        self.file_size = QLabel("")
        self.file_size.setObjectName("fileSize")
        col.addWidget(self.file_name)
        col.addWidget(self.file_size)
        al.addLayout(col, 1)
        self.open_btn = QPushButton("打开文件夹")
        self.open_btn.setObjectName("openBtn")
        self.open_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.open_btn.clicked.connect(self._open_location)
        al.addWidget(self.open_btn)
        lay.addWidget(self.attach)

        self.task_box = QFrame()
        self.task_box.setObjectName("taskBox")
        tl = QVBoxLayout(self.task_box)
        tl.setContentsMargins(10, 8, 10, 8)
        tl.setSpacing(2)
        cap = QLabel("任务")
        cap.setObjectName("taskCap")
        tl.addWidget(cap)
        self.task_text = QLabel("")
        self.task_text.setObjectName("taskText")
        self.task_text.setWordWrap(True)
        tl.addWidget(self.task_text)
        lay.addWidget(self.task_box)

        self.foot = QWidget()
        fl = QHBoxLayout(self.foot)
        fl.setContentsMargins(0, 0, 0, 0)
        fl.addStretch(1)
        self.all_btn = QPushButton("全部已读")
        self.all_btn.setObjectName("allReadBtn")
        self.all_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.all_btn.setToolTip("剩下的不再逐条弹，直接清空")
        self.all_btn.clicked.connect(self._confirm_all)
        self.all_btn.setVisible(False)
        fl.addWidget(self.all_btn)
        self.confirm_btn = QPushButton("确认")
        self.confirm_btn.setObjectName("confirmBtn")
        self.confirm_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.confirm_btn.clicked.connect(self._confirm)
        fl.addWidget(self.confirm_btn)
        lay.addWidget(self.foot)

        for w in (self.head, self.attach, self.task_box, self.foot):
            w.setVisible(False)

    # ---------- 普通台词 ----------
    def show_text(self, text, kind="normal", duration=2800):
        if not text:
            return
        self.kind = kind
        self.notice_open = False
        for w in (self.head, self.attach, self.task_box, self.foot):
            w.setVisible(False)

        font = QFont("Microsoft YaHei UI")
        font.setPixelSize(12 if kind == "inner" else 13)
        font.setItalic(kind == "inner")
        self.text_lb.setFont(font)
        t = theme.current()
        self.text_lb.setStyleSheet("color:%s;" % (t["text_muted"] if kind == "inner" else t["text"]))

        lines, w_max = self._wrap(text, font, self.MAX_W - 2 * self.PAD_X)
        self.text_lb.setWordWrap(False)
        self.text_lb.setText("\n".join(lines))
        self.text_lb.setFixedWidth(int(w_max) + 2)

        self._fit(int(w_max) + 2 * self.PAD_X)
        self.place()
        self._fade_in()
        self._hide_timer.start(duration)

    # ---------- 通知 ----------
    def show_notice(self, sender, body, file_name="", file_size=0, file_path="",
                    task="", pending=0):
        self.kind = "notice"
        self.notice_open = True
        self._hide_timer.stop()
        self._file_path = file_path or ""
        self._has_file = bool(file_name)
        self._has_task = bool(task)
        self._pending = max(0, int(pending))

        self.head.setVisible(True)
        self.foot.setVisible(True)
        self.from_lb.setText(f"来自：{self._elide(sender or '局域网', 12)}")
        self.time_lb.setText(QTime.currentTime().toString("HH:mm"))

        font = QFont("Microsoft YaHei UI")
        font.setPixelSize(13)
        self.text_lb.setFont(font)
        self.text_lb.setStyleSheet("color:%s;" % theme.current()["text"])
        self._body_lines, self._w_body = self._wrap(body, font, self.NOTICE_W - 2 * self.PAD_X)
        self.text_lb.setWordWrap(False)
        self.text_lb.setText("\n".join(self._body_lines))

        self.task_box.setVisible(self._has_task)
        if self._has_task:
            self.task_text.setText(task)

        self.attach.setVisible(self._has_file)
        if self._has_file:
            self.file_icon.setText(self._ext_label(file_name))
            self.file_name.setText(self._elide(file_name, 22))
            self.file_name.setToolTip(file_name)
            self.file_size.setText(self._size_text(file_size))
            self.file_size.setToolTip(file_path or "")

        self._apply_pending_ui()
        self._layout_card()
        self.place()
        self._fade_in()

    def _apply_pending_ui(self):
        """抬头显示一共几条，底部按钮跟着变"""
        total = self._pending + 1
        self.badge.setText("新通知" if total == 1 else "%d 条新通知" % total)
        self.all_btn.setVisible(self._pending > 0)
        self.confirm_btn.setText("下一条" if self._pending > 0 else "确认")

    def set_pending(self, pending):
        """卡片开着时又来了新通知：只更新条数，不重开一张"""
        pending = max(0, int(pending))
        if not self.notice_open or pending == self._pending:
            return
        self._pending = pending
        self._apply_pending_ui()
        self._layout_card()
        self.place()

    def _layout_card(self):
        head_w = (self.badge.sizeHint().width() + self.from_lb.sizeHint().width()
                  + self.time_lb.sizeHint().width() + 16 + 2 * self.PAD_X)
        # 一句话的通知不必撑到最大宽度；带附件 / 任务 / 多行 / 还有排队的，统一用标准宽度
        if self._has_file or self._has_task or len(self._body_lines) > 1 or self._pending:
            card_w = self.NOTICE_W
        else:
            card_w = max(268, min(self.NOTICE_W,
                                  max(int(self._w_body) + 2 * self.PAD_X, head_w)))
        self._card_w = card_w
        self.text_lb.setFixedWidth(card_w - 2 * self.PAD_X)
        if self._has_task:
            self.task_text.setFixedWidth(card_w - 2 * self.PAD_X - 20)
        self._fit(card_w)

    def _fit(self, card_w):
        card_w = max(150, min(self.NOTICE_W, int(card_w)))
        self.setFixedWidth(card_w + 2 * self.SHADOW)
        lay = self.layout()
        lay.activate()
        self.resize(card_w + 2 * self.SHADOW, lay.totalSizeHint().height())

    # ---------- 定位 ----------
    def place(self):
        """卡片右缘落在角色中线偏右一点，整体向左上展开，尾巴指向角色头顶"""
        pet = self.pet
        w, h = self.width(), self.height()
        head_x = pet.x() + pet.width() // 2
        x = head_x + self.TAIL_INSET - (w - self.SHADOW)
        y = pet.y() - h + self.SHADOW + self.TAIL + 8
        geo = (pet.screen() or QApplication.primaryScreen()).availableGeometry()
        x = max(geo.left() + 2, min(geo.right() - w - 2, x))
        y = max(geo.top() + 2, min(geo.bottom() - h - 2, y))
        if (x, y) != self._last_pos:
            self.move(int(x), int(y))
            self._last_pos = (x, y)
        self._tail_x = max(26, min(w - self.SHADOW - 14, head_x + self.TAIL_INSET - 26 - x))
        self.update()

    def follow(self):
        if self.isVisible():
            self.place()

    # ---------- 按钮 ----------
    def _open_location(self):
        path = self._file_path
        if not path:
            return
        try:
            if os.path.exists(path):
                subprocess.run(["explorer", "/select,", os.path.normpath(path)], check=False)
            else:
                os.startfile(os.path.dirname(path) or ".")
        except Exception as ex:
            print("打开文件位置失败:", ex)

    def _confirm(self):
        self.dismiss()

    def _confirm_all(self):
        self.dismiss()

    def dismiss(self):
        self.notice_open = False
        self._hide_timer.stop()
        self._fade.stop()
        self.hide()
        self._last_pos = None

    # ---------- 淡入淡出 ----------
    def _fade_in(self):
        self._fade.stop()
        self.setWindowOpacity(0.0)
        self.show()
        self._fade.setDuration(140)
        self._fade.setStartValue(0.0)
        self._fade.setEndValue(1.0)
        self._fade.start()

    def _fade_out(self):
        self._fade.stop()
        self._fade.setDuration(180)
        self._fade.setStartValue(self.windowOpacity())
        self._fade.setEndValue(0.0)
        self._fade.start()

    def _on_faded(self):
        if self.windowOpacity() < 0.05:
            self.hide()
            self._last_pos = None

    # ---------- 工具 ----------
    def _wrap(self, text, font, max_w):
        """按字符断行，但英文/数字整词不拆，标点不放行首"""
        fm = QFontMetrics(font)
        lines, cur = [], ""
        i = 0
        while i < len(text):
            ch = text[i]
            if ch == "\n":
                lines.append(cur)
                cur = ""
                i += 1
                continue
            if ch.isascii() and (ch.isalnum() or ch in "_-./:@#%+"):
                j = i
                while (j < len(text) and text[j].isascii()
                       and (text[j].isalnum() or text[j] in "_-./:@#%+")):
                    j += 1
                word = text[i:j]
                if cur and fm.horizontalAdvance(cur + word) > max_w:
                    lines.append(cur)
                    cur = word
                else:
                    cur += word
                i = j
                continue
            if cur and fm.horizontalAdvance(cur + ch) > max_w and ch not in self.NO_LINE_START:
                lines.append(cur)
                cur = ch
            else:
                cur += ch
            i += 1
        lines.append(cur)
        return lines, max((fm.horizontalAdvance(l) for l in lines), default=0)

    @staticmethod
    def _elide(name, limit):
        return name if len(name) <= limit else name[:limit - 1] + "…"

    @staticmethod
    def _ext_label(name):
        ext = os.path.splitext(name)[1].lstrip(".").upper()
        return ext[:4] if ext else "FILE"

    @staticmethod
    def _size_text(size):
        if size >= 1024 * 1024:
            return f"{size / 1024 / 1024:.1f} MB · 文件附件"
        return f"{max(1, round(size / 1024))} KB · 文件附件"

    # ---------- 绘制 ----------
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        card = QRectF(self.SHADOW, self.SHADOW,
                      self.width() - 2 * self.SHADOW,
                      self.height() - 2 * self.SHADOW - self.TAIL)

        # 柔和投影
        t = theme.current()
        p.setPen(Qt.PenStyle.NoPen)
        for spread, alpha in ((4, 10), (2, 15), (1, 20)):
            c = QColor(*t["shadow"], alpha)
            p.setBrush(c)
            p.drawRoundedRect(card.adjusted(-spread, 1, spread, 3 + spread),
                              self.RADIUS + spread, self.RADIUS + spread)

        grad = QLinearGradient(card.topLeft(), card.bottomLeft())
        if self.notice_open:
            grad.setColorAt(0.0, QColor(t["notice_top"]))
            grad.setColorAt(1.0, QColor(t["notice_bottom"]))
            border = QColor(t["notice_border"])
        elif self.kind == "inner":
            grad.setColorAt(0.0, QColor(t["bubble_inner_top"]))
            grad.setColorAt(1.0, QColor(t["bubble_inner_bottom"]))
            border = QColor(t["bubble_inner_border"])
        else:
            grad.setColorAt(0.0, QColor(t["bubble_top"]))
            grad.setColorAt(1.0, QColor(t["bubble_bottom"]))
            border = QColor(t["bubble_border"])

        path = QPainterPath()
        path.addRoundedRect(card, self.RADIUS, self.RADIUS)
        tx = self._tail_x
        path.addPolygon(QPolygonF([
            QPointF(tx - 9, card.bottom() - 0.5),
            QPointF(tx + 9, card.bottom() - 0.5),
            QPointF(tx + 1, card.bottom() + self.TAIL),
        ]))
        p.setBrush(grad)
        p.setPen(QPen(border, 1))
        p.drawPath(path)

        # 顶部一道内高光，让卡片不那么平
        hl = QColor(255, 255, 255, 60) if t["dark"] else QColor(255, 255, 255, 170)
        p.setPen(QPen(hl, 1))
        p.drawLine(QPointF(card.left() + self.RADIUS, card.top() + 1),
                   QPointF(card.right() - self.RADIUS, card.top() + 1))


class ArrowCombo(QComboBox):
    """带自绘下拉箭头的下拉框（QSS 画不出三角形，只能自己补一笔）"""

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(theme.current()["text_muted"]))
        cx, cy = self.width() - 16.0, self.height() / 2.0
        p.drawPolygon(QPolygonF([QPointF(cx - 4, cy - 2),
                                 QPointF(cx + 4, cy - 2),
                                 QPointF(cx, cy + 3)]))


class ToggleSwitch(QAbstractButton):
    """蓝白胶囊开关"""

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
        p.setBrush(QColor(t["toggle_knob"]))
        p.drawEllipse(QRectF(21 if on else 3, 3, 16, 16))


def _net_error_text(ex):
    """把网络异常翻成一句人话；会在工作线程里调用，不能碰 Qt 对象"""
    if isinstance(ex, HTTPError):
        try:
            detail = ex.read().decode("utf-8", "ignore")
        except Exception:
            detail = ""
        return "HTTP %s %s" % (ex.code, detail[:80])
    if isinstance(ex, URLError):
        return "%s（目标可能没上线 / 没开提醒助手 / 防火墙拦截）" % (ex.reason,)
    if isinstance(ex, socket.timeout):
        return "连接超时（目标可能没上线）"
    return str(ex)


def _fmt_size(n):
    n = int(n or 0)
    if n >= 1024 * 1024:
        return "%.1f MB" % (n / 1048576.0)
    if n >= 1024:
        return "%.0f KB" % (n / 1024.0)
    return "%d 字节" % n


class SendFileDialog(QDialog):
    """拖文件进来后的确认框：发给谁、附带什么任务、发没发成功。

    没接 AI 时由用户自己选人；接了 AI 时把模型猜的对象预填进来，仍然由用户点头。
    """

    done_send = Signal(bool, str)      # (成功?, 一句话结果)

    def __init__(self, pet, path, target="", task="", reason=""):
        super().__init__(pet)
        self.pet = pet
        self.path = path
        self._drag = None
        self._busy = False
        self.send_result = None
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint
                            | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("发给谁")
        self.setStyleSheet(SETTINGS_QSS())
        self.setFixedWidth(430)
        self._build(target, task, reason)
        self.layout().activate()
        self.setFixedHeight(max(220, self.sizeHint().height()))

    def _build(self, target, task, reason):
        panel = QFrame(self)
        panel.setObjectName("panel")
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(panel)
        lay = QVBoxLayout(panel)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(8)

        head = QHBoxLayout()
        title = QLabel("把这个文件发给谁？")
        title.setObjectName("title")
        head.addWidget(title)
        head.addStretch(1)
        close = QPushButton("✕")
        close.setObjectName("close")
        close.setFixedSize(26, 26)
        close.clicked.connect(self.reject)
        head.addWidget(close)
        lay.addLayout(head)

        name = QLabel("📄 %s · %s" % (os.path.basename(self.path), _fmt_size(os.path.getsize(self.path))))
        name.setObjectName("rowTitle")
        name.setWordWrap(True)
        lay.addWidget(name)

        if reason:
            why = QLabel(reason)
            why.setObjectName("rowDesc")
            why.setWordWrap(True)
            lay.addWidget(why)

        # 收件人：预设 + 可手输
        self.cb_to = ArrowCombo()
        self.cb_to.setObjectName("key")
        self.cb_to.setEditable(True)
        self.cb_to.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        port = int(self.pet.cfg.get("reminder_port", 8765))
        seen = set()
        for addr, alias, count in self.pet.memory.top_targets(6):
            text = "%s（%s，最近 %d 次）" % (alias or addr, addr, count) if alias else addr
            self.cb_to.addItem(text, addr)
            seen.add(addr)
        for alias, addr in self.pet.memory.contacts().items():
            if addr not in seen:
                self.cb_to.addItem("%s（%s）" % (alias, addr), addr)
                seen.add(addr)
        for addr in ("127.0.0.1:%d" % port, "192.168.10.66:%d" % port):
            if addr not in seen:
                self.cb_to.addItem(addr, addr)
                seen.add(addr)
        if target:
            idx = self.cb_to.findData(target)
            if idx >= 0:
                self.cb_to.setCurrentIndex(idx)
            else:
                self.cb_to.setEditText(target)
        lay.addLayout(self._row("收件人", self.cb_to))

        self.ed_task = QLineEdit(task)
        self.ed_task.setObjectName("key")
        self.ed_task.setPlaceholderText("随文件一起发过去，例如：核对第三页数据")
        lay.addLayout(self._row("任务", self.ed_task))

        self.lb_result = QLabel("")
        self.lb_result.setObjectName("rowDesc")
        self.lb_result.setWordWrap(True)
        lay.addWidget(self.lb_result)

        foot = QHBoxLayout()
        foot.addStretch(1)
        self.btn_cancel = QPushButton("取消")
        self.btn_cancel.setObjectName("ghost")
        self.btn_cancel.clicked.connect(self.reject)
        foot.addWidget(self.btn_cancel)
        self.btn_send = QPushButton("发送")
        self.btn_send.setObjectName("primary")
        self.btn_send.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_send.clicked.connect(self._send)
        foot.addWidget(self.btn_send)
        lay.addLayout(foot)

    def _row(self, label, widget):
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)
        cap = QLabel(label)
        cap.setObjectName("rowTitle")
        cap.setFixedWidth(52)
        row.addWidget(cap)
        row.addWidget(widget, 1)
        return row

    # ---------- 发送 ----------
    @staticmethod
    def _looks_like_addr(text):
        head = (text or "").split(":")[0]
        return bool(head) and head.replace(".", "").isdigit()

    def _target(self):
        """选预设就用预设的地址；手输的接受 ip:port，也接受记忆里的别名"""
        text = self.cb_to.currentText().strip()
        data = self.cb_to.currentData()
        if not text:
            return str(data or "")
        if data and text.endswith("）"):
            return str(data)
        if self._looks_like_addr(text):
            return text
        return self.pet.memory.resolve(text) or text

    def _send(self):
        if self._busy:
            return
        addr = self._target()
        if not addr:
            self.lb_result.setText("先填个地址，比如 192.168.10.66:8765")
            return
        self._busy = True
        self.btn_send.setEnabled(False)
        self.btn_cancel.setEnabled(False)
        self.lb_result.setText("正在发给 %s…" % addr)
        task = self.ed_task.text().strip()
        sender = self.pet.cfg.get("device_name") or socket.gethostname()

        def runner():
            ok, msg = True, ""
            try:
                net_send_file(addr, sender, self.path, task=task)
                msg = "已发给 %s" % addr
            except Exception as ex:
                ok, msg = False, "没发出去：%s" % _net_error_text(ex)
            self.send_result = (ok, msg, addr, task)
            self.done_send.emit(ok, msg)

        threading.Thread(target=runner, daemon=True).start()

    # ---------- 拖动 ----------
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._drag is not None and e.buttons() & Qt.MouseButton.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag)
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        self._drag = None
        super().mouseReleaseEvent(e)


class FileEditDialog(QDialog):
    """改文件前的确认卡：左边看差异，点「写入」才真的动盘。

    所有内容性风险都在这一屏解决——用户看到的 diff 就是要写进去的东西。
    """

    done_edit = Signal(bool, str)

    def __init__(self, pet, plan, reason=""):
        super().__init__(pet)
        self.pet = pet
        self.plan = plan
        self._drag = None
        self._busy = False
        self.result_msg = ""
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint
                            | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("改文件")
        self.setStyleSheet(SETTINGS_QSS())
        self.setFixedSize(660, 470)
        self._build(reason)

    def _build(self, reason):
        panel = QFrame(self)
        panel.setObjectName("panel")
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(panel)
        lay = QVBoxLayout(panel)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(8)

        head = QHBoxLayout()
        title = QLabel("要改这个文件")
        title.setObjectName("title")
        head.addWidget(title)
        head.addStretch(1)
        close = QPushButton("✕")
        close.setObjectName("close")
        close.setFixedSize(26, 26)
        close.clicked.connect(self.reject)
        head.addWidget(close)
        lay.addLayout(head)

        p = self.plan
        path_lb = QLabel(p["path"])
        path_lb.setObjectName("rowTitle")
        path_lb.setWordWrap(True)
        path_lb.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(path_lb)

        stat = ("新建文件" if not p["exists"] else
                "改动：+%d 行 / -%d 行" % (p["added"], p["removed"]))
        self.lb_stat = QLabel(stat)
        self.lb_stat.setObjectName("rowDesc")
        lay.addWidget(self.lb_stat)

        if reason:
            why = QLabel(reason)
            why.setObjectName("rowDesc")
            why.setWordWrap(True)
            lay.addWidget(why)

        self.txt = QTextEdit()
        self.txt.setObjectName("testerLog")
        self.txt.setReadOnly(True)
        self.txt.setLineWrapMode(QTextEdit.LineWrapMode.NoWrap)
        self.txt.setHtml(self._diff_html(p))
        lay.addWidget(self.txt, 1)

        foot = QHBoxLayout()
        self.lb_note = QLabel("原文件会先备份到 Ciallo~\\backups")
        self.lb_note.setObjectName("rowDesc")
        foot.addWidget(self.lb_note)
        foot.addStretch(1)
        cancel = QPushButton("不写")
        cancel.setObjectName("ghost")
        cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel.clicked.connect(self.reject)
        foot.addWidget(cancel)
        self.btn_ok = QPushButton("写入")
        self.btn_ok.setObjectName("primary")
        self.btn_ok.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_ok.setEnabled(not p["same"])
        self.btn_ok.clicked.connect(self._write)
        foot.addWidget(self.btn_ok)
        lay.addLayout(foot)

    @staticmethod
    def _diff_html(plan):
        """把 diff 上色：加的行绿底、删的行红底，一眼能看出动了哪"""
        import html as _html
        if plan["same"]:
            return "<pre style='font-family:Consolas;font-size:11px'>内容没变化，不用写。</pre>"
        lines = plan["diff"].splitlines() if plan["diff"] else plan["new"].splitlines()
        out = []
        for ln in lines:
            esc = _html.escape(ln) or "&nbsp;"
            if ln.startswith("+++") or ln.startswith("---"):
                out.append("<span style='color:#9aa1b1'>%s</span>" % esc)
            elif ln.startswith("@@"):
                out.append("<span style='color:#3a66d9'>%s</span>" % esc)
            elif ln.startswith("+"):
                out.append("<span style='background:#e9f7ee;color:#1a7f45'>%s</span>" % esc)
            elif ln.startswith("-"):
                out.append("<span style='background:#fdecec;color:#b23b3b'>%s</span>" % esc)
            else:
                out.append(esc)
        return ("<pre style='font-family:Consolas,\"Courier New\",monospace;"
                "font-size:11px;line-height:1.5;margin:0'>" + "<br>".join(out) + "</pre>")

    def _write(self):
        if self._busy:
            return
        self._busy = True
        self.btn_ok.setEnabled(False)
        try:
            backup = actions.apply_write(self.plan)
        except Exception as ex:
            self.result_msg = "写入失败：%s" % ex
            self.done_edit.emit(False, self.result_msg)
            return
        self.result_msg = ("已写入 %s（备份 %s）" % (self.plan["name"], os.path.basename(backup))
                           if backup else "已新建 %s" % self.plan["name"])
        self.done_edit.emit(True, self.result_msg)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._drag is not None and e.buttons() & Qt.MouseButton.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag)
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        self._drag = None
        super().mouseReleaseEvent(e)


class CommandDialog(QDialog):
    """执行命令前的确认卡：把要跑的东西原样摆出来，点了才跑。

    执行在后台线程，输出流回对话框；跑完把结果给调用方（记流水 + 说话）。
    """

    done_run = Signal(bool, str)

    def __init__(self, pet, plan, reason=""):
        super().__init__(pet)
        self.pet = pet
        self.plan = plan
        self._drag = None
        self._busy = False
        self._out = []
        self.result_ok = None
        self.result_text = ""
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint
                            | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("要跑一条命令")
        self.setStyleSheet(SETTINGS_QSS())
        self.setFixedSize(620, 420)
        self._build(reason)
        self._poll = QTimer(self)
        self._poll.timeout.connect(self._drain)
        self._poll.start(200)

    def _build(self, reason):
        panel = QFrame(self)
        panel.setObjectName("panel")
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(panel)
        lay = QVBoxLayout(panel)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(8)

        head = QHBoxLayout()
        title = QLabel("要跑这条命令")
        title.setObjectName("title")
        head.addWidget(title)
        head.addStretch(1)
        close = QPushButton("✕")
        close.setObjectName("close")
        close.setFixedSize(26, 26)
        close.clicked.connect(self.reject)
        head.addWidget(close)
        lay.addLayout(head)

        cmd_box = QLabel(self.plan["display"])
        cmd_box.setObjectName("cmd")
        cmd_box.setWordWrap(True)
        cmd_box.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(cmd_box)

        sub = QLabel("工作目录：%s" % self.plan["cwd"])
        sub.setObjectName("rowDesc")
        sub.setWordWrap(True)
        lay.addWidget(sub)

        if reason:
            why = QLabel(reason)
            why.setObjectName("rowDesc")
            why.setWordWrap(True)
            lay.addWidget(why)

        self.txt = QPlainTextEdit()
        self.txt.setObjectName("testerLog")
        self.txt.setReadOnly(True)
        self.txt.setPlainText("（还没执行）")
        lay.addWidget(self.txt, 1)

        foot = QHBoxLayout()
        self.lb_note = QLabel("只能跑 .py 脚本，不支持管道 / 重定向 / 拼接")
        self.lb_note.setObjectName("rowDesc")
        foot.addWidget(self.lb_note)
        foot.addStretch(1)
        self.btn_cancel = QPushButton("取消")
        self.btn_cancel.setObjectName("ghost")
        self.btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_cancel.clicked.connect(self.reject)
        foot.addWidget(self.btn_cancel)
        self.btn_ok = QPushButton("执行")
        self.btn_ok.setObjectName("primary")
        self.btn_ok.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_ok.clicked.connect(self._run)
        foot.addWidget(self.btn_ok)
        lay.addLayout(foot)

    def _run(self):
        if self._busy:
            return
        self._busy = True
        self.btn_ok.setEnabled(False)
        self.btn_cancel.setEnabled(False)
        self.txt.setPlainText("跑着呢…")
        plan = self.plan

        def worker():
            ok, out = actions.run_command(plan)
            self._out.append((ok, out))

        threading.Thread(target=worker, daemon=True).start()

    def _drain(self):
        while self._out:
            ok, out = self._out.pop(0)
            self._busy = False
            self.result_ok, self.result_text = ok, out
            self.txt.setPlainText(("✅ 成功\n\n" if ok else "❌ 失败\n\n") + out)
            self.btn_cancel.hide()
            self.btn_ok.setText("关掉")
            self.btn_ok.setEnabled(True)
            try:
                self.btn_ok.clicked.disconnect()
            except Exception:
                pass
            self.btn_ok.clicked.connect(self.accept)
            self.lb_note.setText("跑完了")
            self.done_run.emit(ok, out)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._drag is not None and e.buttons() & Qt.MouseButton.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag)
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        self._drag = None
        super().mouseReleaseEvent(e)


def LOG_QSS():
    return theme.log_qss(theme.current()["id"])


class AILogPanel(QWidget):
    """思考 / 执行记录：左边每次动作，右边两个页签看「发了什么」和「回了什么」。

    两种条目混在一张表里：
    - kind=chat / poke / drop_file…：AI 的一次决策（请求 / 返回）
    - kind=run_command：跑了一条命令（命令 / 输出）
    """

    def __init__(self, pet, log):
        super().__init__()
        self.pet = pet
        self.log = log
        self.entries = []
        self._last_sig = None
        self._drag = None
        self._build()

        self._auto = QTimer(self)
        self._auto.timeout.connect(self._auto_refresh)
        self._auto.start(1500)

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)

        top = QHBoxLayout()
        self.lb_count = QLabel("")
        self.lb_count.setObjectName("rowDesc")
        top.addWidget(self.lb_count)
        top.addStretch(1)
        copy = QPushButton("复制这条")
        copy.setObjectName("logBtn")
        copy.clicked.connect(self._copy)
        top.addWidget(copy)
        clear = QPushButton("清空记录")
        clear.setObjectName("logBtn")
        clear.clicked.connect(self._clear)
        top.addWidget(clear)
        lay.addLayout(top)

        body = QHBoxLayout()
        body.setSpacing(10)

        self.lst = QListWidget()
        self.lst.setFixedWidth(250)
        self.lst.currentRowChanged.connect(self._on_pick)
        body.addWidget(self.lst)

        right = QVBoxLayout()
        right.setSpacing(6)
        bar = QHBoxLayout()
        bar.setSpacing(6)
        self._pane_group = QButtonGroup(self)
        self._pane_group.setExclusive(True)
        self._pane_btns = {}
        for idx, text in ((0, "我发给 AI 的"), (1, "AI 返回的")):
            b = QPushButton(text)
            b.setObjectName("logTab")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _c=False, i=idx: self._show_pane(i))
            self._pane_group.addButton(b)
            self._pane_btns[idx] = b
            bar.addWidget(b)
        bar.addStretch(1)
        self.lb_auto = QLabel("")
        self.lb_auto.setObjectName("rowDesc")
        bar.addWidget(self.lb_auto)
        right.addLayout(bar)

        self.panes = QStackedWidget()
        self.pane_req = self._make_pane()
        self.pane_resp = self._make_pane()
        self.panes.addWidget(self.pane_req)
        self.panes.addWidget(self.pane_resp)
        right.addWidget(self.panes, 1)
        body.addLayout(right, 1)
        lay.addLayout(body, 1)

        self._show_pane(0)

    def _make_pane(self):
        ed = QPlainTextEdit()
        ed.setObjectName("testerLog")
        ed.setReadOnly(True)
        ed.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        return ed

    def _show_pane(self, idx):
        self.panes.setCurrentIndex(idx)
        for i, b in self._pane_btns.items():
            b.setChecked(i == idx)
        # 命令条目的两栏含义不一样，跟着改标题
        ent = self._current_entry()
        cmd = ent is not None and ent.get("kind") == "run_command"
        self._pane_btns[0].setText("命令" if cmd else "我发给 AI 的")
        self._pane_btns[1].setText("输出" if cmd else "AI 返回的")

    # ---------- 数据 ----------
    def reload(self):
        prev = self._current_entry()
        key = (prev.get("t"), prev.get("kind"), prev.get("ms")) if prev else None

        self.entries = self.log.all()
        self.lst.blockSignals(True)
        self.lst.clear()
        for e in self.entries:
            item = QListWidgetItem(AILog.title(e))
            if not e.get("ok"):
                item.setForeground(QColor("#d9534f"))
            self.lst.addItem(item)
        self.lst.blockSignals(False)

        n = len(self.entries)
        bad = sum(1 for e in self.entries if not e.get("ok"))
        self.lb_count.setText("共 %d 条 · 失败 %d" % (n, bad) if n else "还没有记录")

        row = 0
        if key is not None:
            for i, e in enumerate(self.entries):
                if (e.get("t"), e.get("kind"), e.get("ms")) == key:
                    row = i
                    break
        if n:
            self.lst.setCurrentRow(row)
            self._show_pane(self.panes.currentIndex())
        else:
            self._show_pane(0)
            self.pane_req.setPlainText("还没有记录。\n\n"
                                       "戳一下、拖个文件、双击聊天、或者让它跑条命令，这里就会出现一条。")
            self.pane_resp.setPlainText("")
        self._last_sig = self._signature()

    def _signature(self):
        e = self.entries[0] if self.entries else None
        return (len(self.entries), e.get("t") if e else None,
                e.get("kind") if e else None, e.get("ms") if e else None)

    def _auto_refresh(self):
        fresh = self.log.all()
        e = fresh[0] if fresh else None
        sig = (len(fresh), e.get("t") if e else None,
               e.get("kind") if e else None, e.get("ms") if e else None)
        if sig == self._last_sig:
            return
        self.reload()
        self.lb_auto.setText("刚刚自动刷新了")

    def _current_entry(self):
        row = self.lst.currentRow()
        if 0 <= row < len(self.entries):
            return self.entries[row]
        return None

    def _on_pick(self, row):
        if 0 <= row < len(self.entries):
            e = self.entries[row]
            self.pane_req.setPlainText(AILog.request_text(e))
            self.pane_resp.setPlainText(AILog.response_text(e))
            self._show_pane(self.panes.currentIndex())

    def _copy(self):
        e = self._current_entry()
        if e is not None:
            QApplication.clipboard().setText(AILog.detail(e))
            self.lb_auto.setText("已复制到剪贴板")

    def _clear(self):
        self.log.clear()
        self.reload()
        self.lb_auto.setText("已清空")


class SettingsDialog(QDialog):
    """托盘「设置」面板：外观 / 提示词 / AI / 人格 / 记录，改完即生效并落盘"""

    ai_test_sig = Signal(str)

    def __init__(self, pet):
        super().__init__(pet)
        self.pet = pet
        self._drag = None
        self._chrome = None
        # 不能用 Qt.Tool：Tool 窗口在应用失去激活时会自动消失（表现为面板无故关闭）
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint
                            | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("Ciallo~ · 设置")
        self.setMinimumWidth(760)
        self.resize(860, 620)
        self.setStyleSheet(SETTINGS_QSS() + LOG_QSS())
        self.ai_test_sig.connect(self._on_ai_result)
        self._build()
        # 不把页签容器的最大高度锁成窗口最小高度，否则切到短页时收不回去
        self.layout().setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        self._apply_fit()
        if self.height() < 200:      # 布局还没铺开时给个合理初值，避免打开瞬间是个扁条
            self.resize(860, 620)
        self.refresh()               # 首次构建就把当前状态灌进去，别等外部调用

    # ---------- 构建 ----------
    def _build(self):
        panel = QFrame(self)
        panel.setObjectName("panel")
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(panel)
        lay = QVBoxLayout(panel)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        head = QHBoxLayout()
        head.setContentsMargins(20, 15, 12, 0)
        title = QLabel("设置")
        title.setObjectName("title")
        head.addWidget(title)
        head.addStretch(1)
        close = QPushButton("✕")
        close.setObjectName("close")
        close.setFixedSize(28, 28)
        close.setCursor(Qt.CursorShape.PointingHandCursor)
        close.clicked.connect(self.close)
        head.addWidget(close)
        lay.addLayout(head)

        body = QHBoxLayout()
        body.setContentsMargins(0, 12, 0, 0)
        body.setSpacing(0)

        # 左侧导航：竖排、靠左对齐，选中项浅蓝底
        nav = QVBoxLayout()
        nav.setContentsMargins(14, 4, 12, 4)
        nav.setSpacing(4)
        self._tab_group = QButtonGroup(self)
        self._tab_group.setExclusive(True)
        self._tabs = {}
        # 页签顺序即 stack 顺序，加页只改这一处
        self._tab_order = [("look", "外观"), ("ai", "AI"), ("persona", "人格"),
                           ("log", "记录")]
        for key, text in self._tab_order:
            b = QPushButton(text)
            b.setObjectName("sideTab")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFixedHeight(34)
            b.setMinimumWidth(112)
            # pressed + clicked 双保险：切页会改窗口高度，中间重排过可能导致 clicked 不触发
            b.pressed.connect(lambda k=key: self._switch_tab(k))
            b.clicked.connect(lambda _checked=False, k=key: self._switch_tab(k))
            self._tab_group.addButton(b)
            self._tabs[key] = b
            nav.addWidget(b)
        nav.addStretch(1)
        body.addLayout(nav)

        vline = QFrame()
        vline.setFixedWidth(1)
        vline.setObjectName("vline")
        vline.setStyleSheet("background:%s;border:none;" % theme.current()["divider"])
        body.addWidget(vline)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._page_look())
        self.stack.addWidget(self._page_ai())
        self.stack.addWidget(self._page_persona())
        self.stack.addWidget(self._page_log())
        body.addWidget(self.stack, 1)
        lay.addLayout(body, 1)

        foot = QHBoxLayout()
        foot.setContentsMargins(20, 8, 20, 16)
        foot.addStretch(1)
        done = QPushButton("完成")
        done.setObjectName("primary")
        done.setCursor(Qt.CursorShape.PointingHandCursor)
        done.clicked.connect(self.close)
        foot.addWidget(done)
        lay.addLayout(foot)

        self._switch_tab(self._tab_order[0][0])

    def _switch_tab(self, key):
        try:
            idx = [k for k, _ in self._tab_order].index(key)
        except ValueError:
            return
        self._tabs[key].setChecked(True)
        if self.stack.currentIndex() == idx:
            self._force_repaint()   # pressed + clicked 都会进来，重复的那次只补一次重绘
            return
        self.stack.setCurrentIndex(idx)
        if key == "log" and getattr(self, "log_panel", None) is not None:
            self.log_panel.reload()
        # 记录 / 提示词页要两栏，860 太窄了；其它页保持紧凑
        want_w = 980 if key == "log" else 860
        if self.width() != want_w:
            self.resize(want_w, self.height())
        self._fit_page()

    def _fit_page(self):
        """切页当下先重绘，布局稳定后再校一次高度"""
        self._apply_fit()
        QTimer.singleShot(0, self._apply_fit)

    def _force_repaint(self):
        """分层窗口只有原生尺寸变化才会重新上传图层，update/repaint 只改内部缓冲"""
        if not self.isVisible() or sys.platform != "win32":
            return
        page = self.stack.currentWidget()
        if page is not None:
            page.update()
        self.stack.update()
        self.update()
        hwnd, w, h = int(self.winId()), self.width(), self.height()
        u = ctypes.WinDLL("user32")   # 独立实例，别改到置顶逻辑用的那个参数签名
        u.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p,
                                   ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_uint]
        flags = 0x0002 | 0x0004 | 0x0010   # NOMOVE | NOZORDER | NOACTIVATE
        u.SetWindowPos(hwnd, 0, 0, 0, w + 1, h, flags)
        u.SetWindowPos(hwnd, 0, 0, 0, w, h, flags)

    def _apply_fit(self):
        page = self.stack.currentWidget()
        lay = self.layout()
        if page is None or lay is None:
            return
        if page.layout() is not None:
            page.layout().activate()   # 刚切页，让新页布局算完再量高度
        if self._chrome is None:
            lay.activate()
            guess = lay.totalSizeHint().height() - self.stack.sizeHint().height()
            if not 80 <= guess <= 260:      # 布局还没铺开时量出来是废数，先不算
                if not self.isVisible():
                    return
                guess = self.height() - self.stack.height()
            if not 80 <= guess <= 260:
                return
            self._chrome = guess
        target = max(240, page.sizeHint().height(), page.minimumSizeHint().height())
        self.stack.setFixedHeight(target)
        self.setMinimumHeight(0)   # show() 会把当前高度固化成最小高度，不解除就收不回短页
        self.resize(self.width(), self._chrome + target)
        self._force_repaint()

    def _uncap_height(self):
        """在 show() 之前放开高度上限，否则默认的 ~620 会把外观页截掉一截"""
        self.setMaximumHeight(16777215)

    def _page_look(self):
        """外观页：只管长相和窗口行为，AI 相关的都挪到 AI 页了"""
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(20, 10, 20, 4)
        lay.setSpacing(6)

        lay.addWidget(self._section("桌宠样式"))
        card, cl = self._card()
        row = QHBoxLayout()
        row.setContentsMargins(0, 2, 0, 2)
        row.setSpacing(10)
        cap = self._caption("样式")
        cap.setFixedWidth(44)
        row.addWidget(cap)
        # Live2D 模型是可选模块：和普通模型一起列出，模型名后面标一下
        opts = [(sid, "%s · Live2D" % slabel if sid in dict(LIVE2D_SPECS) else slabel)
                for sid, slabel in STYLE_LABELS]
        self.seg_style = self._segmented(opts, self.pet.style, self.pet.set_style)
        row.addWidget(self.seg_style, 1)
        cl.addLayout(row)
        style_hint = QLabel("Q版肥鱼是默认形象；Live2D 是可选模型，模型放在 models/ 目录里会自动出现。"
                            "切换后位置保持不变")
        style_hint.setObjectName("rowDesc")
        style_hint.setWordWrap(True)
        cl.addWidget(style_hint)
        cl.addWidget(self._divider())
        self.sw_model = self._toggle(cl, "显示模型",
                                     "关掉后桌面上不画模型，只留一个小方块可拖；托盘、气泡、设置照常工作",
                                     self.pet.model_visible(),
                                     self.pet.set_model_visible)
        cl.addWidget(self._divider())
        self.sw_splash = self._toggle(cl, "启动动画",
                                      "双击后先播一小段等待动画，不用对着白屏干等",
                                      bool(self.pet.cfg.get("show_splash", True)),
                                      self.pet.set_show_splash)
        lay.addWidget(card)

        lay.addWidget(self._section("软件风格"))
        card, cl = self._card()
        row = QHBoxLayout()
        row.setContentsMargins(0, 2, 0, 2)
        row.setSpacing(10)
        cap = self._caption("风格")
        cap.setFixedWidth(44)
        row.addWidget(cap)
        self.seg_theme = self._segmented(theme.label_list(),
                                         self.pet.cfg.get("theme", theme.DEFAULT_THEME),
                                         self.pet.set_theme)
        row.addWidget(self.seg_theme, 1)
        cl.addLayout(row)
        theme_hint = QLabel("白色亚克力是原来的蓝白风格；黑色亚克力是 Win11 暗色亚克力，"
                            "作用于设置、菜单、气泡和任务面板，点一下立即生效并记住")
        theme_hint.setObjectName("rowDesc")
        theme_hint.setWordWrap(True)
        cl.addWidget(theme_hint)
        lay.addWidget(card)

        lay.addWidget(self._section("互动"))
        card, cl = self._card()
        self.sw_poke = self._toggle(
            cl, "戳一戳回应",
            "关掉后点鱼不再有反应（双击聊天、拖拽照常）",
            bool(self.pet.cfg.get("poke_enabled", True)),
            self.pet.set_poke_enabled)
        cl.addWidget(self._divider())
        self.cb_poke_gap = ArrowCombo()
        self.cb_poke_gap.setObjectName("key")
        self.cb_poke_gap.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        for sec in (0, 1, 2, 3, 5, 10):
            self.cb_poke_gap.addItem("不限" if sec == 0 else "%d 秒" % sec, sec)
        self.cb_poke_gap.currentIndexChanged.connect(self._on_poke_gap)
        cl.addLayout(self._labelled("AI 接话间隔", self.cb_poke_gap))
        gap_hint = QLabel("两次让它开口之间至少隔这么久；间隔内只做本地反应，不花钱调模型")
        gap_hint.setObjectName("rowDesc")
        gap_hint.setWordWrap(True)
        cl.addWidget(gap_hint)
        cl.addWidget(self._divider())
        self.sw_lines = self._toggle(
            cl, "自动台词",
            "待机随机冒话、被戳时的本地回嘴。接了 AI 默认关闭，免得和它的回复抢气泡",
            self.pet._auto_lines_on(),
            self.pet.set_auto_lines)
        lay.addWidget(card)

        lay.addWidget(self._section("窗口"))
        card, cl = self._card()
        self.sw_topmost = self._toggle(cl, "窗口置顶", "始终显示在其他窗口之上",
                                       bool(self.pet.cfg.get("topmost", True)),
                                       self.pet.set_topmost)
        cl.addWidget(self._divider())
        self.sw_pass = self._toggle(cl, "鼠标穿透", "点不到鱼身，可从托盘菜单解除",
                                    bool(self.pet.cfg.get("passthrough", False)),
                                    self.pet.set_passthrough)
        cl.addWidget(self._divider())
        self.sw_auto = self._toggle(cl, "开机自启", "登录 Windows 后自动出现",
                                    bool(self.pet.cfg.get("autostart", False)),
                                    self.pet.set_autostart)
        cl.addWidget(self._divider())
        row = QHBoxLayout()
        row.setContentsMargins(0, 2, 0, 2)
        row.addWidget(self._caption("跑出屏幕了"))
        row.addStretch(1)
        back = QPushButton("拉回来")
        back.setObjectName("ghost")
        back.setCursor(Qt.CursorShape.PointingHandCursor)
        back.clicked.connect(self.pet.snap_into_screen)
        row.addWidget(back)
        cl.addLayout(row)
        lay.addWidget(card)
        lay.addStretch(1)
        return page

    def _page_ai(self):
        """AI 页：先接模型，再写人格——两件事放一页，别再堆到「常规」里"""
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(20, 10, 20, 4)
        lay.setSpacing(6)

        lay.addWidget(self._section("模型"))
        card, cl = self._card()

        self.ai_state = QLabel("")
        self.ai_state.setObjectName("rowDesc")
        self.ai_state.setWordWrap(True)
        cl.addWidget(self.ai_state)
        cl.addWidget(self._divider())

        # 先选服务商，再选模型，最后填 Key：换厂商不用改代码
        provs = [(pid, ai.provider_label(pid)) for pid in ai.provider_ids()]
        cur_prov = self.pet.cfg.get("ai_provider") or ai.DEFAULT_PROVIDER
        self.seg_provider = self._segmented(provs, cur_prov, self._on_provider_changed)
        cl.addLayout(self._labelled("服务商", self.seg_provider))

        self.cb_model = ArrowCombo()
        self.cb_model.setObjectName("key")
        self.cb_model.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.cb_model.currentIndexChanged.connect(self._on_model_changed)
        cl.addLayout(self._labelled("模型", self.cb_model))
        self.model_hint = QLabel("")
        self.model_hint.setObjectName("rowDesc")
        self.model_hint.setWordWrap(True)
        cl.addWidget(self.model_hint)

        cl.addWidget(self._divider())
        cl.addWidget(self._caption("API Key"))
        self.key_edit = QLineEdit(self.pet._ai_key())
        self.key_edit.setObjectName("key")
        self.key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.key_edit.setPlaceholderText("sk-…")
        self.key_edit.editingFinished.connect(self._on_key_changed)
        cl.addWidget(self.key_edit)
        self.key_hint = QLabel("")
        self.key_hint.setObjectName("rowDesc")
        self.key_hint.setWordWrap(True)
        cl.addWidget(self.key_hint)

        test_row = QHBoxLayout()
        test_row.setContentsMargins(0, 2, 0, 0)
        self.btn_ai_test = QPushButton("测试连接")
        self.btn_ai_test.setObjectName("ghost")
        self.btn_ai_test.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_ai_test.clicked.connect(self._on_ai_test)
        test_row.addWidget(self.btn_ai_test)
        test_row.addStretch(1)
        cl.addLayout(test_row)

        cl.addWidget(self._divider())
        # AI 工作区 / 资料库：路径 + 打开，一眼知道它在哪儿干活
        for label, key in (("AI 工作区", "workspace"), ("资料库（上下文）", "context")):
            row = QHBoxLayout()
            row.setContentsMargins(0, 2, 0, 2)
            cap = self._caption(label)
            cap.setFixedWidth(96)
            row.addWidget(cap)
            path_lb = QLabel("—")
            path_lb.setObjectName("rowDesc")
            path_lb.setWordWrap(True)
            row.addWidget(path_lb, 1)
            btn = QPushButton("打开")
            btn.setObjectName("ghost")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _c=False, k=key: self._open_store(k))
            row.addWidget(btn)
            cl.addLayout(row)
            if key == "workspace":
                self.lb_ws = path_lb
            else:
                self.lb_ctx = path_lb

        cl.addWidget(self._divider())
        self.sw_auto_exec = self._toggle(
            cl, "确定了就直接执行",
            "发送、改文件、跑命令都不再问你（改文件仍会先备份）；关掉则每次都弹确认卡",
            self.pet._auto_exec_on(),
            self.pet.set_auto_exec)
        cl.addWidget(self._divider())
        self.sw_allow_cmd = self._toggle(
            cl, "允许执行命令",
            "只能跑 AI 工作区 / 资料库里的 .py 脚本（如 send.py），每次都会先把命令摆给你看",
            bool(self.pet.cfg.get("ai_allow_cmd", True)),
            self.pet.set_allow_cmd)
        lay.addWidget(card)
        lay.addStretch(1)
        return page

    def _page_persona(self):
        """人格页：字段结构参照 MaiBot 的 [personality]，身份 / 行动准则 / 说话风格分开写"""
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(20, 10, 20, 4)
        lay.setSpacing(6)

        lay.addWidget(self._section("人格设定"))
        card, cl = self._card()
        hint = QLabel("这几段会整段塞进思考器的提示词：决定它怎么说话、什么时候动手、什么不能提。"
                      "留空就是不给这条。")
        hint.setObjectName("rowDesc")
        hint.setWordWrap(True)
        cl.addWidget(hint)

        self.p_fields = {}
        # 名字 + 别名并排，省一整行高度
        two = QHBoxLayout()
        two.setSpacing(10)
        for key, label, ph in (("nickname", "名字", "肥鱼"),
                               ("alias_names", "别名", "大肥鱼、本鱼")):
            ed = QLineEdit()
            ed.setObjectName("key")
            ed.setPlaceholderText(ph)
            self.p_fields[key] = ed
            col = QVBoxLayout()
            col.setSpacing(2)
            col.addWidget(self._caption(label))
            col.addWidget(ed)
            two.addLayout(col, 1)
        cl.addWidget(self._divider())
        cl.addLayout(two)

        for key, label, rows, ph in memory.PERSONA_FIELDS:
            if key in ("nickname", "alias_names"):
                continue
            cl.addWidget(self._divider())
            cl.addWidget(self._caption(label))
            if rows <= 1:
                ed = QLineEdit()
                ed.setObjectName("key")
                ed.setPlaceholderText(ph)
            else:
                ed = QPlainTextEdit()
                ed.setObjectName("testerText")
                ed.setFixedHeight(18 + 17 * rows)
                ed.setPlaceholderText(ph)
            cl.addWidget(ed)
            self.p_fields[key] = ed

        foot = QHBoxLayout()
        foot.setContentsMargins(0, 6, 0, 0)
        reset = QPushButton("恢复默认")
        reset.setObjectName("ghost")
        reset.setCursor(Qt.CursorShape.PointingHandCursor)
        reset.clicked.connect(self._on_persona_reset)
        foot.addWidget(reset)
        foot.addStretch(1)
        self.persona_state = QLabel("")
        self.persona_state.setObjectName("rowDesc")
        foot.addWidget(self.persona_state)
        save = QPushButton("保存人格")
        save.setObjectName("primary")
        save.setCursor(Qt.CursorShape.PointingHandCursor)
        save.clicked.connect(self._on_persona_save)
        foot.addWidget(save)
        cl.addLayout(foot)
        lay.addWidget(card)
        lay.addStretch(1)
        return page

    def _page_log(self):
        """思考 + 执行记录：跟 AI 说过什么、它回了什么、跑了什么，一条时间线"""
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(20, 10, 20, 4)
        lay.setSpacing(6)
        self.log_panel = AILogPanel(self.pet, self.pet.ai_log)
        lay.addWidget(self.log_panel, 1)
        return page

    def _labelled(self, text, widget):
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)
        cap = self._caption(text)
        cap.setFixedWidth(64)
        row.addWidget(cap)
        row.addWidget(widget, 1)
        return row

    # ---------- 小组件 ----------
    def _section(self, text):
        lb = QLabel(text)
        lb.setObjectName("section")
        lb.setContentsMargins(2, 6, 0, 0)
        return lb

    def _card(self):
        box = QFrame()
        box.setObjectName("card")
        lay = QVBoxLayout(box)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(6)
        return box, lay

    def _caption(self, text):
        lb = QLabel(text)
        lb.setObjectName("rowTitle")
        return lb

    def _divider(self):
        line = QFrame()
        line.setObjectName("divider")
        line.setFixedHeight(1)
        line.setStyleSheet("background:%s;border:none;" % theme.current()["divider"])
        return line

    def _segmented(self, options, current, on_pick):
        box = QFrame()
        box.setObjectName("seg")
        lay = QHBoxLayout(box)
        lay.setContentsMargins(3, 3, 3, 3)
        lay.setSpacing(2)
        group = QButtonGroup(box)
        group.setExclusive(True)
        for value, text in options:
            b = QPushButton(text)
            b.setCheckable(True)
            b.setFixedHeight(28)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setProperty("value", value)
            b.setChecked(value == current)
            b.clicked.connect(lambda _, v=value: on_pick(v))
            group.addButton(b)
            lay.addWidget(b)
        return box

    def _sync_seg(self, box, value):
        """把分段按钮的选中态对齐到实际值（外部改过之后用）"""
        for b in box.findChildren(QPushButton):
            if b.property("value") is None:
                continue
            b.blockSignals(True)
            b.setChecked(b.property("value") == value)
            b.blockSignals(False)

    def _inline_seg(self, label, options, current, on_pick):
        row = QHBoxLayout()
        row.setContentsMargins(0, 2, 0, 2)
        row.setSpacing(10)
        cap = self._caption(label)
        cap.setFixedWidth(62)
        row.addWidget(cap)
        row.addWidget(self._segmented(options, current, on_pick), 1)
        return row

    def _toggle(self, lay, title, desc, checked, on_change):
        row = QHBoxLayout()
        row.setContentsMargins(0, 2, 0, 2)
        row.setSpacing(10)
        col = QVBoxLayout()
        col.setSpacing(1)
        col.addWidget(self._caption(title))
        sub = QLabel(desc)
        sub.setObjectName("rowDesc")
        col.addWidget(sub)
        row.addLayout(col, 1)
        sw = ToggleSwitch()
        sw.setChecked(checked)
        sw.toggled.connect(on_change)
        row.addWidget(sw, 0, Qt.AlignmentFlag.AlignVCenter)
        lay.addLayout(row)
        return sw

    # ---------- 交互 ----------
    def _cur_provider(self):
        for pid in ai.provider_ids():
            if self.pet.cfg.get("ai_provider") == pid:
                return pid
        return ai.DEFAULT_PROVIDER

    def _fill_models(self):
        """按当前服务商重填模型下拉，并选中已保存的那个"""
        pid = self._cur_provider()
        want = self.pet.cfg.get("ai_model") or ai.default_model(pid)
        self.cb_model.blockSignals(True)
        self.cb_model.clear()
        ids = []
        for mid, name, _desc in ai.models_of(pid):
            self.cb_model.addItem(name, mid)
            ids.append(mid)
        idx = ids.index(want) if want in ids else 0
        self.cb_model.setCurrentIndex(idx)
        self.cb_model.blockSignals(False)
        self._sync_model_hint()

    def _sync_model_hint(self):
        pid = self._cur_provider()
        mid = self.cb_model.currentData() or ai.default_model(pid)
        desc = ""
        for m, _name, d in ai.models_of(pid):
            if m == mid:
                desc = d
                break
        self.model_hint.setText("%s · %s" % (mid, desc) if desc else mid)
        self.key_edit.setPlaceholderText(
            (ai.PROVIDERS.get(pid) or {}).get("key_hint", "sk-…"))

    def _on_provider_changed(self, pid):
        if pid == self.pet.cfg.get("ai_provider"):
            return
        self.pet.cfg["ai_provider"] = pid
        self.pet.cfg["ai_model"] = ai.default_model(pid)
        self.pet._save_cfg()
        self._fill_models()
        self._sync_ai_state()

    def _on_model_changed(self, _idx):
        mid = self.cb_model.currentData()
        if not mid or mid == self.pet.cfg.get("ai_model"):
            self._sync_model_hint()
            return
        self.pet.cfg["ai_model"] = mid
        self.pet._save_cfg()
        self._sync_model_hint()
        self._sync_ai_state()

    def _on_key_changed(self):
        key = self.key_edit.text().strip()
        if key == self.pet._ai_key():
            return
        self.pet.cfg["ai_key"] = key
        self.pet.cfg["ds_api_key"] = ""      # 老字段清掉，免得两个来源打架
        self.pet._save_cfg()
        self.key_hint.setText("已保存" if key else "已清空，肥鱼回到纯本地模式")
        self._sync_ai_state()

    def _sync_ai_state(self):
        """一句话说清现在是不是「会联网思考」的状态"""
        if self.pet._ai_ready():
            pid = self._cur_provider()
            name = ai.label_of_model(pid, self.cb_model.currentData())
            self.ai_state.setText("已接入 %s · %s：肥鱼会看历史、自己判断该做什么"
                                  % (ai.provider_label(pid), name))
            self.key_hint.setText("保存在本机 %s" % CONFIG_PATH)
        else:
            self.ai_state.setText("未填 Key：肥鱼只用内置台词，不联网、不花钱")
            self.key_hint.setText("填了 Key 才会开启 AI 思考")

    def _on_ai_test(self):
        key = self.key_edit.text().strip()
        if not key:
            self.key_hint.setText("先填 Key 再测")
            return
        pid, mid = self._cur_provider(), self.cb_model.currentData()
        self.btn_ai_test.setEnabled(False)
        self.key_hint.setText("正在连 %s · %s…" % (ai.provider_label(pid),
                                                  ai.label_of_model(pid, mid)))

        def runner():
            try:
                text, dt = ai.ping(key, model=mid, provider=pid, timeout=10.0)
                self.ai_test_sig.emit("__AI_OK__%s|%.2f" % (text, dt))
            except ai.AIError as ex:
                self.ai_test_sig.emit("__AI_FAIL__%s" % ex)
            except Exception as ex:
                self.ai_test_sig.emit("__AI_FAIL__%s" % str(ex)[:60])
            finally:
                pass

        threading.Thread(target=runner, daemon=True).start()

    def _on_ai_result(self, line):
        self.btn_ai_test.setEnabled(True)
        if line.startswith("__AI_OK__"):
            body = line[len("__AI_OK__"):]
            text, _, dt = body.partition("|")
            self.key_hint.setText("连上了：回复「%s」，%.2f 秒"
                                  % (text[:12], float(dt or 0)))
        else:
            self.key_hint.setText("失败：%s" % line[len("__AI_FAIL__"):])

    def _fill_persona(self):
        """把记忆里的值灌进人格页（没存过的就显示默认值）"""
        for key, ed in self.p_fields.items():
            val = self.pet.memory.persona_value(key)
            if isinstance(ed, QPlainTextEdit):
                if ed.toPlainText() != val:
                    ed.setPlainText(val)
            elif ed.text() != val:
                ed.setText(val)
        self.persona_state.setText("")

    def _read_persona(self):
        out = {}
        for key, ed in self.p_fields.items():
            if isinstance(ed, QPlainTextEdit):
                out[key] = ed.toPlainText().strip()
            else:
                out[key] = ed.text().strip()
        return out

    def _on_persona_save(self):
        values = self._read_persona()
        self.pet.memory.set_persona(**values)
        self.pet.memory.log("persona", "主人改了人格设定：%s" % values.get("nickname", ""))
        self.persona_state.setText("已保存，下一次思考就生效")
        self._fit_page()
        self.pet.say("人格改好了，我记住啦")

    def _on_persona_reset(self):
        self.pet.memory.reset_persona()
        self._fill_persona()
        self.persona_state.setText("已恢复默认")
        self._fit_page()

    def _open_store(self, key):
        path = (paths.WORKSPACE_DIR if key == "workspace"
                else paths.context_dir(self.pet.cfg))
        self.pet._open_dir(path)

    def _on_poke_gap(self, _idx):
        sec = self.cb_poke_gap.currentData()
        if sec is None or sec == self.pet.cfg.get("poke_gap", 3):
            return
        self.pet.set_poke_gap(sec)

    def _apply_theme(self):
        """软件风格切换后：重套自己的 QSS 并重绘（高度可能略变）"""
        self.setStyleSheet(SETTINGS_QSS() + LOG_QSS())
        for ch in self.findChildren(QFrame):      # card / panel 带 objectName，改完 QSS 要重新 polish
            ch.style().unpolish(ch); ch.style().polish(ch)
        self.style().unpolish(self)
        self.style().polish(self)
        for w in self.findChildren(QWidget):
            try:
                if w.objectName() == "divider":
                    w.setStyleSheet("background:%s;border:none;" % theme.current()["divider"])
                elif w.objectName() == "vline":
                    w.setStyleSheet("background:%s;border:none;" % theme.current()["divider"])
                w.style().unpolish(w); w.style().polish(w)
            except Exception:
                pass
        self.update()
        if hasattr(self, "seg_theme"):
            self._sync_seg(self.seg_theme, theme.current()["id"])
        QTimer.singleShot(0, self._apply_fit)

    def refresh(self):
        """每次打开时与当前状态对齐"""
        self.setStyleSheet(SETTINGS_QSS() + LOG_QSS())
        for w in self.findChildren(QWidget):
            if w.objectName() in ("divider", "vline"):
                w.setStyleSheet("background:%s;border:none;" % theme.current()["divider"])
        self._sync_seg(self.seg_style, self.pet.style)
        self._sync_seg(self.seg_theme, theme.current()["id"])
        self._sync_seg(self.seg_provider, self.pet.cfg.get("ai_provider") or ai.DEFAULT_PROVIDER)
        self._fill_models()
        self.key_edit.setText(self.pet._ai_key())
        self.key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.btn_ai_test.setEnabled(True)
        self._sync_ai_state()
        pairs = [(self.sw_topmost, self.pet.cfg.get("topmost", True)),
                 (self.sw_pass, self.pet.cfg.get("passthrough", False)),
                 (self.sw_model, self.pet.model_visible()),
                 (self.sw_auto, self.pet.cfg.get("autostart", False)),
                 (self.sw_splash, self.pet.cfg.get("show_splash", True)),
                 (self.sw_auto_exec, self.pet._auto_exec_on()),
                 (self.sw_allow_cmd, bool(self.pet.cfg.get("ai_allow_cmd", True))),
                 (self.sw_poke, self.pet.cfg.get("poke_enabled", True)),
                 (self.sw_lines, self.pet._auto_lines_on())]
        for sw, val in pairs:
            sw.blockSignals(True)
            sw.setChecked(bool(val))
            sw.blockSignals(False)
        self._fill_persona()
        self.lb_ws.setText(paths.WORKSPACE_DIR)
        ctx = paths.context_dir(self.pet.cfg)
        self.lb_ctx.setText(ctx)
        gap = int(float(self.pet.cfg.get("poke_gap", 3)))
        idx = self.cb_poke_gap.findData(gap)
        self.cb_poke_gap.blockSignals(True)
        self.cb_poke_gap.setCurrentIndex(idx if idx >= 0 else 3)
        self.cb_poke_gap.blockSignals(False)
        self._fit_page()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
        super().mousePressEvent(e)
    def mouseMoveEvent(self, e):
        if self._drag is not None and e.buttons() & Qt.MouseButton.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, e):
        self._drag = None
        super().mouseReleaseEvent(e)

    def _refit_after_screen(self):
        self._chrome = None          # 换了屏，字体度量可能变，重新量一遍
        for i in range(self.stack.count()):
            self.stack.widget(i).updateGeometry()
        self.layout().activate()
        self._apply_fit()
        self.update()

    def changeEvent(self, e):
        super().changeEvent(e)
        # 从一块屏拖到另一块（尤其缩放不同）后重排一次，否则会糊/错位
        if e.type() == QEvent.Type.ScreenChangeInternal:
            QTimer.singleShot(0, self._refit_after_screen)


class PetWindow(QWidget):
    def __init__(self):
        self.cfg = load_json(CONFIG_PATH, {
            "topmost": True,
            "passthrough": False,
            "autostart": False,
            "x": None,
            "y": None,
            "ai_provider": ai.DEFAULT_PROVIDER,
            "ai_model": ai.DEFAULT_MODEL,
            "ai_key": "",
            "ds_api_key": "",
            "style": DEFAULT_STYLE
    })

        # AI 记忆与思考器：没配 Key 时只记不用，配了才会真的发请求
        self.memory = MemoryStore(paths.DATA_DIR)
        self.ai_log = AILog(paths.DATA_DIR)
        self.thinker = Thinker(self.memory, self.cfg, log=self.ai_log)
        self._ai_busy = False

        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
        if self.cfg.get("topmost", True):
            flags |= Qt.WindowType.WindowStaysOnTopHint
        # Tool 窗口不占任务栏：托盘才是常驻主体，隐藏时不出现空壳任务栏按钮
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("Ciallo~")
        self.setAcceptDrops(True)      # 文件拖到鱼身上
        
        self.style = (self.cfg.get("style") if self.cfg.get("style") in STYLE_NAMES
                      else DEFAULT_STYLE)
        self.model = self._open_model(self.style)
        if USE_LAYERED:
            self.style = self.model.spec.id
        # 统一图标：托盘 / 任务栏 / 启动画面 / 窗口都用 icon.ico（不存在时退回 sprites/icon.png）
        _ico = os.path.join(APP_DIR, "icon.ico")
        self.icon = QIcon(_ico if os.path.isfile(_ico) else os.path.join(SPRITE_DIR, "icon.png"))
        self.sprites = {}
        self.face_layers = {}
        if not USE_LAYERED:
            for name in FRAME_NAMES:
                path = os.path.join(SPRITE_DIR, f"{name}.png")
                if not os.path.exists(path):
                    raise SystemExit(f"缺少动作帧：{path}")
                self.sprites[name] = QPixmap(path)
            for name in ("eyes_closed", "mouth_open"):
                path = os.path.join(SPRITE_DIR, "layers", name + ".png")
                if os.path.exists(path):
                    self.face_layers[name] = QPixmap(path)

        self.cur_h = PET_H
        if not self.cfg.get("model_visible", True):
            self._apply_hidden_size()
        else:
            self._apply_sprite_size()

        # Live2D：模型画在 WebEngine 视图里，主窗口只负责位置 / 交互 / 气泡
        self.l2d_view = None
        self.l2d_ready = False
        self._l2d_talking = False
        self._l2d_focus_at = 0.0
        self._l2d_log = []
        if self.is_live2d() and self.cfg.get("model_visible", True):
            self._start_live2d()

        # 状态
        self.mode = "still"   # 固定位置：不再散步 / 跟随鼠标
        self.dir = "down"
        self.facing = 1
        self.target = None
        self.rest_until = 0
        self.cur_speed = 0.0
        self.action = None
        self.action_t = 0.0
        self.last_speak_tick = 0
        self.pose_override = None
        self.pose_start = 0
        self.pose_until = 0
        self.speak_until = 0
        self.last_active_t = 0
        self.click_times = []
        self.last_ai_poke = -999999     # 上一次让它开口的时间（毫秒），配合「间隔」用
        self.blink_t = 0.0
        self.blink_dir = 0
        self.blink_next = random.randint(2000, 5000)
        self.mouth_open = 0.0
        self.gaze = 0.0
        self.gaze_y = 0.0
        self.head_pose = 0.0
        self.swing = 0.0
        self.walk_phase = 0.0
        self.lift = 0.0
        self.alert_t = 0.0
        self.tilt = 0.0
        self.wave = 0.0
        self.tilt_target = 0.0
        self.tilt_next = 0
        self.t = 0
        self.jump_t = 0
        self.dragging = False
        self.drag_offset = None
        self.drag_start_pos = None
        self.last_line = ""
        self.last_press_pos = None
        
        # AI 相关
        self._say_queue = []    # 后台线程→主线程的气泡消息队列
        self._drop_queue = []   # 思考器对「拖进来的文件」的判断结果
        self._auto_queue = []   # 自动发送的回执（子线程→主线程）
        self._cmd_queue = []    # 自动执行命令的结果（子线程→主线程）
        self.send_dialog = None
        
        # 聊天暂停标志
        self.chat_paused = False
        
        # 聊天对话框 / 设置面板
        self.chat_dialog = ChatDialog(self)
        self.settings_dialog = None
        self.edit_dialog = None
        
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(TICK)

        # 单击延迟执行（双击要能取消它）
        self._click_timer = QTimer(self)
        self._click_timer.setSingleShot(True)
        self._click_timer.timeout.connect(self._on_single_click)

        # 台词表热重载：改完 台词.json 存盘，几秒内自动生效
        self._texts_mtime = self._texts_stamp()
        self._texts_timer = QTimer(self)
        self._texts_timer.timeout.connect(self._watch_texts)
        self._texts_timer.start(4000)

        self.bubble = SpeechBubble(self)

        # 托盘
        self.tray = QSystemTrayIcon(self.icon, self)
        self.tray.setContextMenu(self._build_menu())
        self.tray.activated.connect(self._on_tray_activated)
        self._tray_dbl_at = -1e9
        self._tray_click_timer = QTimer(self)
        self._tray_click_timer.setSingleShot(True)
        self._tray_click_timer.setInterval(QApplication.doubleClickInterval())
        self._tray_click_timer.timeout.connect(self._on_tray_trigger)
        self.tray.show()

        x, y = self._startup_position(self.cfg.get("x"), self.cfg.get("y"))
        self.move(x, y)
        self.snap_into_screen()
        if self.cfg.get("passthrough", False):
            self._apply_passthrough(True)
        # 主体是托盘：启动后看上次桌宠是显示还是隐藏，记住状态，不强制显示
        if bool(self.cfg.get("pet_visible", True)):
            self._show_pet()
        self._save_cfg()

    def _startup_position(self, x, y):
        """上次的位置如果落在已拔掉的屏幕上，就回到主屏右下角"""
        geo = QApplication.primaryScreen().availableGeometry()
        fallback = (geo.right() - self.width() - 80, geo.bottom() - self.height() - 60)
        if x is None or y is None:
            return fallback
        probe = QRect(int(x), int(y), self.width(), self.height())
        if not any(s.availableGeometry().intersects(probe) for s in QApplication.screens()):
            return fallback
        return int(x), int(y)

    # ---------- AI 方法 ----------
    def _ai_key(self):
        """新字段优先，老配置的 ds_api_key 还能直接用"""
        return (self.cfg.get("ai_key") or self.cfg.get("ds_api_key") or "").strip()

    def _ai_ready(self):
        """配了 Key 才算「接了 AI」；没配就是纯本地版"""
        return bool(self._ai_key())

    def _ai_provider(self):
        return self.thinker.provider

    def _thinker_model(self):
        return self.thinker.model

    def _seed_memory(self):
        """第一次开 AI 时把已知的联系人写进记忆，省得它两眼一抹黑"""
        if not self.memory.facts.get("contacts"):
            for addr, alias, _count in self.memory.top_targets(8):
                if alias:
                    self.memory.add_contact(alias, addr)
        if not self.memory.persona:
            self.memory.set_persona(**memory.DEFAULT_PERSONA)


    # ---------- Live2D ----------
    def is_live2d(self):
        return getattr(getattr(self, "model", None), "spec", None) is not None and \
            self.model.spec.kind == LIVE2D_KIND

    def _start_live2d(self):
        """建 WebEngine 视图并开始加载模型；失败只提示，不回退到别的模型"""
        if live2d_view is None:
            self._l2d_log.append("Live2D 模块不可用：%s" % _LIVE2D_IMPORT_ERR)
            print("Live2D 模块不可用:", _LIVE2D_IMPORT_ERR)
            return
        try:
            view = live2d_view.Live2DView(self.model.spec.id, os.path.basename(self.model.entry_path),
                                          self.model.spec.label, self)
        except Exception as ex:
            self._l2d_log.append("Live2D 视图创建失败：%s" % ex)
            print("Live2D 视图创建失败:", ex)
            return
        view.setGeometry(0, 0, self.width(), self.height())
        view.modelReady.connect(self._on_l2d_ready)
        view.modelError.connect(self._on_l2d_error)
        view.loadFailed.connect(self._on_l2d_error)
        view._bridge.log.connect(self._l2d_log_line)
        view.show()
        view.load()
        self.l2d_view = view
        view.modelReady.connect(lambda _i: self._l2d_push_gaze(), Qt.ConnectionType.SingleShotConnection)

    def _l2d_log_line(self, msg):
        self._l2d_log.append(str(msg))
        if len(self._l2d_log) > 20:
            del self._l2d_log[:-20]

    def _on_l2d_ready(self, _info):
        self.l2d_ready = True
        self._l2d_sync()

    def _on_l2d_error(self, msg):
        self._l2d_log_line(str(msg))
        print("Live2D:", msg)

    def _l2d_poll(self):
        """每 tick 调：同步说话口型 / 鼠标视线"""
        if not self.l2d_ready or self.l2d_view is None:
            return
        now_ms = self.t * TICK
        talking = now_ms < self.speak_until and not self.dragging and not self.bubble.notice_open
        if talking != self._l2d_talking:
            self._l2d_talking = talking
            self.l2d_view.set_talking(talking)
        if now_ms - self._l2d_focus_at >= 60:
            self._l2d_focus_at = now_ms
            self._l2d_push_gaze()

    def _l2d_push_gaze(self):
        """把 «鼠标相对屏幕中心» 的方向直接推给 Live2D（头转 + 眼球）"""
        if self.l2d_ready and self.l2d_view is not None:
            fx, fy = self._gaze_target()
            self.l2d_view.focus(fx, -fy)

    def _l2d_sync(self):
        """把当前姿势映射成表情 / 动作，打给 Live2D"""
        if not self.l2d_ready or self.l2d_view is None:
            return
        pose = self.pose_override
        if pose is None and self.bubble is not None and self.bubble.notice_open:
            pose = "提醒"
        spec = LIVE2D_POSE.get(pose)
        if not spec:
            return
        expr, motion = spec
        if expr:
            self.l2d_view.set_expression(expr)
        if motion:
            self.l2d_view.play_motion(motion)

    def _resize_l2d(self):
        view = getattr(self, "l2d_view", None)
        if view is not None:
            view.setGeometry(0, 0, self.width(), self.height())

    # ---------- 绘制 ----------
    def paintEvent(self, _):
        if not self.model_visible():
            self._paint_dot()
            return
        if self.is_live2d():
            return      # Live2D 由上面的 WebEngine 视图直接画到窗口上
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        now = self.t * TICK / 1000.0

        cx = self.width() / 2
        walking = self.target is not None and self.cur_speed > 40 and not self.dragging
        talking = self.t * TICK < self.speak_until and not walking
        # 所有形变由连续相位驱动，不再靠两帧来回硬切（两帧差异达 70%，淡化只会双影）
        idle_w = math.sin(now * 2.2)
        if walking:
            phase = now * 2 * math.pi / 0.52      # 一个步态周期 0.52s
            sway = math.sin(phase) * 2.0
            bob = -abs(math.sin(phase)) * 6.0
            breathe = 1.5 * math.sin(phase * 2)
        elif talking:
            sway = idle_w * 0.6
            bob = math.sin(now * 12.0) * 1.2
            breathe = 0.0
        else:
            sway = idle_w * 0.9
            bob = 0.0
            breathe = 1.5 * idle_w              # 用位移代替整图缩放，边缘不再重采样抖动
        jump = -abs(math.sin(self.jump_t * 3.14159)) * 7 * self.jump_t if self.jump_t > 0 else 0
        act_rot = act_sx = act_sy = 0.0
        if self.action == "sway":
            act_rot = math.sin(self.action_t * 3.14159 * 2) * 3.5 * self.action_t
        elif self.action == "stretch":
            act_sy = 0.02 * math.sin(self.action_t * 3.14159)
            act_sx = -0.012 * math.sin(self.action_t * 3.14159)

        frame = self._current_frame()
        sway += self.gaze * 0.6
        src_w = self.model.width if USE_LAYERED else self.sprites[frame].width()
        src_h = self.model.height if USE_LAYERED else self.sprites[frame].height()
        ph = src_h * (1 + act_sy)
        pw = src_w * (1 + act_sx)
        dx = cx - pw / 2
        bottom = self.height() - MARGIN
        dy = bottom - ph + jump + bob + breathe
        p.save()
        p.translate(cx, bottom)
        p.rotate(sway + act_rot)
        p.translate(-cx, -bottom)
        if self.facing < 0:
            p.translate(cx, 0)
            p.scale(-1, 1)
            p.translate(-cx, 0)
        if USE_LAYERED:
            self.model.paint(p, QRectF(dx, dy, pw, ph), Pose(
                blink=self.blink_t, gaze_x=self.gaze, gaze_y=self.gaze_y,
                mouth=self.mouth_open, head=self.head_pose,
                breath=math.sin(now * 2.0), swing=self.swing,
                tilt=self.tilt, time=now,
            ))
        else:
            pix = self.sprites[frame]
            p.drawPixmap(QRectF(dx, dy, pw, ph), pix, QRectF(0, 0, pix.width(), pix.height()))
        if not USE_LAYERED and frame in LAYERED_FRAMES and self.face_layers:
            src = QRectF(0, 0, pix.width(), pix.height())
            full = QRectF(dx, dy, pw, ph)
            if self.blink_t > 0 and "eyes_closed" in self.face_layers:
                p.save()
                p.setOpacity(self.blink_t)
                p.drawPixmap(full, self.face_layers["eyes_closed"], src)
                p.restore()
            if self.mouth_open > 0 and "mouth_open" in self.face_layers:
                x0, y0, x1, y1 = FACE_MOUTH_BOX
                sx, sy = pw / pix.width(), ph / pix.height()
                mh = (y1 - y0) * sy * (0.45 + 0.55 * self.mouth_open)
                p.save()
                p.setOpacity(min(1.0, self.mouth_open + 0.25))
                p.drawPixmap(QRectF(dx + x0 * sx, dy + y1 * sy - mh,
                                    (x1 - x0) * sx, mh),
                             self.face_layers["mouth_open"],
                             QRectF(x0, y0, x1 - x0, y1 - y0))
                p.restore()
        p.restore()

    def play_pose(self, name, ms):
        """临时动作：播完自动回落到常规状态"""
        self.pose_override = name
        self.pose_start = self.t * TICK
        self.pose_until = self.pose_start + ms
        self._l2d_sync()

    def _current_frame(self):
        """按优先级挑当前动作，再算这一 tick 该画哪一帧"""
        now = self.t * TICK
        bubble = getattr(self, "bubble", None)
        if (self.pose_override == "提醒入场" and bubble is not None
                and not bubble.notice_open):
            self.pose_override = None   # 通知已确认，别再举着手指
        if self.dragging:
            pose = "被拎起"
        elif self.pose_override and now < self.pose_until:
            pose = self.pose_override
        else:
            self.pose_override = None
            if bubble is not None and bubble.notice_open:
                pose = "提醒"
            elif now < self.speak_until:
                pose = "说话"
            elif self.target is not None and self.cur_speed > 40:
                pose = "走动"
            else:
                pose = "待机"
        frames, ms, loop = ACTIONS[pose]
        if len(frames) == 1:
            return frames[0]
        idx = (int(now / ms) % len(frames)) if loop else min(
            len(frames) - 1, int((now - self.pose_start) / ms))
        return frames[idx]

    def _set_dir(self, d, facing=None):
        self.dir = d
        if facing is not None:
            self.facing = facing

    def _gaze_target(self):
        """鼠标相对当前屏幕中心的位移 → 视线值（-1~1）

        屏幕正中即平视；往右/往右上看为正，往左/往下为负。
        用 tanh 软饱和，远端不会死贴在 ±1 上，避免瞳孔卡在眼白边缘。
        """
        cur = QCursor.pos()
        scr = self.screen() or QApplication.primaryScreen()
        geo = scr.geometry() if scr else QRect(0, 0, 1920, 1080)
        dx = (cur.x() - (geo.x() + geo.width() / 2.0)) / max(240.0, geo.width() * GAZE_SPAN_X)
        dy = (cur.y() - (geo.y() + geo.height() / 2.0)) / max(180.0, geo.height() * GAZE_SPAN_Y)
        ox = float(self.cfg.get("gaze_offset_x", GAZE_OFFSET_X) or 0.0)
        oy = float(self.cfg.get("gaze_offset_y", GAZE_OFFSET_Y) or 0.0)
        return (max(-1.0, min(1.0, math.tanh(dx) + ox)),
                max(-1.0, min(1.0, math.tanh(dy) + oy)))

    def _update_face(self, now_ms):
        """眨眼随机触发、说话口型连续开合、视线跟随鼠标相对屏幕中心的位移"""
        frame = self._current_frame()
        blinkable = True if USE_LAYERED else (frame in LAYERED_FRAMES and self.face_layers)
        can_blink = blinkable and not self.dragging and not self.bubble.notice_open
        if self.blink_dir == 0 and can_blink and now_ms >= self.blink_next:
            self.blink_dir = 1
        if self.blink_dir > 0:
            self.blink_t = min(1.0, self.blink_t + 0.34)
            if self.blink_t >= 1.0:
                self.blink_dir = -1
        elif self.blink_dir < 0:
            self.blink_t = max(0.0, self.blink_t - 0.22)
            if self.blink_t <= 0.0:
                self.blink_dir = 0
                self.blink_next = now_ms + random.randint(3000, 6500)
        if now_ms < self.speak_until and (USE_LAYERED or "mouth_open" in self.face_layers):
            self.mouth_open = 0.35 + 0.65 * abs(math.sin(now_ms / 1000.0 * 11))
        else:
            self.mouth_open = max(0.0, self.mouth_open - 0.15)
        tx, ty = self._gaze_target()
        self.gaze += (tx - self.gaze) * 0.12
        self.gaze_y += (ty - self.gaze_y) * 0.10
        head_target = POSE_HEAD.get(frame, 0.0) if USE_LAYERED else 0.0
        self.head_pose += (head_target - self.head_pose) * 0.12
        if self.target is not None:
            swing_target = math.sin(now_ms / 1000.0 * 3.0) * min(1.0, self.cur_speed / 200.0)
        else:
            swing_target = math.sin(now_ms / 1000.0 * 1.2) * 0.25
        self.swing += (swing_target - self.swing) * 0.10
        # 大幅度动作已关闭：走动 / 举手 / 挥手 / 拎起悬浮都不再触发
        self.walk_phase = 0.0
        self.lift = 0.0
        self.alert_t = 0.0
        self.wave = 0.0
        # 歪头：随机换目标 + 鼠标轻微带动，平滑趋近
        if now_ms >= self.tilt_next:
            self.tilt_target = random.uniform(-0.55, 0.55)
            self.tilt_next = now_ms + random.randint(3000, 6500)
        tilt_goal = self.tilt_target * 0.7 + self.gaze * 0.2
        self.tilt += (tilt_goal - self.tilt) * 0.028

    # ---------- 逻辑 ----------
    def tick(self):
        self.t += 1
        self._update_face(self.t * TICK)
        self._l2d_poll()

        # 处理后台线程（DeepSeek 等）排队的气泡消息，Qt 界面必须在主线程更新
        if self._say_queue:
            for text in self._say_queue:
                self.say(text)
            self._say_queue.clear()

        if self._drop_queue:
            self._drain_drop()
        if self._auto_queue:
            self._drain_auto()
        if self._cmd_queue:
            self._drain_cmd()
        self.bubble.follow()

        if self.jump_t > 0:
            self.jump_t = max(0.0, self.jump_t - 0.06)
        if self.action_t > 0:
            self.action_t = max(0.0, self.action_t - 0.018)
            if self.action_t == 0:
                self.action = None
        
        # 有没确认的通知时站着不动，免得气泡跟着跑、按钮点不着
        if self.chat_paused or self.bubble.notice_open:
            self.update()
            return
        
        if self.dragging:
            self.update()
            return
        now_ms = self.t * TICK

        # 固定位置：只保留待机台词与分层微表情，不再移动
        self.target = None
        self.cur_speed = 0.0
        self._maybe_idle_action()
        self.update()
        return

    def _auto_lines_on(self):
        """本地自动台词（待机随机话 / 被戳回嘴 / 拖拽吐槽）要不要出声。

        没手动设过就跟着 AI 状态走：接了 AI 就闭嘴让它说，免得两边抢气泡。
        """
        val = self.cfg.get("auto_lines")
        if val is None:
            return not self._ai_ready()
        return bool(val)

    def _maybe_idle_action(self):
        if not self._auto_lines_on():
            return
        if random.random() < 0.007 and self.t - self.last_speak_tick >= 1500:
            self.last_speak_tick = self.t
            self.say(random.choice(TEXTS["日常台词"]))

    def _queue_say(self, text):
        """后台线程调用：只入队，由主线程 tick 统一弹出显示（线程安全）"""
        self._say_queue.append(text)

    def _texts_stamp(self):
        try:
            return os.path.getmtime(TEXT_PATH)
        except OSError:
            return None

    def _watch_texts(self):
        stamp = self._texts_stamp()
        if stamp is None or stamp == self._texts_mtime:
            return
        self._texts_mtime = stamp
        if load_texts(TEXT_PATH):
            self.say("台词表更新啦")

    def say(self, text, inner=False):
        if text == self.last_line:
            return
        self.last_line = text
        if not self.isVisible():   # 鱼被藏起来时别在外面冒泡
            return
        if self.bubble.notice_open:  # 有没确认的通知时不许把它顶掉
            return
        self.bubble.show_text(text, "inner" if inner else "normal")
        self.speak_until = self.t * TICK + 2600
        self.last_active_t = self.t * TICK

    def set_auto_exec(self, on):
        self.cfg["ai_auto_exec"] = bool(on)
        self.cfg.pop("ai_auto_send", None)      # 老字段清掉，别两处打架
        self._save_cfg()
        self.say("确定了就直接做，做完告诉你" if on else "动手前会先问你")

    def set_poke_enabled(self, on):
        self.cfg["poke_enabled"] = bool(on)
        self._save_cfg()
        if on:
            self.say("可以戳我了")

    def set_poke_gap(self, sec):
        self.cfg["poke_gap"] = int(sec)
        self._save_cfg()

    def set_allow_cmd(self, on):
        self.cfg["ai_allow_cmd"] = bool(on)
        self._save_cfg()
        self.say("能跑脚本了，会先问你" if on else "不跑命令了")

    def set_auto_lines(self, on):
        self.cfg["auto_lines"] = bool(on)
        self._save_cfg()
        if on:
            self.say(random.choice(TEXTS["日常台词"]))

    def model_visible(self):
        return bool(self.cfg.get("model_visible", True))

    def set_model_visible(self, on):
        """显示 / 隐藏桌宠模型：隐藏时窗口缩成一个可拖的透明小方块，托盘、气泡、设置照常"""
        on = bool(on)
        self.cfg["model_visible"] = on
        self._save_cfg()
        if on:
            self._apply_sprite_size()
            self.move(self.x() - (self.width() // 2) + self.DOT // 2,
                       self.y() - (self.height() // 2) + self.DOT // 2)
            self.snap_into_screen()
            if self.is_live2d():
                if self.l2d_view is None:
                    self._start_live2d()
                else:
                    self.l2d_view.setGeometry(0, 0, self.width(), self.height())
                    self.l2d_view.show()
        else:
            self._apply_hidden_size()
            self.move(self.x() + (self.width() // 2) - self.DOT // 2,
                       self.y() + (self.height() // 2) - self.DOT // 2)
            self.snap_into_screen()
            if self.l2d_view is not None:
                self.l2d_view.hide()
        self.update()
        if getattr(self, "bubble", None):
            self.bubble.place()

    def set_theme(self, name):
        """切换软件风格：立即重刷设置 / 聊天 / 气泡 / 任务面板，并记住"""
        t = theme.set_current_theme(name)
        self.cfg["theme"] = t["id"]
        self._save_cfg()
        app = QApplication.instance()
        if app is not None:
            _apply_app_palette(app)
        self._apply_theme()

    def _apply_theme(self):
        """把当前主题应用到所有还活着的窗口"""
        if getattr(self, "chat_dialog", None) is not None:
            self.chat_dialog.setStyleSheet(CHAT_QSS())
        if getattr(self, "bubble", None) is not None:
            self.bubble.setStyleSheet(BUBBLE_QSS())
            self.bubble.update()
        dlg = getattr(self, "settings_dialog", None)
        if dlg is not None:
            dlg._apply_theme()
        wb = getattr(self, "workbench", None)
        if wb is not None:
            wb.apply_theme()
        tf = getattr(self, "_translate_float", None)
        if tf is not None:
            tf.apply_theme()
        self.update()

    def _paint_dot(self):
        """模型关掉时画的小圆点：提示这里还能拖 / 接通知"""
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t = theme.current()
        dot = QRectF(self.width() / 2 - 7, self.height() / 2 - 7, 14, 14)
        p.setPen(QPen(QColor(t["panel_border"]), 1))
        p.setBrush(QColor(t["accent"] if self._ai_ready() else "#c9d2e3"))
        p.drawEllipse(dot)

    def set_show_splash(self, on):
        self.cfg["show_splash"] = bool(on)
        self._save_cfg()

    # ---------- 鼠标事件 ----------
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.last_active_t = self.t * TICK
            self.last_press_pos = e.globalPosition().toPoint()
            self.dragging = False
            self.drag_start_pos = e.globalPosition().toPoint()
            self.chat_dialog.hide()
            self.chat_paused = True

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.MouseButton.LeftButton and self.drag_start_pos is not None:
            delta = e.globalPosition().toPoint() - self.drag_start_pos
            if not self.dragging and delta.manhattanLength() > 6:
                self.dragging = True
                self.drag_offset = e.globalPosition().toPoint() - QPoint(self.x(), self.y())
            if self.dragging and self.drag_offset is not None:
                pos = e.globalPosition().toPoint() - self.drag_offset
                self.move(pos)
                if self.l2d_ready and self.l2d_view is not None:
                    self.l2d_view.set_mirror(delta.x() > 12)
                if abs(delta.x()) > 10:
                    self._set_dir("left" if delta.x() < 0 else "right", 1 if delta.x() < 0 else -1)
                self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            if self.dragging:
                self.last_active_t = self.t * TICK
                self.dragging = False
                self.drag_offset = None
                self.drag_start_pos = None
                self._set_dir("down", 1)
                if self.l2d_ready and self.l2d_view is not None:
                    self.l2d_view.set_mirror(False)
                    self.l2d_view.set_talking(False)
                self.target = None
                self.rest_until = self.t * TICK + random.randint(6000, 14000)
                if random.random() < 0.5 and self._auto_lines_on():
                    self.say(random.choice(TEXTS["拖拽"]))
            else:
                # 延后 230ms 再当单击处理：双击会先发一次 release，
                # 不延后的话「双击开聊天」会顺带 rua 一下、白花一次 AI 请求
                self._click_timer.start(230)
            self.last_press_pos = None
            self.drag_start_pos = None
            self.chat_paused = False

    def mouseDoubleClickEvent(self, e):
        """双击鱼身 = 打开聊天框（单击还是摸头，不然每次 rua 都弹窗）"""
        if e.button() == Qt.MouseButton.LeftButton and not self.dragging:
            self._click_timer.stop()     # 取消刚排上的单击动作
            self.click_times.clear()     # 双击别再触发"连点三次生气"
            self.dragging = False
            self.drag_start_pos = None
            self.chat_paused = False
            self._show_chat_dialog()
            e.accept()
            return
        super().mouseDoubleClickEvent(e)

    def _on_single_click(self):
        """单击摸头；2 秒内连点三次会生气"""
        if not self.cfg.get("poke_enabled", True):
            return          # 用户把「戳一戳回应」关了，就别自作多情
        now = self.t * TICK
        self.last_active_t = now
        self.click_times = [x for x in self.click_times if now - x < 2000]
        self.click_times.append(now)
        times = len(self.click_times)      # 连点计数要在 clear 之前取
        if times >= 3:
            self.click_times.clear()
            self.play_pose("生气", 1400)
        elif random.random() < 0.7:
            self.play_pose("摸头", 840)
            QTimer.singleShot(880, lambda: self.play_pose("害羞", 900))
        else:
            self.play_pose("叉腰", 1100)
        if random.random() < 0.6 and self._auto_lines_on():
            self.say(random.choice(TEXTS["互动回嘴"]))
        self.memory.log("poke", describe_poke(times))
        self._think_poke(times)

    def _think_poke(self, times=1):
        """被戳时让思考器判断「他就是想 rua 我」并回一句；没 Key 就不联网"""
        if not self._ai_ready() or self._ai_busy:
            return
        if self.chat_dialog.isVisible():
            return      # 正在聊天，别让迟到的 rua 回复把刚说的话顶掉
        gap = int(float(self.cfg.get("poke_gap", 3)) * 1000)
        now = self.t * TICK
        if gap > 0 and now - self.last_ai_poke < gap:
            return      # 间隔内的戳只做本地反应，不再花钱问模型
        self.last_ai_poke = now
        self._seed_memory()
        self._ai_busy = True

        def worker():
            try:
                d = self.thinker.think(describe_poke(times), kind="poke", allow_actions=False)
                if d.get("say"):
                    self._say_queue.append(d["say"])
            except Exception:
                pass          # 失败就静默：本地台词已经说过了，不用弹错
            finally:
                self._ai_busy = False

        threading.Thread(target=worker, daemon=True).start()

    # ---------- 拖文件进来 ----------
    def dragEnterEvent(self, e):
        md = e.mimeData()
        ok = md.hasUrls() and any(u.isLocalFile() and os.path.isfile(u.toLocalFile())
                                  for u in md.urls())
        if ok:
            e.acceptProposedAction()
        else:
            e.ignore()

    def dropEvent(self, e):
        paths = [u.toLocalFile() for u in e.mimeData().urls()
                 if u.isLocalFile() and os.path.isfile(u.toLocalFile())]
        if not paths:
            e.ignore()
            return
        e.acceptProposedAction()
        if len(paths) > 1:
            self.say("一次拖一个就好，我手小")
        self._handle_drop(paths[0])

    def _inbox(self, path):
        """先把文件收进工作台，后面无论发走还是改它，都有个稳定副本"""
        try:
            dest = actions.inbox_copy(path)
            self.memory.log("inbox", "把 %s 收进了工作台 inbox"
                            % os.path.basename(dest), file=os.path.basename(dest))
            return dest
        except Exception as ex:
            print("收进工作台失败:", ex)
            return ""

    def _handle_drop(self, path):
        """拖文件 = 一次「你替我处理一下」的请求。先收进工作台，再让它判断要干嘛"""
        name = os.path.basename(path)
        try:
            size = os.path.getsize(path)
        except OSError:
            size = 0
        self.last_active_t = self.t * TICK
        self.memory.log("drop", "主人把 %s（%s）拖到我身上" % (name, _fmt_size(size)),
                        file=name, size=size)
        self.play_pose("被拎起", 720)

        inbox = self._inbox(path)
        target = inbox or path      # 后续操作都用工作台里的那份

        if not self._ai_ready():
            self.say("收进工作台了，要发给谁？")
            self._open_send_dialog(target, reason="还没配 AI，肥鱼不会自己挑人，你来定")
            return

        self._seed_memory()
        self.say("收进工作台了，我想想你要我干嘛…")
        self._drop_src = target

        def worker():
            try:
                d = self.thinker.think(describe_drop(path, size, inbox), kind="drop_file")
                self._drop_queue.append(("decided", target, d))
            except Exception as ex:
                self._drop_queue.append(("fallback", target, str(ex)))

        threading.Thread(target=worker, daemon=True).start()

    def _drain_drop(self):
        if not self._drop_queue:
            return
        kind, path, payload = self._drop_queue.pop(0)
        if kind == "decided" and isinstance(payload, dict):
            self._apply_decision(payload, dropped_path=path)
            if (payload.get("action") or "none") == "none":
                # 它没动手，多半是在问「这文件要干嘛」→ 顺手把聊天面板叫出来
                QTimer.singleShot(700, self._open_chat_for_drop)
        else:
            self._open_send_dialog(path, "", "",
                                   "肥鱼这回没想明白（%s），你直接告诉我发给谁"
                                   % str(payload)[:40])

    # ---------- 决策 → 动作 ----------
    def _apply_decision(self, d, dropped_path=None):
        """所有入口（拖文件 / 聊天 / 以后的事件）最终都走这里落地"""
        if d.get("say"):
            self.say(d["say"])
        act = d.get("action") or "none"
        if act == "send_file":
            self._decide_send(d, dropped_path)
        elif act == "write_file":
            if self._sure_and_auto(d):
                self._auto_write(d)
            else:
                self._start_write(d)
        elif act == "run_command":
            if not self.cfg.get("ai_allow_cmd", True):
                self.say("命令执行被我关掉了，去设置里开")
            elif self._sure_and_auto(d):
                self._auto_command(d)
            else:
                self.say("我不太确定，先给你看一眼")
                self._start_command(d)
        elif act == "send_message":
            # 还没做「只发文字」的确认卡，先别偷偷发
            self.memory.log("decide", "想做 send_message，但这个动作还没实现")

    def _open_chat_for_drop(self):
        if not self.isVisible():
            return
        self.chat_dialog.focus_file = self._rel_path(getattr(self, "_drop_src", ""))
        self.chat_dialog.popup_near()
        self.chat_dialog.input.setPlaceholderText("告诉肥鱼这个文件要拿来做什么…")

    def _rel_path(self, path):
        """把绝对路径压成模型认得的写法：桌面/xx · inbox/xx · workspace/xx"""
        if not path:
            return ""
        p = os.path.realpath(path)
        pairs = ((paths.WORKSPACE_INBOX, "inbox/"), (paths.WORKSPACE_DIR, "workspace/"),
                 (paths.desktop_dir(), "桌面/"))
        for base, tag in pairs:
            base = os.path.realpath(base)
            if os.path.commonpath([p, base]) == base:
                rel = os.path.relpath(p, base).replace(os.sep, "/")
                return tag + rel
        return p

    IP_RE = r"(\d{1,3}(?:\.\d{1,3}){3}(?::\d{1,5})?)"

    def _looks_like_send(self, text, focus_file):
        """判断这句是不是「把这个文件发给某人」——用户原话优先于模型的判断"""
        if not focus_file:
            return False
        text = (text or "").strip()
        if not text or len(text) > 60:
            return False
        if not re.search(r"发|传|转给|给", text):
            return False
        if re.search(r"消息|文字|改|写|替换|保存|另存|转成|总结", text):
            return False        # 这几类是别的动作，别当成发文件
        if not re.search(r"这个|这张|图|文件|附件|它|png|jpg|jpeg|xlsx|docx|pdf|csv|txt|md", text):
            return False
        return bool(self._guess_target(text))

    def _apply_direct_send(self, text, focus_file, say=""):
        """用户说得很明确：直接发，不再看模型想干什么"""
        target = self._guess_target(text)
        if not target:
            return False
        alias = self._alias_of(target)
        if say:
            self.say(say)
        self.memory.log("direct_send", "按主人说的，把 %s 发给 %s"
                        % (os.path.basename(focus_file), alias or target))
        self._decide_send({"action": "send_file", "to": alias or target,
                           "task": "", "confidence": 0.95}, focus_file)
        return True

    def _alias_of(self, target):
        """同一个地址可能有好几个别名，取最长的那个（更像人名，也更好看）"""
        best = ""
        for alias, addr in self.memory.contacts().items():
            if addr == target and len(alias) > len(best):
                best = alias
        return best

    def _guess_target(self, text):
        """从一句话里认出要发给谁：先看 IP，再看通讯录别名"""
        m = re.search(self.IP_RE, text or "")
        if m:
            return self.memory.resolve(m.group(1)) or m.group(1)
        for alias, addr in self.memory.contacts().items():
            if alias and alias in (text or ""):
                return addr
        return ""

    def _decide_send(self, d, path):
        # 传进来的可能是「inbox/xx.png」这种相对写法，发之前先落成绝对路径
        if path and not os.path.isabs(path):
            try:
                path = actions.resolve(path, self.cfg, check_ext=False)   # 发文件不挑扩展名
            except actions.ActionError as ex:
                self.say(str(ex)[:20])
                return
        if not path and d.get("path"):
            try:
                path = actions.resolve(d["path"], self.cfg, check_ext=False)
            except actions.ActionError as ex:
                self.say(str(ex)[:20])
                return
        if not path:
            self.say("没有文件可发呀")
            return
        name = os.path.basename(path)
        raw = d.get("to") or ""
        target = self.memory.resolve(raw) if raw else ""
        if not target:
            self.memory.log("decide", "肥鱼没看出 %s 该发给谁" % name)
            self._open_send_dialog(path, "", "", "肥鱼没推断出该发给谁，你告诉我发给谁")
            return
        self.memory.log("decide", "肥鱼打算把 %s 发给 %s" % (name, raw or target),
                        to=target, alias=raw)
        # 推断得够有把握就自己发，否则回来问一句
        if self._auto_send_on() and d.get("confidence", 0) >= AUTO_SEND_MIN_CONF:
            self._auto_send(path, target, d.get("task") or "", raw)
        else:
            reason = ("肥鱼猜你要发给「%s」，但把握只有 %.0f%%，确认一下？"
                      % (raw or target, d.get("confidence", 0) * 100))
            self._open_send_dialog(path, target, d.get("task") or "", reason)

    def _start_write(self, d):
        """改文件：路径守卫 → 算 diff → 确认卡；任何一步不过就直接说话不硬来"""
        try:
            path = actions.resolve(d.get("path"), self.cfg)
            plan = actions.plan_write(path, d.get("content") or "")
        except actions.ActionError as ex:
            self.say(str(ex)[:20])
            self.memory.log("write_blocked", "没敢改文件：%s" % ex)
            return
        if plan["same"]:
            self.say("看了下，内容一样，不用改")
            return
        self.memory.log("plan_write", "准备改 %s（+%d/-%d 行）"
                        % (plan["name"], plan["added"], plan["removed"]))
        self._open_edit_dialog(plan, d.get("reason") or "")

    def _auto_write(self, d):
        """不问了：直接备份 + 落盘，然后把结果说清楚"""
        try:
            path = actions.resolve(d.get("path"), self.cfg)
            plan = actions.plan_write(path, d.get("content") or "")
        except actions.ActionError as ex:
            self.say(str(ex)[:20])
            self.memory.log("write_blocked", "没敢改文件：%s" % ex)
            return
        if plan["same"]:
            self.say("看了下，内容一样，不用改")
            return
        try:
            backup = actions.apply_write(plan)
        except Exception as ex:
            self.say("写失败了，%s" % str(ex)[:14])
            self.memory.log("write_fail", "%s 没改成：%s" % (plan["name"], ex))
            return
        self.memory.log("write_file", "改了 %s（+%d/-%d 行）"
                        % (plan["name"], plan["added"], plan["removed"]),
                        file=plan["name"], note=os.path.dirname(plan["path"]))
        self.memory.set_fact("last_edited", plan["path"])
        self.ai_log.add_run(cmd="写入 %s" % plan["path"],
                            cwd=os.path.dirname(plan["path"]), ok=True,
                            output=self._diff_brief(plan))
        self.pet_happy("改好了：%s" % plan["name"])

    @staticmethod
    def _diff_brief(plan):
        lines = [ln for ln in (plan["diff"] or "").splitlines()
                 if ln.startswith(("+", "-")) and not ln.startswith(("+++", "---"))]
        return "\n".join(lines[:40]) or "（内容无变化）"

    def _auto_command(self, d):
        """不问了：直接跑，输出回聊天 + 记一条执行记录"""
        try:
            plan = actions.plan_command(d.get("cmd") or "", self.cfg)
        except actions.ActionError as ex:
            self.say(str(ex)[:22])
            self.memory.log("cmd_blocked", "没敢跑命令：%s" % ex)
            return
        self.memory.log("run_command", "自己跑了：%s" % plan["display"])

        def worker():
            t0 = time.time()
            ok, out = actions.run_command(plan)
            self._cmd_queue.append((ok, out, plan, time.time() - t0))

        threading.Thread(target=worker, daemon=True).start()

    def _drain_cmd(self):
        while self._cmd_queue:
            ok, out, plan, dt = self._cmd_queue.pop(0)
            self.ai_log.add_run(cmd=plan["display"], cwd=plan["cwd"],
                                ok=ok, output=out, ms=dt)
            brief = " / ".join((out or "").strip().splitlines()[:2])[:70]
            self.chat_dialog._append_sys("命令%s：%s" % ("成功" if ok else "失败", brief))
            if ok:
                self.memory.log("run_ok", "%s → %s" % (plan["display"], brief))
                self.say("跑完了")
            else:
                self.memory.log("run_fail", "%s → %s" % (plan["display"], brief))
                self.say("没跑通，看记录里的输出")

    def _start_command(self, d):
        """执行命令：静态校验 → 确认卡 → 后台跑"""
        if not self.cfg.get("ai_allow_cmd", True):
            self.say("命令执行被我关掉了，去设置里开")
            return
        try:
            plan = actions.plan_command(d.get("cmd") or "", self.cfg)
        except actions.ActionError as ex:
            self.say(str(ex)[:22])
            self.memory.log("cmd_blocked", "没敢跑命令：%s" % ex)
            return
        self.memory.log("plan_cmd", "准备跑：%s" % plan["display"])
        self._open_command_dialog(plan, d.get("reason") or "")

    def _open_command_dialog(self, plan, reason=""):
        old = getattr(self, "cmd_dialog", None)
        if old is not None:
            try:
                old.close()
            except Exception:
                pass
        dlg = CommandDialog(self, plan, reason)
        dlg.done_run.connect(lambda ok, out: self._on_command_done(dlg, ok, out))
        dlg.finished.connect(lambda _r: dlg.deleteLater())
        self.cmd_dialog = dlg
        geo = (self.screen() or QApplication.primaryScreen()).availableGeometry()
        dlg.move(geo.center().x() - dlg.width() // 2,
                 geo.center().y() - dlg.height() // 2)
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def _on_command_done(self, dlg, ok, out):
        self.ai_log.add_run(cmd=dlg.plan["display"], cwd=dlg.plan["cwd"],
                            ok=ok, output=out)
        head = (out or "").strip().splitlines()[:2]
        brief = " / ".join(h.strip() for h in head if h.strip())[:60] or "（没有输出）"
        if ok:
            self.memory.log("run_command", "跑了 %s → 成功：%s"
                            % (dlg.plan["display"], brief))
            self.say("跑完了")
        else:
            self.memory.log("run_command", "跑了 %s → 失败：%s"
                            % (dlg.plan["display"], brief))
            self.say("没跑通，你看下窗口里的报错")
        # 结果也写进聊天面板，方便接着聊
        self.chat_dialog._append_sys("命令输出：%s" % brief)

    def _open_edit_dialog(self, plan, reason=""):
        old = getattr(self, "edit_dialog", None)
        if old is not None:
            try:
                old.close()
            except Exception:
                pass
        dlg = FileEditDialog(self, plan, reason)
        dlg.done_edit.connect(lambda ok, msg: self._on_edit_done(dlg, ok, msg))
        dlg.finished.connect(lambda _r: dlg.deleteLater())
        self.edit_dialog = dlg
        geo = (self.screen() or QApplication.primaryScreen()).availableGeometry()
        dlg.move(geo.center().x() - dlg.width() // 2,
                 geo.center().y() - dlg.height() // 2)
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def _on_edit_done(self, dlg, ok, msg):
        name = dlg.plan["name"]
        if ok:
            self.memory.log("write_file", "改了 %s（+%d/-%d 行）"
                            % (name, dlg.plan["added"], dlg.plan["removed"]),
                            file=name)
            self.memory.set_fact("last_edited", dlg.plan["path"])
            self.pet_happy(msg)
            QTimer.singleShot(700, dlg.reject)
        else:
            self.memory.log("write_fail", "%s 没改成：%s" % (name, msg))
            dlg.lb_note.setText(msg)
            dlg.btn_ok.setEnabled(True)
            dlg._busy = False
            self.say("没写进去，你看看是不是没权限")

    def pet_happy(self, msg=""):
        self.say(msg[:24] if msg else "改好了")
        self.play_pose("挥手", 900)

    # ---------- 自动发送 ----------
    def _sure_and_auto(self, d):
        """开了「确定就执行」+ 模型自报把握够高，才不问直接做"""
        if not self._auto_exec_on():
            return False
        return float(d.get("confidence", 0) or 0) >= AUTO_EXEC_MIN_CONF

    def _auto_exec_on(self):
        """「确定了就直接执行」：发送 / 改文件 / 跑命令都不再问一遍"""
        return bool(self.cfg.get("ai_auto_exec", True))

    def _auto_send_on(self):
        return self._auto_exec_on()

    def _auto_send(self, path, addr, task, alias=""):
        """推断得够有把握：不问了，直接发；回执走 _auto_queue 回到主线程"""
        sender = self.cfg.get("device_name") or socket.gethostname()

        def worker():
            try:
                net_send_file(addr, sender, path, task=task)
                self._auto_queue.append((True, "", path, addr, task, alias))
            except Exception as ex:
                self._auto_queue.append((False, _net_error_text(ex), path, addr, task, alias))

        threading.Thread(target=worker, daemon=True).start()

    def _drain_auto(self):
        while self._auto_queue:
            ok, err, path, addr, task, alias = self._auto_queue.pop(0)
            name = os.path.basename(path)
            who = alias or addr
            if ok:
                self.memory.log("send_file", "自己把 %s 发给了 %s" % (name, who),
                                to=addr, alias=alias, file=name,
                                note=("任务：" + task) if task else "AI 推断后自动发送")
                self.memory.set_fact("last_target", addr)
                self.say("不用问，%s 就是它" % who)
                self.play_pose("挥手", 900)
            else:
                self.memory.log("send_fail", "%s 没发出去：%s" % (name, err), to=addr)
                self.say("没发出去，%s" % err[:14])
                self._open_send_dialog(path, addr, task,
                                       "自动发送失败（%s），手动再试一次？" % err[:30])

    def _open_send_dialog(self, path, target="", task="", reason=""):
        old = getattr(self, "send_dialog", None)
        if old is not None:
            try:
                old.close()
            except Exception:
                pass
        dlg = SendFileDialog(self, path, target, task, reason)
        dlg.done_send.connect(lambda ok, msg: self._on_send_done(dlg, ok, msg))
        dlg.finished.connect(lambda _r: dlg.deleteLater())
        self.send_dialog = dlg
        geo = (self.screen() or QApplication.primaryScreen()).availableGeometry()
        dlg.move(geo.center().x() - dlg.width() // 2,
                 geo.center().y() - dlg.height() // 2)
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def _on_send_done(self, dlg, ok, msg):
        res = dlg.send_result or (ok, msg, "", "")
        ok, msg, addr, task = res
        name = os.path.basename(dlg.path)
        alias = ""
        for a, ad in self.memory.contacts().items():
            if ad == addr:
                alias = a
                break
        if ok:
            self.memory.log("send_file",
                            "把 %s 发给了 %s" % (name, alias or addr),
                            to=addr, alias=alias, file=name,
                            note=("任务：" + task) if task else "")
            self.memory.set_fact("last_target", addr)
            dlg.lb_result.setText("✅ " + msg)
            dlg.btn_cancel.hide()
            dlg.btn_send.hide()
            QTimer.singleShot(900, dlg.reject)
            self.say("交给 %s 了，等它回话" % (alias or addr))
            self.play_pose("挥手", 900)
        else:
            dlg.lb_result.setText("❌ " + msg)
            dlg.btn_send.setEnabled(True)
            dlg.btn_cancel.setEnabled(True)
            dlg._busy = False
            self.say("没发出去，对方可能没上线")

    def _show_chat_dialog(self):
        if not self._ai_ready():
            self.say("先在「设置 → AI」里填个 Key 吧")
            self.chat_paused = False
            self._open_settings()
            return
        self.chat_paused = True
        self.chat_dialog.popup_near()

    def _show_ai_log(self):
        """托盘进来直接落在「设置 → 记录」那一页"""
        self._open_settings()
        if self.settings_dialog is not None:
            self.settings_dialog._switch_tab("log")

    def _build_menu(self):
        """托盘右键菜单：只留 显示/隐藏、设置、退出"""
        m = QMenu(self)
        m.setWindowFlags(m.windowFlags() | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.NoDropShadowWindowHint)
        m.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        m.setStyleSheet(TRAY_MENU_QSS())
        pet_on = bool(self.cfg.get("pet_visible", True))
        act_vis = m.addAction("隐藏 Ciallo~" if pet_on else "显示 Ciallo~")
        act_vis.triggered.connect(self.toggle_visible)
        m.addSeparator()
        act_chat = m.addAction("和肥鱼说话…")
        act_chat.triggered.connect(self._show_chat_dialog)
        act_log = m.addAction("AI 思考记录…")
        act_log.triggered.connect(self._show_ai_log)
        m.addSeparator()
        act_wb = m.addAction("工作台…")
        act_wb.triggered.connect(self._open_workbench)
        act_tr = m.addAction("翻译浮窗")
        act_tr.setCheckable(True)
        act_tr.setChecked(self._translate_showing())
        act_tr.triggered.connect(self._toggle_translate_float)
        act_wb_dir = m.addAction("打开 AI 工作区目录")
        act_wb_dir.triggered.connect(lambda: self._open_dir(paths.WORKSPACE_DIR))
        act_lib = m.addAction("打开资料库（上下文）")
        act_lib.triggered.connect(lambda: self._open_dir(paths.context_dir(self.cfg)))
        m.addSeparator()
        act_set = m.addAction("设置…")
        act_set.triggered.connect(self._open_settings)
        m.addSeparator()
        act_quit = m.addAction("退出")
        act_quit.triggered.connect(self.quit_app)
        return m

    def _open_workbench(self):
        """打开工作台窗口（提示词 / 标签 / 翻译浮窗都在里面）"""
        import workbench
        if getattr(self, "workbench", None) is None:
            self.workbench = workbench.FunctionWindow(self)
        wb = self.workbench
        wb.apply_theme()
        wb.popup()
        # 工作台是普通窗口（不置顶），桌宠本体置顶着会把它压住：显示时提到最前一次
        geo = (self.screen() or QApplication.primaryScreen()).availableGeometry()
        # 首次打开 / 上次位置不在屏幕内 / 尺寸超出可用区域时，重新居中并限制在屏幕内
        fg = wb.frameGeometry()
        if not wb.isVisible() or not fg.intersects(geo) or fg.width() > geo.width() or fg.height() > geo.height():
            w = min(wb.width(), geo.width() - 20)
            h = min(wb.height(), geo.height() - 20)
            wb.resize(w, h)
            wb.move(geo.center().x() - w // 2, geo.center().y() - h // 2)
        wb.raise_()
        wb.activateWindow()

    def get_translate_float(self):
        """翻译浮窗实例：托盘和外部统一从这里拿，保证只有一个"""
        if getattr(self, "_translate_float", None) is None:
            import translate_dialog
            f = translate_dialog.TranslateFloat(self)
            f.visibilityChanged.connect(self._on_translate_visibility)
            self._translate_float = f
        return self._translate_float

    def _translate_showing(self):
        f = getattr(self, "_translate_float", None)
        return bool(f is not None and f.isVisible())

    def _on_translate_visibility(self, on):
        """浮窗被右上角关掉时，把托盘菜单里的勾也同步掉"""
        menu = self.tray.contextMenu() if getattr(self, "tray", None) else None
        if menu is None:
            return
        for act in menu.actions():
            if act.text() == "翻译浮窗" and act.isCheckable():
                act.blockSignals(True)
                act.setChecked(bool(on))
                act.blockSignals(False)

    def _toggle_translate_float(self):
        """托盘右键开关翻译浮窗"""
        f = self.get_translate_float()
        if f.isVisible():
            f.hide()
        else:
            f.popup()

    def _open_dir(self, path):
        try:
            os.makedirs(path, exist_ok=True)
            os.startfile(path)
        except Exception as ex:
            self.say("打不开：%s" % str(ex)[:14])

    def _open_settings(self):
        if self.settings_dialog is None:
            self.settings_dialog = SettingsDialog(self)
            # 面板关掉后把任务图标放回去
        d = self.settings_dialog
        d.refresh()
        d._uncap_height()
        d.show()
        d._apply_fit()          # 先定高度再居中，免得打开时位置一跳
        center = (self.screen() or QApplication.primaryScreen()).availableGeometry().center()
        d.move(center.x() - d.width() // 2, center.y() - d.height() // 2)
        d.raise_()
        d.activateWindow()

    def _save_cfg(self):
        self.cfg["x"], self.cfg["y"] = self.x(), self.y()
        try:
            with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump(self.cfg, f, ensure_ascii=False, indent=2)
        except Exception as ex:
            print("配置写入失败:", ex)

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Context:
            self.tray.setContextMenu(self._build_menu())
            if self._translate_showing():
                for act in self.tray.contextMenu().actions():
                    if act.text() == "翻译浮窗":
                        act.setChecked(True)
        elif reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            # 双击托盘 = 打开工作台（Windows 双击会先发一次 Trigger，由 _on_tray_trigger 合并处理）
            self._open_workbench()
            self._tray_dbl_at = time.monotonic()
        elif reason == QSystemTrayIcon.ActivationReason.Trigger:
            # 延迟一点再切显隐：如果紧接着来了 DoubleClick，就把这次单击吞掉，只开工作台
            self._tray_click_timer.start()

    def _on_tray_trigger(self):
        if time.monotonic() - getattr(self, "_tray_dbl_at", -1e9) < 0.6:
            return
        self.toggle_visible()

    # ---------- 功能 ----------
    def snap_into_screen(self):
        geo = (self.screen() or QApplication.primaryScreen()).availableGeometry()
        x = max(geo.left(), min(geo.right() - self.width(), self.x()))
        y = max(geo.top(), min(geo.bottom() - self.height(), self.y()))
        self.move(x, y)

    def _apply_passthrough(self, on):
        GWL_EXSTYLE, WS_EX_LAYERED, WS_EX_TRANSPARENT = -20, 0x80000, 0x20
        hwnds = [int(self.winId())]
        # WebEngine 视图有时是独立原生窗口，穿透态要同步到它身上，否则鼠标仍被它挡住
        view = getattr(self, "l2d_view", None)
        if view is not None:
            try:
                child = int(view.winId())
                if child and child not in hwnds:
                    hwnds.append(child)
            except Exception:
                pass
        for hwnd in hwnds:
            style = ctypes.windll.user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
            style = style | WS_EX_LAYERED
            if on:
                style |= WS_EX_TRANSPARENT
            else:
                style &= ~WS_EX_TRANSPARENT
            ctypes.windll.user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, style)

    def set_passthrough(self, on):
        self.cfg["passthrough"] = bool(on)
        self._apply_passthrough(bool(on))
        self._save_cfg()
        if on:
            self.say("我隐身了！右键托盘图标解除～")

    def set_topmost(self, on):
        self.cfg["topmost"] = bool(on)
        # 用 Win32 直接改 Z 序，不走 setWindowFlag——后者会重建窗口，
        # 顺带把挂在它下面的设置面板、气泡一起弄没
        hwnd = int(self.winId())
        insert_after = -1 if on else -2   # HWND_TOPMOST / HWND_NOTOPMOST
        # 0x13 = SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE，别让窗口被挪走或抢焦点
        ctypes.windll.user32.SetWindowPos(hwnd, insert_after, 0, 0, 0, 0, 0x0013)
        self._save_cfg()

    def set_autostart(self, on):
        lnk = os.path.join(os.environ["APPDATA"], "Microsoft", "Windows",
                           "Start Menu", "Programs", "Startup", "Ciallo~.lnk")
        try:
            if on:
                ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{}');"
                      "$s.TargetPath='{}';$s.Arguments='\"{}\"';$s.WorkingDirectory='{}';$s.Save()"
                      .format(lnk, PYTHONW,
                              "" if getattr(sys, "frozen", False) else os.path.join(APP_DIR, "桌宠.py"),
                              APP_DIR))
                subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), check=True)
            elif os.path.exists(lnk):
                os.remove(lnk)
        except Exception as ex:
            QMessageBox.warning(self, "开机自启", f"设置失败：{ex}")
            return
        self.cfg["autostart"] = bool(on)
        self._save_cfg()
        self.say("已开机自启，明天见～" if on else "已取消开机自启")

    def _show_pet(self):
        self.cfg["pet_visible"] = True
        self.show()
        self.raise_()
        if getattr(self, "l2d_view", None) is not None:
            self.l2d_view.raise_()

    def toggle_visible(self):
        """切换桌宠显示 / 隐藏，并记住上次状态（下次启动按这个来）"""
        if self.cfg.get("pet_visible", True):
            self.cfg["pet_visible"] = False
            self.hide()
        else:
            self._show_pet()
        self._save_cfg()

    def moveEvent(self, e):
        super().moveEvent(e)

    def showEvent(self, e):
        super().showEvent(e)
        if getattr(self, "l2d_view", None) is not None and not e.spontaneous():
            self.l2d_view.show()

    def hideEvent(self, e):
        if getattr(self, "bubble", None):
            self.bubble.dismiss()
        # 隐藏时把 WebEngine 子窗一起收起来：悬浮的子窗不认父窗口的隐藏，否则托盘藏不起来
        if getattr(self, "l2d_view", None) is not None:
            self.l2d_view.hide()
        super().hideEvent(e)

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.Type.ScreenChangeInternal:
            QTimer.singleShot(0, self._on_screen_changed)

    def _open_model(self, name):
        """按 id 打开模型；坏的模型包只跳过，不拖垮整个程序"""
        if not USE_LAYERED:
            return _LegacyModel(PET_H)
        try:
            return registry.load(name)
        except ModelError as ex:
            first = ex
        for fallback in (DEFAULT_STYLE,) + tuple(STYLE_NAMES):
            if fallback == name:
                continue
            try:
                return registry.load(fallback)
            except ModelError:
                continue
        raise SystemExit("没有可用的桌宠模型：%s" % first)

    DOT = 30      # 模型隐藏时留的小方块边长：能拖、能接通知

    def _apply_hidden_size(self):
        """模型隐藏：窗口缩成一个小方块，避免透明窗口还占着一大块拦截点击"""
        self.win_mx = 0
        self.win_w = self.DOT
        self.setFixedSize(self.DOT, self.DOT)
        self._resize_l2d()

    def _apply_sprite_size(self):
        """按当前模型的画布尺寸重算窗口（每个模型可以不一样大）"""
        self.cur_h = int(self.model.height)
        self.win_mx = int(self.cur_h * 0.062) + 6
        self.win_w = int(self.model.width) + self.win_mx * 2
        self.setFixedSize(self.win_w, self.cur_h + MARGIN * 2 + SPRITE_TOP)
        self._resize_l2d()

    def set_style(self, name):
        """切换桌宠模型：换模型、重算窗口大小、按原中心位置重新摆好"""
        if name == getattr(self, "style", None):
            return
        try:
            model = registry.load(name)
        except ModelError as ex:
            QMessageBox.warning(self, "桌宠模型", "切换失败：%s" % ex)
            return

        center = self.geometry().center()
        old = getattr(self, "model", None)
        old_l2d = getattr(self, "l2d_view", None)
        self.style = model.spec.id
        self.model = model
        if old_l2d is not None:
            old_l2d.hide()
            old_l2d.deleteLater()
            self.l2d_view = None
            self.l2d_ready = False
            self._l2d_talking = False
            self.update()          # 换回普通模型时先把窗口重绘成自绘画布
        if old is not None and old is not model:
            old.close()
        self.cfg["style"] = self.style
        self._save_cfg()

        self._apply_sprite_size()
        # 两套宽度不一样（style2 更宽），以原中心为基准重摆，再拉回屏内
        self.move(center.x() - self.width() // 2, center.y() - self.height() // 2)
        self.snap_into_screen()
        self.update()
        if self.is_live2d():
            self._start_live2d()
        if getattr(self, "bubble", None):
            self.bubble.place()
        self.say("换好样式了")

    def _on_screen_changed(self):
        """拖到另一块屏（缩放可能不同）后重设尺寸并强刷一次，避免糊 / 错位"""
        self.win_mx = int(self.cur_h * 0.062) + 6
        frame_w = int(self.model.width) if USE_LAYERED else max(p.width() for p in self.sprites.values())
        self.win_w = frame_w + self.win_mx * 2
        h = self.cur_h + MARGIN * 2 + SPRITE_TOP
        self.setFixedSize(self.win_w + 1, h)   # 走一次尺寸变更，让 Qt 按新 DPI 重建缓冲
        self.setFixedSize(self.win_w, h)
        self._resize_l2d()
        self.snap_into_screen()
        self.update()
        if getattr(self, "bubble", None):
            self.bubble.place()

    def quit_app(self):
        self._save_cfg()
        self.bubble.hide()
        if getattr(self, "l2d_view", None) is not None:
            self.l2d_view.hide()
        self.tray.hide()
        QApplication.quit()


MIN_SPLASH_MS = 900     # 动画最短停留，太快一闪而过反而像闪屏

# 顶层窗口必须由模块级变量持有：没有 Python 侧引用时会被连带析构
_window = None
_splash = None


def _pre_config():
    """建窗口前先粗读一次配置：启动动画要不要播，取决于它"""
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _ensure_prompt_db():
    """启动时确保本地提示词库存在：没有就建库建表并灌默认数据；有就做结构迁移"""
    try:
        import prompt_store as ps
        existed = os.path.isfile(ps.DB_PATH)
        ps.init_db()
        if not existed:
            print("提示词库不存在，已初始化：", ps.DB_PATH)
    except Exception as ex:
        print("提示词库初始化失败:", ex)


def _boot(app, splash, shown_at):
    global _window
    _ensure_prompt_db()
    if splash is not None:
        splash.set_stage(35, "正在加载立绘")
    _window = PetWindow()
    _window.memory.log("start", "肥鱼启动了")
    if MOVED_LEGACY:
        _window.memory.log("migrate", "把旧数据（%s）搬到了 %s"
                           % ("、".join(MOVED_LEGACY), paths.DATA_DIR))

    if splash is None:
        return

    splash.set_stage(88, "正在挂托盘")
    splash.raise_()

    def wrap_up():
        if splash is None:
            return
        splash.set_stage(100, "好啦")
        elapsed = (time.monotonic() - shown_at) * 1000 if shown_at else MIN_SPLASH_MS
        wait = max(0.0, MIN_SPLASH_MS - elapsed) + 170
        QTimer.singleShot(int(wait), splash.finish)

    QTimer.singleShot(0, wrap_up)


def _init_theme_from_cfg():
    """启动时先按 config 里的 theme 设好全局主题，后面所有窗口的 QSS 才是对的风格"""
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        data = {}
    theme.set_current_theme((data or {}).get("theme") or theme.DEFAULT_THEME)


def _apply_app_palette(app):
    """暗色主题时把应用调色板也调暗，QMessageBox / 输入框 / 下拉列表这些原生控件才不刺眼"""
    t = theme.current()
    pal = app.palette()
    if t["dark"]:
        pal.setColor(QPalette.ColorRole.Window, QColor(t["panel"]))
        pal.setColor(QPalette.ColorRole.WindowText, QColor(t["text"]))
        pal.setColor(QPalette.ColorRole.Base, QColor(t["input_bg"]))
        pal.setColor(QPalette.ColorRole.AlternateBase, QColor(t["surface_low"]))
        pal.setColor(QPalette.ColorRole.Text, QColor(t["text"]))
        pal.setColor(QPalette.ColorRole.Button, QColor(t["surface_high"]))
        pal.setColor(QPalette.ColorRole.ButtonText, QColor(t["text"]))
        pal.setColor(QPalette.ColorRole.ToolTipBase, QColor(t["surface_high"]))
        pal.setColor(QPalette.ColorRole.ToolTipText, QColor(t["text"]))
        pal.setColor(QPalette.ColorRole.Highlight, QColor(t["accent"]))
        pal.setColor(QPalette.ColorRole.HighlightedText, QColor(t["on_accent"]))
        pal.setColor(QPalette.ColorRole.PlaceholderText, QColor(t["text_dim"]))
        pal.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, QColor(t["text_dim"]))
        pal.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, QColor(t["text_dim"]))
    else:
        pal = QPalette()
    app.setPalette(pal)


def main():
    global _splash
    _init_theme_from_cfg()
    # live2d 的 pet:// scheme 必须在建 QApplication 之前注册
    if live2d_view is not None:
        live2d_view.ensure_scheme()
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts, True)
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("Ciallo~")
    _ico = os.path.join(APP_DIR, "icon.ico")
    if os.path.isfile(_ico):
        app.setWindowIcon(QIcon(_ico))
    _apply_app_palette(app)

    cfg = _pre_config()
    if cfg.get("show_splash", True):
        try:
            _splash = SplashScreen(os.path.join(APP_DIR, "icon.ico") if os.path.isfile(os.path.join(APP_DIR, "icon.ico")) else os.path.join(SPRITE_DIR, "icon.png"))
            _splash.show()
            _splash.set_stage(8, "正在唤醒肥鱼")
            shown_at = time.monotonic()
            # 先让事件循环转一圈把动画画出来，再去做建窗口这种卡顿的活
            QTimer.singleShot(60, lambda: _boot(app, _splash, shown_at))
        except Exception as ex:
            print("启动动画失败，直接启动:", ex)
            _splash = None
            QTimer.singleShot(0, lambda: _boot(app, None, None))
    else:
        QTimer.singleShot(0, lambda: _boot(app, None, None))

    sys.exit(app.exec())


if __name__ == "__main__":
    try:
        main()
    except Exception as ex:
        try:
            app = QApplication.instance() or QApplication(sys.argv)
            QMessageBox.critical(None, "Ciallo~ 出错", str(ex))
        except Exception:
            pass
        raise