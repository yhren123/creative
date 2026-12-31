# -*- coding: utf-8 -*-
"""模型注册表：扫目录、给主程序一份可选列表、按 id 实例化。

扫描两个地方：
  sprites/<name>/   老素材（有 meta.json + 分层 PNG），内置模型
  models/<name>/    新模型包（model.json），放进来就自动出现在设置里
                   目录里带 *.model3.json 时按 Live2D 模型识别，不需要 model.json

装不上的包不会让程序崩，只是不出现在列表里（原因写进 issues 便于排查）。
"""
from __future__ import annotations

import os

from .base import ModelError, ModelSpec, PetModel
from .layered import LayeredModel
from .live2d import LIVE2D_KIND, Live2DModel, Live2DSpec
from .procedural import ProceduralModel

_PKG_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_sprites_dir = os.path.join(_PKG_DIR, "sprites")
_models_dir = os.path.join(_PKG_DIR, "models")

BUILTIN_ORDER = ("style1", "style2")
BUILTIN_LABELS = {"style1": "肥鱼青春版", "style2": "Q版肥鱼"}

_issues = []          # [(路径, 原因)]，设置面板可以拿去做诊断


def configure(sprites_dir=None, models_dir=None):
    """由主程序在启动时指定目录（打包后 BUNDLE_DIR 才是权威路径）。"""
    global _sprites_dir, _models_dir
    if sprites_dir:
        _sprites_dir = sprites_dir
    if models_dir:
        _models_dir = models_dir
    _issues.clear()


def _scan():
    specs = {}
    for root in (_sprites_dir, _models_dir):
        if not root or not os.path.isdir(root):
            continue
        for name in sorted(os.listdir(root)):
            folder = os.path.join(root, name)
            if not os.path.isdir(folder):
                continue
            try:
                spec = Live2DSpec.try_from_folder(folder) or ModelSpec.from_folder(folder)
            except ModelError as ex:
                if os.path.exists(os.path.join(folder, "meta.json")) and \
                        all(folder != f for f, _ in _issues):
                    _issues.append((folder, str(ex)))
                continue
            label = BUILTIN_LABELS.get(spec.id)
            if label and spec.label == spec.id:
                spec.label = label
            specs[spec.id] = spec         # 同名时 models/ 覆盖 sprites/
    return specs


def _order(spec):
    if spec.id in BUILTIN_ORDER:
        return (0, BUILTIN_ORDER.index(spec.id), "")
    return (1, 0, spec.label)


def list_specs():
    return sorted(_scan().values(), key=_order)


def ids():
    return tuple(s.id for s in list_specs())


def labels():
    return tuple((s.id, s.label) for s in list_specs())


def default_id():
    specs = list_specs()
    if not specs:
        raise ModelError("一个模型都没有：%s" % (_sprites_dir or "?"))
    for spec in specs:
        if spec.id in BUILTIN_ORDER:
            return spec.id
    return specs[0].id


def get_spec(model_id):
    for spec in list_specs():
        if spec.id == model_id:
            return spec
    raise ModelError("找不到模型：%s" % model_id)


def load(model_id) -> PetModel:
    spec = get_spec(model_id)
    if spec.kind == LIVE2D_KIND:
        return Live2DModel(spec)
    if spec.kind == "procedural":
        return ProceduralModel(spec)
    return LayeredModel(spec)


def issues():
    _scan()
    return list(_issues)
