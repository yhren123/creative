# -*- coding: utf-8 -*-
"""桌宠模型层：主程序只依赖这里，不再直接碰素材或绘制细节。

用法：
    from pet_model import registry, Pose
    registry.configure(SPRITE_DIR, MODELS_DIR)
    model = registry.load("style2")
    model.paint(painter, rect, Pose(blink=0.5, gaze_x=0.2))
"""
from .base import ModelError, ModelSpec, PetModel, Pose
from .live2d import LIVE2D_KIND
from . import registry

__all__ = ["ModelError", "ModelSpec", "PetModel", "Pose", "LIVE2D_KIND", "registry"]
