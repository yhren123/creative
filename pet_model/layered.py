# -*- coding: utf-8 -*-
"""分层贴图模型：把原来 layered_pet.LayeredPet 包成标准模型包。

变换逻辑仍然在 layered_pet.py 里（唯一实现来源），这里只做协议适配，
所以老的 sprites/style1、style2 不用搬、不用改，直接就是两个内置模型。
"""
from __future__ import annotations

import os

from layered_pet import LayeredPet

from .base import ModelError, ModelSpec, PetModel


class LayeredModel(PetModel):
    def __init__(self, spec: ModelSpec):
        super().__init__(spec)
        try:
            self._impl = LayeredPet(spec.folder)
        except SystemExit as ex:               # 老代码用 SystemExit 报缺素材
            raise ModelError(str(ex))
        except OSError as ex:
            raise ModelError("读取分层素材失败：%s" % ex)
        self.width = float(self._impl.w)
        self.height = float(self._impl.h)

    def paint(self, painter, rect, pose):
        self._impl.paint(painter, rect, pose.as_dict())

    def icon_path(self):
        for name in ("icon.png", "preview.png"):
            path = os.path.join(self.spec.folder, name)
            if os.path.exists(path):
                return path
        return self.spec.icon_path()
