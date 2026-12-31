# -*- coding: utf-8 -*-
"""Live2D 渲染视图：用 Qt WebEngine 装 web/gen 里的 Cubism 4 运行时。

只负责「把模型画在透明窗口里 + 接收 Python 指令」，不掺杂桌宠业务：
  view = Live2DView("feiyu_live2d", "model.model3.json", "肥鱼 Live2D"); view.load()
  view.play_motion("Nod"); view.set_expression("微笑"); view.set_talking(True)

资源走自定义 scheme `pet://`：`pet://app/...` 是前端，`pet://model/<id>/...` 是 models/<id>/。
WebEngine 的 handler 挂默认 profile（自建 profile 的页面加载不出来）。
"""
from __future__ import annotations

import json
import os

from PySide6.QtCore import Qt, QUrl, Signal, QObject, Slot, QBuffer, QByteArray, QIODevice
from PySide6.QtGui import QColor
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import (QWebEngineProfile, QWebEngineSettings, QWebEngineUrlScheme,
                                     QWebEngineUrlSchemeHandler, QWebEngineUrlRequestJob)
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QVBoxLayout, QWidget

WEB_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web", "gen")
MODELS_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")
SCHEME = b"pet"
APP_URL = "pet://app/live2d/index.html"

_MIME = {
    ".js": "application/javascript",
    ".mjs": "application/javascript",
    ".json": "application/json",
    ".html": "text/html",
    ".css": "text/css",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
    ".moc3": "application/octet-stream",
}

_scheme_ready = False
_handler = None


def ensure_scheme():
    """自定义 scheme 必须在 QApplication 创建前注册，由入口在 main() 最开头调用"""
    global _scheme_ready
    if _scheme_ready:
        return
    scheme = QWebEngineUrlScheme(SCHEME)
    scheme.setFlags(QWebEngineUrlScheme.Flag.SecureScheme
                    | QWebEngineUrlScheme.Flag.CorsEnabled
                    | QWebEngineUrlScheme.Flag.FetchApiAllowed)
    scheme.setSyntax(QWebEngineUrlScheme.Syntax.Host)
    QWebEngineUrlScheme.registerScheme(scheme)
    _scheme_ready = True


class _ModelSchemeHandler(QWebEngineUrlSchemeHandler):
    """`pet://app/` 指向前端目录；`pet://model/<id>/` 指向 models/ 下对应模型目录"""

    def __init__(self, models_root, parent=None):
        super().__init__(parent)
        self._app_root = os.path.normcase(os.path.abspath(WEB_ROOT))
        self._models_root = os.path.normcase(os.path.abspath(models_root))

    def requestStarted(self, job):
        url = job.requestUrl()
        host = url.host()
        rel = url.path().lstrip("/")
        root = None
        if host == "model":
            model_id, _, rest = rel.partition("/")
            if model_id and rest:
                root = os.path.join(self._models_root, model_id)
                rel = rest
        elif host == "app":
            root = self._app_root
        data = self._read(root, rel) if root else None
        if data is None:
            job.fail(QWebEngineUrlRequestJob.Error.UrlNotFound)
            return
        buf = QBuffer(job)
        buf.setData(QByteArray(data))
        buf.open(QIODevice.OpenModeFlag.ReadOnly)
        job.reply(QByteArray(self._mime(rel).encode("ascii")), buf)

    def _mime(self, path):
        return _MIME.get(os.path.splitext(path)[1].lower(), "application/octet-stream")

    @staticmethod
    def _read(root, rel):
        path = os.path.normcase(os.path.normpath(os.path.join(root, rel)))
        if not path.startswith(root + os.sep) or not os.path.isfile(path):
            return None
        try:
            with open(path, "rb") as f:
                return f.read()
        except OSError:
            return None


def _ensure_handler(models_root):
    """handler 挂默认 profile，重复调用无副作用；models_root 以最后一次为准"""
    global _handler
    profile = QWebEngineProfile.defaultProfile()
    if _handler is None or profile.urlSchemeHandler(SCHEME) is None:
        _handler = _ModelSchemeHandler(models_root or MODELS_ROOT, profile)
        profile.installUrlSchemeHandler(SCHEME, _handler)
    elif models_root:
        _handler._models_root = os.path.normcase(os.path.abspath(models_root))
    return profile


class _Bridge(QObject):
    """前端 -> Python 的通知"""

    modelReady = Signal(dict)
    modelError = Signal(str)
    log = Signal(str)

    @Slot(str)
    def ready(self, info_json):
        try:
            info = json.loads(info_json)
        except ValueError:
            info = {}
        self.modelReady.emit(info)

    @Slot(str)
    def error(self, msg):
        self.modelError.emit(msg)

    @Slot(str)
    def logMessage(self, msg):
        self.log.emit(msg)


