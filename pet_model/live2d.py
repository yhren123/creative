# -*- coding: utf-8 -*-
"""Live2D 模型包：解析 model3.json，给主程序一份可选项。

目录约定（models/<id>/）：
  model.json       可选，覆盖 id / label / 画布尺寸
  *.model3.json    Cubism 4 入口（缺省自动找目录里第一个）
  *icon*.png      可选，托盘 / 设置页图标

真正的显示在 web/live2d 里由 Qt WebEngine + Cubism Core 渲染，这里只做文件校验和元数据。
"""
from __future__ import annotations

import glob
import json
import os

from .base import ModelError, ModelSpec, PetModel

LIVE2D_KIND = "live2d"
DEFAULT_CANVAS = (420.0, 600.0)


def _find_entry(folder):
    """目录里的 model.json 可以指定 entry，否则自动找 *.model3.json"""
    for name in ("model.json", "meta.json"):
        path = os.path.join(folder, name)
        if os.path.exists(path):
            try:
                with open(path, encoding="utf-8-sig") as f:
                    data = json.load(f)
            except (OSError, ValueError) as ex:
                raise ModelError("%s 解析失败：%s" % (path, ex))
            if data.get("kind") != LIVE2D_KIND:
                return None, None
            entry = data.get("entry")
            if entry:
                path = os.path.join(folder, entry)
                if not os.path.isfile(path):
                    raise ModelError("找不到模型入口：%s" % path)
                return path, data
            found = sorted(glob.glob(os.path.join(folder, "*.model3.json")))
            if not found:
                raise ModelError("目录里没有 .model3.json：%s" % folder)
            return found[0], data
    found = sorted(glob.glob(os.path.join(folder, "*.model3.json")))
    if found:
        return found[0], {}
    return None, None


def parse_model3(entry_path):
    """读 model3.json，统计动作 / 表情并检查主要文件在不在"""
    try:
        with open(entry_path, encoding="utf-8-sig") as f:
            data = json.load(f)
    except (OSError, ValueError) as ex:
        raise ModelError("%s 解析失败：%s" % (entry_path, ex))
    refs = data.get("FileReferences") or {}
    base = os.path.dirname(entry_path)
    missing = []

    def _check(rel):
        if rel and not os.path.exists(os.path.join(base, rel)):
            missing.append(rel)

    _check(refs.get("Moc"))
    for tex in refs.get("Textures") or ():
        _check(tex)
    for key in ("Physics", "DisplayInfo", "Pose", "UserData"):
        _check(refs.get(key))
    expressions = [e for e in (refs.get("Expressions") or ()) if isinstance(e, dict)]
    for e in expressions:
        _check(e.get("File"))
    motions = {}
    for group, items in (refs.get("Motions") or {}).items():
        names = []
        for it in items or ():
            if not isinstance(it, dict):
                continue
            _check(it.get("File"))
            names.append(os.path.splitext(os.path.basename(it.get("File") or ""))[0])
        motions[group] = names
    return {
        "entry": entry_path,
        "name": os.path.basename(base),
        "moc": refs.get("Moc") or "",
        "textures": list(refs.get("Textures") or ()),
        "expressions": [e.get("Name") or "" for e in expressions],
        "motions": motions,
        "missing": missing,
    }


class Live2DSpec(ModelSpec):
    """Live2D 模型元数据：多带入口文件、可用表情 / 动作组"""

    def __init__(self, folder, data, entry, info):
        canvas = data.get("canvas") or {}
        w = float(canvas.get("width") or data.get("width") or DEFAULT_CANVAS[0])
        h = float(canvas.get("height") or data.get("height") or DEFAULT_CANVAS[1])
        merged = dict(data)
        merged.setdefault("kind", LIVE2D_KIND)
        merged.setdefault("label", info.get("name") or os.path.basename(folder))
        merged["canvas"] = {"width": w, "height": h}
        merged["entry"] = os.path.basename(entry)
        super().__init__(folder, merged)
        self.kind = LIVE2D_KIND
        self.entry_path = entry
        self.info = info

    @classmethod
    def try_from_folder(cls, folder):
        entry, data = _find_entry(folder)
        if not entry:
            return None
        return cls(folder, data or {}, entry, parse_model3(entry))

    def icon_path(self):
        if self.icon:
            path = os.path.join(self.folder, self.icon)
            if os.path.exists(path):
                return path
        for name in ("icon.png", "preview.png"):
            path = os.path.join(self.folder, name)
            if os.path.exists(path):
                return path
        for path in sorted(glob.glob(os.path.join(self.folder, "*icon*.png"))):
            return path
        return ""


class Live2DModel(PetModel):
    """Python 侧只占个位：绘制交给 WebEngine 视图，paint() 什么都不画"""

    def __init__(self, spec: Live2DSpec):
        super().__init__(spec)
        self.info = spec.info
        self.entry_path = spec.entry_path

    def paint(self, painter, rect, pose):
        pass
