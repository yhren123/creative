# -*- coding: utf-8 -*-
"""全分层角色渲染：按 meta.json 描述的组顺序逐层绘制，不依赖任何 Live2D SDK。

每套样式一个目录（sprites/style1、sprites/style2），meta.json 里带有：
  width/height、anchors、groups（绘制顺序）、head（绕颈旋转的组）、
  eyes（眨眼缩放的组）、pupil_travel（瞳孔最大位移，像素）
"""
import json
import os

from PySide6.QtCore import QRectF
from PySide6.QtGui import QPixmap

# 缺 meta 字段时的兜底（老版本的 sprites/layered）
DEFAULT_GROUPS = ("01_back", "02_legs", "03_arm_l", "04_body", "05_arm_r",
                  "06_head", "07_mouth", "08_eyewhite", "09_pupils",
                  "10_lash_brow", "11_front", "12_skirt")
DEFAULT_HEAD = {"06_head", "07_mouth", "08_eyewhite", "09_pupils", "10_lash_brow", "11_front"}
DEFAULT_EYES = {"08_eyewhite", "09_pupils", "10_lash_brow"}
DEFAULT_TRAVEL = (1.1, 0.7)

# 越靠前的层视差越大，鼠标移动时有轻微伪 3D 错层感
PARALLAX = {"01_back": 0.25, "02_legs": 0.30, "03_arm_l": 0.55,
            "04_body": 0.50, "05_arm_r": 0.55, "06_head": 1.00,
            "07_mouth": 1.05, "08_eyewhite": 1.05, "09_pupils": 1.20,
            "10_lash_brow": 1.10, "11_front": 1.25, "12_skirt": 0.45,
            # style2（大头 Q 版）的组名
            "02_ears": 0.28, "03_legs": 0.32, "05_hands": 0.55}

LEG_GROUPS = {"02_legs", "03_legs"}
ARM_GROUPS = {"03_arm_l", "05_arm_r", "05_hands"}
SWAY_GROUPS = {"01_back", "11_front", "12_skirt"}
SKIRT_GROUPS = {"12_skirt"}


def scale_about(r, ay, factor):
    """以 ay 为锚做垂直缩放，保持锚点不动"""
    return QRectF(r.x(), ay - (ay - r.y()) * factor, r.width(), r.height() * factor)


class LayeredPet:
    def __init__(self, folder):
        self.folder = folder
        meta_path = os.path.join(folder, "meta.json")
        meta = {}
        if os.path.exists(meta_path):
            with open(meta_path, encoding="utf-8") as f:
                meta = json.load(f)

        self.groups = tuple(meta.get("groups") or DEFAULT_GROUPS)
        self.head = set(meta.get("head") or DEFAULT_HEAD)
        self.eyes = set(meta.get("eyes") or DEFAULT_EYES)
        travel = meta.get("pupil_travel") or DEFAULT_TRAVEL
        self.travel = (float(travel[0]), float(travel[1]))

        self.layers = {}
        for g in self.groups:
            path = os.path.join(folder, g + ".png")
            pm = QPixmap(path)
            if pm.isNull():
                raise SystemExit("缺少分层素材：%s" % path)
            self.layers[g] = pm

        a = meta.get("anchors") or {}
        if not a:
            raise SystemExit("缺少锚点信息：%s" % meta_path)
        self.w, self.h = meta.get("width"), meta.get("height")
        self.eye_y, self.mouth_y = a["eye"][1], a["mouth"][1]
        self.neck_x, self.neck_y = a["neck"]
        self.hip_y = a["hip"][1]
        self.shoulder_x, self.shoulder_y = a["shoulder_r"]

    def paint(self, p, rect, prm):
        """rect 为目标绘制矩形；prm 为连续参数字典"""
        sx, sy = rect.width() / self.w, rect.height() / self.h
        nx, ny = rect.x() + self.neck_x * sx, rect.y() + self.neck_y * sy
        ey, my = rect.y() + self.eye_y * sy, rect.y() + self.mouth_y * sy
        hy = rect.y() + self.hip_y * sy
        shx, shy = rect.x() + self.shoulder_x * sx, rect.y() + self.shoulder_y * sy
        gx, gy = prm.get("gaze_x", 0.0), prm.get("gaze_y", 0.0)
        blink = prm.get("blink", 0.0)
        walk = prm.get("walk", 0.0)
        lift = prm.get("lift", 0.0)
        alert = prm.get("alert", 0.0)
        swing = prm.get("swing", 0.0)
        wave = prm.get("wave", 0.0)
        # 头绕颈部转：歪头 + 俯仰 + 视线，全部合成同一个连续角度
        rot = prm.get("tilt", 0.0) * 11.0 + prm.get("head", 0.0) * 5.0 + gx * 2.0
        eye_sy = max(0.08, 1.0 - 0.92 * blink)
        mouth_sy = 1.0 + 0.9 * prm.get("mouth", 0.0)
        breath_sy = 1.0 + 0.012 * prm.get("breath", 0.0)

        for g in self.groups:
            r = QRectF(rect)
            r.translate(0, -(lift * 18.0 + alert * 12.0) * sy)  # 拎起 / 提醒时离地
            par = PARALLAX.get(g, 0.6)
            r.translate(gx * par * 1.3 * sx, gy * par * 0.5 * sy)
            if g in self.head:
                r.translate(gx * 1.2 * sx, gy * 0.6 * sy)
            if g in LEG_GROUPS:
                r.translate(walk * 7.0 * sx, -abs(walk) * 10.0 * sy + lift * 14.0 * sy)
            if g in ARM_GROUPS:
                sign = -1.0 if g.endswith("_l") else 1.0
                r.translate(sign * walk * 6.0 * sx, lift * 14.0 * sy)
            if g == "04_body":
                r = scale_about(r, hy, breath_sy)
            if g in self.eyes and blink > 0:
                r = scale_about(r, ey, eye_sy)
            if g == "07_mouth" and mouth_sy != 1.0:
                r = scale_about(r, my, mouth_sy)
            if g == "09_pupils":
                # 行程按眼睛实际大小算，写死在 meta 里；给大了瞳孔会顶到眼白边缘
                r.translate(gx * self.travel[0] * sx, gy * self.travel[1] * sy)
            if g in SWAY_GROUPS:
                r.translate(swing * (2.0 if g == "11_front" else 1.2) * sx, 0)
            if g in SKIRT_GROUPS:
                r.translate(walk * 1.2 * sx, 0)
            p.save()
            if g in self.head and rot:
                p.translate(nx, ny)
                p.rotate(rot)
                p.translate(-nx, -ny)
            arm_rot = -75.0 * alert
            if abs(wave) > 0.01:
                arm_rot -= 50.0 + 25.0 * wave
            if g == "05_arm_r" and arm_rot:
                p.translate(shx, shy)
                p.rotate(arm_rot)
                p.translate(-shx, -shy)
            p.drawPixmap(r, self.layers[g], QRectF(0, 0, self.w, self.h))
            p.restore()