class Live2DView(QWidget):
    """透明背景的 WebEngine 视图，铺满父窗口"""

    modelReady = Signal(dict)
    modelError = Signal(str)
    loadFailed = Signal(str)

    def __init__(self, model_id, entry_name, label, parent=None, models_root=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setStyleSheet("background: transparent;")
        self._model_id = model_id
        self._entry_name = entry_name
        self._label = label or ""
        self._loaded = False
        self._channel = None
        self._models_root = os.path.abspath(models_root or MODELS_ROOT)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.view = QWebEngineView(self)
        self.view.setStyleSheet("background: transparent;")
        self.view.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        layout.addWidget(self.view)

        self._profile = _ensure_handler(models_root)
        self.page = self.view.page()
        self.page.setBackgroundColor(QColor(0, 0, 0, 0))
        self.page.settings().setAttribute(QWebEngineSettings.WebAttribute.WebGLEnabled, True)
        self.page.settings().setAttribute(QWebEngineSettings.WebAttribute.ShowScrollBars, False)

        self._bridge = _Bridge(self)
        self._bridge.modelReady.connect(self._on_ready)
        self._bridge.modelError.connect(self._on_error)
        self.view.loadFinished.connect(self._on_load_finished)

    def showEvent(self, e):
        super().showEvent(e)
        # 默认页自带一个 chrome-devtools 的 WebChannel，第一次显示前换成我们的
        if self._channel is None:
            self._channel = QWebChannel(self.page)
            self._channel.registerObject("l2dBridge", self._bridge)
            self.page.setWebChannel(self._channel)

    def load(self):
        self.view.load(QUrl(APP_URL))

    def _on_load_finished(self, ok):
        if not ok:
            self.loadFailed.emit("Live2D 页面加载失败")
            return
        settings = self._read_settings()
        if settings is None:
            self.loadFailed.emit("读取 model3.json 失败")
            return
        # 直接把重写过路径的 model3.json 交给前端，由它建 blob: URL 再给 PIXI 加载，
        # 避开自定义 scheme 在 XHR/fetch 上的跨域限制
        payload = json.dumps({"settings": settings, "label": self._label}, ensure_ascii=False)
        self.run("window.l2d && window.l2d.load(%s)" % payload)

    def _read_settings(self):
        """读模型入口 JSON，把 Moc / Textures / 物理 / 表情 / 动作等路径都改成绝对 pet:// 地址"""
        model_dir = self._models_root
        entry = os.path.join(model_dir, self._model_id, self._entry_name)
        try:
            with open(entry, encoding="utf-8-sig") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return None

        def fix(rel):
            if not rel or not isinstance(rel, str):
                return rel
            if "://" in rel:
                return rel
            path = rel.replace("\\", "/").lstrip("./")
            ok = os.path.normcase(os.path.normpath(os.path.join(os.path.dirname(entry), path)))
            root = os.path.normcase(os.path.abspath(model_dir))
            if not ok.startswith(root + os.sep):
                return rel
            return "pet://model/%s/%s" % (self._model_id, path)

        refs = data.get("FileReferences") or {}
        for key in ("Moc", "Physics", "DisplayInfo", "Pose", "UserData"):
            if refs.get(key):
                refs[key] = fix(refs[key])
        refs["Textures"] = [fix(t) for t in (refs.get("Textures") or ())]
        for e in refs.get("Expressions") or ():
            if isinstance(e, dict):
                e["File"] = fix(e.get("File"))
        for group in (refs.get("Motions") or {}).values():
            for m in group or ():
                if isinstance(m, dict):
                    m["File"] = fix(m.get("File"))
        if refs.get("Sound"):   # 顶层 Sound 表：文件名 -> 资源
            for k, v in list(refs["Sound"].items()):
                refs["Sound"][k] = fix(v)
        data["FileReferences"] = refs
        return data

    def run(self, js):
        self.page.runJavaScript(js)

    def _on_ready(self, info):
        self._loaded = True
        self.modelReady.emit(info)

    def _on_error(self, msg):
        self.modelError.emit(msg)

    @property
    def loaded(self):
        return self._loaded

    # ---- 指令 ----
    def play_motion(self, group, index=0):
        if self._loaded:
            self.run("window.l2d.motion(%s,%d)" % (json.dumps(group), int(index)))

    def set_expression(self, name):
        if self._loaded:
            self.run("window.l2d.expression(%s)" % json.dumps(name))

    def set_talking(self, on):
        if self._loaded:
            self.run("window.l2d.talk(%s)" % ("true" if on else "false"))

    def focus(self, x, y):
        """x/y 归一化到 -1..1，鼠标相对屏幕中心的方向"""
        if self._loaded:
            self.run("window.l2d.focus(%s,%s)" % (round(float(x), 3), round(float(y), 3)))

    def set_mirror(self, flip):
        if self._loaded:
            self.run("window.l2d.mirror(%s)" % ("true" if flip else "false"))
