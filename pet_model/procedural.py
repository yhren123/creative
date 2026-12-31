# -*- coding: utf-8 -*-
"""程序化模型：画什么完全由 model.py 里的代码决定，不要任何图片素材。

包结构：
  model.json   {"kind": "procedural", "entry": "model.py", "canvas": {...}}
  model.py     class Model(width, height).paint(painter, rect, pose)
"""
from __future__ import annotations

import importlib.util
import os
import sys

from .base import ModelError, ModelSpec, PetModel


def _load_module(path, module_name):
    if not os.path.exists(path):
        raise ModelError("缺少绘制入口：%s" % path)
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise ModelError("无法加载绘制入口：%s" % path)
    module = importlib.util.module_from_spec(spec)
    folder = os.path.dirname(path)
    if folder not in sys.path:
        sys.path.insert(0, folder)          # 允许 model.py 引用同目录的辅助模块
    try:
        spec.loader.exec_module(module)
    except Exception as ex:
        raise ModelError("%s 执行失败：%s" % (os.path.basename(path), ex))
    return module


class ProceduralModel(PetModel):
    def __init__(self, spec: ModelSpec):
        super().__init__(spec)
        module = _load_module(os.path.join(spec.folder, spec.entry),
                              "pet_model_pack_%s" % spec.id.replace("-", "_"))
        cls = getattr(module, "Model", None)
        if cls is None:
            raise ModelError("%s 里没有 class Model" % spec.entry)
        module_w = float(getattr(module, "WIDTH", 0) or 0)
        module_h = float(getattr(module, "HEIGHT", 0) or 0)
        self.width = self.width or module_w
        self.height = self.height or module_h
        if not self.width or not self.height:
            raise ModelError("程序化模型必须在 model.json 的 canvas 或 model.py 的 WIDTH/HEIGHT 里声明尺寸")
        try:
            self._model = cls(self.width, self.height)
        except Exception as ex:
            raise ModelError("%s 初始化失败：%s" % (spec.entry, ex))

    def paint(self, painter, rect, pose):
        self._model.paint(painter, rect, pose)
