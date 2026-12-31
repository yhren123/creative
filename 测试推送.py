# -*- coding: utf-8 -*-
"""提醒助手测试台 —— 给本机或局域网里的桌宠推送消息 / 文件，用来验证通知卡片

    python 测试推送.py

同机测试填 127.0.0.1:8765；测别的机器填对方的 192.168.x.x:8765。
不依赖桌宠进程，也不需要装除 PySide6 以外的东西。
"""
import json
import os
import socket
import sys
import traceback
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, build_opener, ProxyHandler

from PySide6.QtCore import Qt, QPointF, QTime
from PySide6.QtGui import QColor, QFont, QPainter, QPolygonF
from PySide6.QtWidgets import (QApplication, QComboBox, QFileDialog, QFrame,
                               QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit,
                               QPushButton, QVBoxLayout, QWidget)

MAX_BYTES = 50 * 1024 * 1024
OPENER = build_opener(ProxyHandler({}))   # 局域网直连，绕开系统代理
# 对方没上线时 TCP 会一直重试 SYN，超时给大了就卡界面；局域网 RTT 远小于 1.5s
PING_TIMEOUT, MSG_TIMEOUT, FILE_TIMEOUT = 1.5, 2.0, 3.0

QSS = """
QWidget { background: #f5f8fd; color: #22252b; font-size: 13px;
          font-family: "Microsoft YaHei UI"; }
QLabel#title { font-size: 15px; font-weight: 600; color: #1a1a1a; }
QLabel#hint { color: #98a0b3; font-size: 11px; }
QLineEdit, QPlainTextEdit {
    background: #ffffff; border: 1px solid #e2e8f4; border-radius: 8px;
    padding: 7px 9px; selection-background-color: #cfe0ff;
}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus { border-color: #5686fe; }
QComboBox {
    background: #ffffff; border: 1px solid #e2e8f4; border-radius: 8px;
    padding: 6px 9px;
}
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView {
    background: #ffffff; border: 1px solid #e2e8f4; padding: 4px; outline: none;
    selection-background-color: #eef4ff; selection-color: #3a66d9;
}
QPlainTextEdit#log {
    background: #fcfdff; color: #4b5563; font-size: 12px;
    font-family: Consolas, "Courier New", monospace;
}
QPushButton {
    background: #ffffff; border: 1px solid #d9e3f3; border-radius: 9px;
    padding: 8px 16px; color: #3a66d9;
}
QPushButton:hover { background: #eef4ff; }
QPushButton:pressed { background: #e2ecff; }
QPushButton#primary {
    background: #5686fe; border: none; color: #ffffff; font-weight: 600;
}
QPushButton#primary:hover { background: #4575ed; }
QPushButton#primary:pressed { background: #3a66d9; }
QFrame#sep { background: #e8eef8; border: none; }
"""


class ArrowCombo(QComboBox):
    """带自绘下拉箭头的下拉框（QSS 画不出三角形）"""

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#8d97a8"))
        cx, cy = self.width() - 16.0, self.height() / 2.0
        p.drawPolygon(QPolygonF([QPointF(cx - 4, cy - 2),
                                 QPointF(cx + 4, cy - 2),
                                 QPointF(cx, cy + 3)]))


def default_name():
    """优先取桌宠设置里的「我的名字」"""
    cfg = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")
    try:
        with open(cfg, "r", encoding="utf-8") as f:
            name = (json.load(f).get("device_name") or "").strip()
        if name:
            return name
    except Exception:
        pass
    return socket.gethostname()


