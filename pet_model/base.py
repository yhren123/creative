# -*- coding: utf-8 -*-
"""模型包的公共契约。

一个「模型」= 一个目录：
  model.json   元数据（id / label / canvas / kind / entry）
  *.png        分层贴图（kind = layered）
  model.py     自定义绘制（kind = procedural，里面定义 class Model）

主程序只认识这里的 PetModel 三个成员：width / height / paint()。
换模型 = 换目录，主程序一行不用改。
"""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, fields


class ModelError(Exception):
    """模型包缺失、损坏或加载失败。主程序捕获后提示并回退到默认模型。"""


@dataclass
class Pose:
    """一帧的连续姿态参数。模型只取自己认识的字段，多余的自动忽略。"""

    blink: float = 0.0      # 0 = 睁眼，1 = 闭眼
    gaze_x: float = 0.0     # -1 ~ 1，右为正
    gaze_y: float = 0.0     # -1 ~ 1，下为正
    mouth: float = 0.0      # 0 = 闭嘴，1 = 张到最大
    head: float = 0.0       # -1 ~ 1，低头 / 抬头
    tilt: float = 0.0       # -1 ~ 1，歪头
    breath: float = 0.0     # -1 ~ 1，呼吸相位
    swing: float = 0.0      # -1 ~ 1，身体摆动
    walk: float = 0.0       # -1 ~ 1，步态相位
    lift: float = 0.0       # 0 ~ 1，被拎起
    alert: float = 0.0      # 0 ~ 1，提醒举手
    wave: float = 0.0       # 0 ~ 1，挥手
    time: float = 0.0       # 秒，给需要自由动画的模型

    def as_dict(self):
        return asdict(self)

    @classmethod
    def field_names(cls):
        return tuple(f.name for f in fields(cls))


class ModelSpec:
    """model.json / meta.json 解析后的元数据。"""

    def __init__(self, folder, data):
        self.folder = folder
        self.id = data.get("id") or os.path.basename(folder)
        self.label = data.get("label") or self.id
        self.kind = data.get("kind") or "layered"
        self.entry = data.get("entry") or "model.py"
        self.icon = data.get("icon") or ""
        canvas = data.get("canvas") or {}
        self.width = float(canvas.get("width") or data.get("width") or 0)
        self.height = float(canvas.get("height") or data.get("height") or 0)
        self.capabilities = tuple(data.get("capabilities") or ())

    @classmethod
    def from_folder(cls, folder):
        for name in ("model.json", "meta.json"):
            path = os.path.join(folder, name)
            if os.path.exists(path):
                try:
                    with open(path, encoding="utf-8") as f:
                        data = json.load(f)
                except (OSError, ValueError) as ex:
                    raise ModelError("%s 解析失败：%s" % (path, ex))
                data.setdefault("id", os.path.basename(folder))
                return cls(folder, data)
        raise ModelError("目录里没有 model.json / meta.json：%s" % folder)

    def icon_path(self):
        if self.icon:
            path = os.path.join(self.folder, self.icon)
            if os.path.exists(path):
                return path
        for name in ("icon.png", "preview.png"):
            path = os.path.join(self.folder, name)
            if os.path.exists(path):
                return path
        return ""


class PetModel:
    """所有模型包的基类。子类至少要实现 paint()。"""

    def __init__(self, spec: ModelSpec):
        self.spec = spec
        self.width = spec.width
        self.height = spec.height

    @property
    def label(self):
        return self.spec.label

    def paint(self, painter, rect, pose: Pose):
        raise NotImplementedError

    def hit(self, x, y, rect) -> bool:
        """默认整块画布可点；想更精细（比如只算身体）的模型自己覆盖。"""
        return rect.contains(x, y)

    def close(self):
        pass