class TestPanel(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("提醒助手 · 测试台")
        self.setStyleSheet(QSS)
        self.setFixedWidth(500)
        self._build()

    # ---------- 界面 ----------
    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(10)

        title = QLabel("提醒助手 · 测试台")
        title.setObjectName("title")
        root.addWidget(title)

        hint = QLabel("同机测试填 127.0.0.1:8765；测别的电脑填对方的 192.168.x.x:8765。"
                      "对方要先在「设置 → 拓展」里打开提醒助手。")
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        root.addWidget(hint)

        self.addr = ArrowCombo()
        self.addr.setEditable(True)          # 预设之外也能直接手输
        self.addr.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.addr.addItems(["127.0.0.1:8765", "192.168.10.66:8765"])
        self.addr.setCurrentIndex(0)
        root.addWidget(self._row("目标地址", self.addr))

        self.name = QLineEdit(default_name())
        self.name.setPlaceholderText("对方看到的名字")
        root.addWidget(self._row("我的名字", self.name))

        root.addWidget(QLabel("消息内容"))
        self.text = QPlainTextEdit()
        self.text.setFixedHeight(74)
        self.text.setPlainText("开会了，三楼会议室，别迟到。")
        root.addWidget(self.text)

        self.task = QLineEdit()
        self.task.setPlaceholderText("可选：顺带派个任务，例如「核对第三页数据」")
        root.addWidget(self._row("任务", self.task))

        self.file_path = QLineEdit()
        self.file_path.setPlaceholderText("留空则只发消息")
        pick = QPushButton("选择…")
        pick.clicked.connect(self._pick_file)
        clear = QPushButton("清空")
        clear.clicked.connect(lambda: self.file_path.clear())
        file_row = QHBoxLayout()
        file_row.setSpacing(8)
        file_row.addWidget(self.file_path, 1)
        file_row.addWidget(pick)
        file_row.addWidget(clear)
        root.addWidget(QLabel("附件"))
        root.addLayout(file_row)

        line = QFrame()
        line.setObjectName("sep")
        line.setFixedHeight(1)
        root.addWidget(line)

        btns = QHBoxLayout()
        btns.setSpacing(8)
        ping = QPushButton("探测在线")
        ping.clicked.connect(self._ping)
        msg = QPushButton("发送消息")
        msg.setObjectName("primary")
        msg.clicked.connect(self._send_message)
        f = QPushButton("发送文件")
        f.clicked.connect(self._send_file)
        burst = QPushButton("连发 3 条")
        burst.clicked.connect(self._burst)
        for b in (ping, msg, f, burst):
            btns.addWidget(b)
        root.addLayout(btns)

        root.addWidget(QLabel("日志"))
        self.log = QPlainTextEdit()
        self.log.setObjectName("log")
        self.log.setReadOnly(True)
        self.log.setFixedHeight(150)
        root.addWidget(self.log)

    def _row(self, label, widget):
        row = QWidget()
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        lb = QLabel(label)
        lb.setFixedWidth(64)
        lay.addWidget(lb)
        lay.addWidget(widget, 1)
        return row

    # ---------- 工具 ----------
    def _log(self, text):
        stamp = QTime.currentTime().toString("HH:mm:ss")
        self.log.appendPlainText(f"[{stamp}] {text}")

    def _base(self):
        raw = self.addr.currentText().strip() or "127.0.0.1:8765"
        host, _, port = raw.partition(":")
        return host, port or "8765"

    def _url(self, path):
        host, port = self._base()
        return f"http://{host}:{port}{path}"

    def _sender(self):
        return self.name.text().strip() or socket.gethostname()

    def _pick_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择要发送的文件")
        if path:
            self.file_path.setText(path)

    # ---------- 动作 ----------
    def _ping(self):
        try:
            with OPENER.open(self._url("/api/ping"), timeout=PING_TIMEOUT) as r:
                info = json.loads(r.read().decode("utf-8"))
            self._log(f"在线：{info.get('name', '未知')}（{self.addr.text().strip()}）")
        except Exception as ex:
            self._fail("探测", ex)

    def _send_message(self):
        text = self.text.toPlainText().strip()
        if not text:
            self._log("消息为空，没发")
            return
        payload = {"from": self._sender(), "text": text}
        task = self.task.text().strip()
        if task:
            payload["task"] = task
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        try:
            req = Request(self._url("/api/message"), data=body, method="POST",
                          headers={"Content-Type": "application/json; charset=utf-8",
                                   "X-From": quote(self._sender(), safe="")})
            with OPENER.open(req, timeout=MSG_TIMEOUT) as r:
                json.loads(r.read().decode("utf-8"))
            self._log(f"消息已发送：{text[:30]}{'…' if len(text) > 30 else ''}")
        except Exception as ex:
            self._fail("发送消息", ex)

    def _send_file(self):
        path = self.file_path.text().strip()
        if not path:
            self._log("没选附件，先用「选择…」挑一个文件")
            return
        if not os.path.isfile(path):
            self._log(f"文件不存在：{path}")
            return
        size = os.path.getsize(path)
        if size > MAX_BYTES:
            self._log("文件超过 50MB，对方会拒收")
            return
        try:
            with open(path, "rb") as f:
                blob = f.read()
            headers = {"Content-Type": "application/octet-stream",
                       "X-Filename": quote(os.path.basename(path), safe=""),
                       "X-From": quote(self._sender(), safe="")}
            task = self.task.text().strip()
            if task:
                headers["X-Task"] = quote(task, safe="")
            req = Request(self._url("/api/file"), data=blob, method="POST", headers=headers)
            with OPENER.open(req, timeout=FILE_TIMEOUT) as r:
                info = json.loads(r.read().decode("utf-8"))
            self._log(f"文件已发送：{os.path.basename(path)}（{max(1, round(size / 1024))}KB）"
                      f" 对方存为 {info.get('saved', '?')}")
        except Exception as ex:
            self._fail("发送文件", ex)

    def _burst(self):
        for i in range(3):
            self.text.setPlainText(f"连发测试 第 {i + 1} 条")
            self._send_message()

    def _fail(self, action, ex):
        if isinstance(ex, HTTPError):
            try:
                detail = ex.read().decode("utf-8", "ignore")
            except Exception:
                detail = ""
            self._log(f"{action}失败：HTTP {ex.code} {detail[:80]}")
        elif isinstance(ex, URLError):
            self._log(f"{action}失败：{ex.reason}\n"
                      "  检查 IP / 端口、对方是否开启提醒助手、防火墙是否放行")
        else:
            self._log(f"{action}失败：{ex}")
            traceback.print_exc()


def main():
    app = QApplication(sys.argv)
    w = TestPanel()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
