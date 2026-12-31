# -*- coding: utf-8 -*-
"""把两套分层素材各自合成运行时图层，输出到 sprites/<style>/。

- style1：原版（纤细全身），crop 与锚点沿用历史值，保证外观不变
- style2：新版（大头 Q 版），crop 按整体包围盒自动取，锚点按各层包围盒自动推

每套输出：若干组 PNG + meta.json（含 width/height/anchors/groups/head/eyes/pupil_travel）
"""
from PIL import Image
import glob
import json
import os
import shutil

ROOT = os.path.dirname(os.path.abspath(__file__))
SPRITES = os.path.join(ROOT, "sprites")
PET_H = 300          # 默认画布高度；每套可在 STYLES 里用 pet_h 覆盖

STYLES = {
    "style1": {
        "src": os.path.join(ROOT, "style1", "layers"),
        "crop": (280, 0, 1000, 1280),
        "pet_h": 300,
        "groups": [
            ("01_back",      ("02", "03")),
            ("02_legs",      ("04", "05")),
            ("03_arm_l",     ("06",)),
            ("04_body",      ("07", "08")),
            ("05_arm_r",     ("09",)),
            ("06_head",      ("10", "11", "12")),
            ("07_mouth",     ("13",)),
            ("08_eyewhite",  ("14", "15")),
            ("09_pupils",    ("16", "17")),
            ("10_lash_brow", ("18", "19", "20", "21")),
            ("11_front",     ("22",)),
            ("12_skirt",     ("23",)),
        ],
        "head": ("06_head", "07_mouth", "08_eyewhite", "09_pupils", "10_lash_brow", "11_front"),
        "eyes": ("08_eyewhite", "09_pupils", "10_lash_brow"),
        # 原图坐标，历史值，别动（一动外观就变）
        "anchors": {
            "eye": (630, 183), "mouth": (640, 225), "head": (640, 200),
            "neck": (655, 247),
            "shoulder_r": (570, 300), "shoulder_l": (720, 300),
            "hip": (640, 700), "center": (640, 640),
        },
    },
    "style2": {
        "src": os.path.join(ROOT, "live2dlayer_project", "layers"),
        "crop": "auto",
        "pet_h": 245,      # Q 版头大，按 300 会显得占地方，压到 245
        "groups": [
            ("01_back",      ("02",)),                        # 后发
            ("02_ears",      ("03", "04")),                   # 鲸耳（在身体之后）
            ("03_legs",      ("05", "06")),                   # 腿袜 + 鞋
            ("04_body",      ("07", "08")),                   # 上衣 + 脖子
            ("05_hands",     ("09", "10")),                   # 手套
            ("06_head",      ("11", "12")),                   # 头型 + 脸
            ("07_mouth",     ("13", "14")),                   # 鼻 + 嘴
            ("08_eyewhite",  ("15", "16")),
            ("09_pupils",    ("17", "18")),
            ("10_lash_brow", ("19", "20", "21", "22")),       # 睫毛 + 眉
            ("11_front",     ("23",)),                        # 前发
        ],
        "head": ("02_ears", "06_head", "07_mouth", "08_eyewhite",
                 "09_pupils", "10_lash_brow", "11_front"),
        "eyes": ("08_eyewhite", "09_pupils", "10_lash_brow"),
        # 锚点全部由包围盒推
        "anchor_from_bbox": True,
    },
}

# 自动推锚点时用到的层号
BB = {
    "face": "12", "neck": "08", "mouth": "14",
    "eyewhite_l": "15", "eyewhite_r": "16",
    "irides_l": "17", "irides_r": "18",
    "hand_l": "09", "hand_r": "10", "legwear": "05",
}


def bbox_of(files_by_no, *nos):
    """把若干层叠起来取 alpha 包围盒"""
    im = None
    for no in nos:
        cur = Image.open(files_by_no[no]).convert("RGBA")
        if im is None:
            im = Image.new("RGBA", cur.size, (0, 0, 0, 0))
        im.alpha_composite(cur)
    return im.getchannel("A").getbbox()


def center(bb):
    return ((bb[0] + bb[2]) / 2.0, (bb[1] + bb[3]) / 2.0)


def build(name, cfg):
    src = cfg["src"]
    if not os.path.isdir(src):
        raise SystemExit("缺少分层素材目录：%s" % src)
    files = sorted(glob.glob(os.path.join(src, "*.png")))
    by_no = {os.path.basename(p).split("_")[0]: p for p in files}
    canvas = Image.open(files[0]).size

    if cfg["crop"] == "auto":
        all_bb = bbox_of(by_no, *[n for n in by_no if n != "01"])
        crop = all_bb
    else:
        crop = cfg["crop"]
    pet_h = cfg.get("pet_h", PET_H)
    cw, ch = crop[2] - crop[0], crop[3] - crop[1]
    s = pet_h / float(ch)
    out_w = max(1, int(round(cw * s)))

    out_dir = os.path.join(SPRITES, name)
    if os.path.isdir(out_dir):
        shutil.rmtree(out_dir)
    os.makedirs(out_dir)

    for gname, nos in cfg["groups"]:
        g = Image.new("RGBA", canvas, (0, 0, 0, 0))
        for no in nos:
            if no not in by_no:
                raise SystemExit("%s 缺层 %s" % (name, no))
            g.alpha_composite(Image.open(by_no[no]).convert("RGBA"))
        cut = g.crop(crop).resize((out_w, pet_h), Image.LANCZOS)
        cut.save(os.path.join(out_dir, gname + ".png"))

    # ---- 锚点 ----
    if cfg.get("anchor_from_bbox"):
        face = bbox_of(by_no, BB["face"])
        neck = bbox_of(by_no, BB["neck"])
        mouth = bbox_of(by_no, BB["mouth"])
        iris = bbox_of(by_no, BB["irides_l"], BB["irides_r"])
        hl = bbox_of(by_no, BB["hand_l"])
        hr = bbox_of(by_no, BB["hand_r"])
        leg = bbox_of(by_no, BB["legwear"])
        raw = {
            "eye": center(iris),
            "mouth": center(mouth),
            "head": center(face),
            "neck": ((neck[0] + neck[2]) / 2.0, neck[3]),
            "shoulder_r": center(hr),          # 画面左侧 = 角色右肩
            "shoulder_l": center(hl),
            "hip": ((leg[0] + leg[2]) / 2.0, leg[1]),
            "center": ((crop[0] + crop[2]) / 2.0, (crop[1] + crop[3]) / 2.0),
        }
        # 瞳孔行程：按单只眼算虹膜在眼白里还能走的那点余量（双眼并集会算大）
        mx, my = [], []
        for white_no, iris_no in ((BB["eyewhite_l"], BB["irides_l"]),
                                  (BB["eyewhite_r"], BB["irides_r"])):
            wb = bbox_of(by_no, white_no)
            ib = bbox_of(by_no, iris_no)
            mx.append(((wb[2] - wb[0]) - (ib[2] - ib[0])) * 0.5 * s * 0.8)
            my.append(((wb[3] - wb[1]) - (ib[3] - ib[1])) * 0.5 * s * 0.8)
        travel = [round(max(0.9, sum(mx) / len(mx)), 2),
                  round(max(0.5, sum(my) / len(my)), 2)]
    else:
        raw = cfg["anchors"]
        travel = [1.1, 0.7]      # style1 的历史值
        iris_w = iris_h = 0

    anchors = {k: [round((v[0] - crop[0]) * s, 1), round((v[1] - crop[1]) * s, 1)]
               for k, v in raw.items()}

    meta = {
        "style": name,
        "width": out_w,
        "height": pet_h,
        "anchors": anchors,
        "groups": [g for g, _ in cfg["groups"]],
        "head": list(cfg["head"]),
        "eyes": list(cfg["eyes"]),
        "pupil_travel": travel,
    }
    with open(os.path.join(out_dir, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    print("[%s] %dx%d  锚点=%s  瞳孔行程=%s" % (name, out_w, pet_h, anchors, travel))
    return meta


def _rounded_icon(im, side_px=512, radius_ratio=0.2):
    """整图等比缩放、白底补成正方形，四角做圆弧（外面透明）。

    不做任何抠图/裁切，原图里有什么就是什么。
    """
    from PIL import ImageDraw
    side = max(im.size)
    square = Image.new("RGBA", (side, side), (255, 255, 255, 255))
    square.paste(im, ((side - im.width) // 2, (side - im.height) // 2))
    square = square.resize((side_px, side_px), Image.LANCZOS)

    SS = 4                                   # 4 倍超采样，圆角边缘才不毛
    mask = Image.new("L", (side_px * SS, side_px * SS), 0)
    radius = int(side_px * radius_ratio) * SS
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, side_px * SS - 1, side_px * SS - 1), radius=radius, fill=255)
    mask = mask.resize((side_px, side_px), Image.LANCZOS)

    out = Image.new("RGBA", (side_px, side_px), (0, 0, 0, 0))
    out.paste(square, (0, 0), mask)
    return out


def build_icon():
    """应用图标：整张 icon-src.png 直接缩放（不抠图、不裁切）；没有才退回 style1 的头部"""
    custom = os.path.join(ROOT, "icon-src.png")
    if os.path.exists(custom):
        icon = _rounded_icon(Image.open(custom).convert("RGBA"))
        icon.resize((64, 64), Image.LANCZOS).save(os.path.join(SPRITES, "icon.png"))
        icon.save(os.path.join(ROOT, "icon.ico"),
                  sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
        print("图标已更新（icon-src.png 等比缩放 + 白底圆角）")
        return

    src = os.path.join(ROOT, "style1", "layers")
    files = sorted(glob.glob(os.path.join(src, "*.png")))
    by_no = {os.path.basename(p).split("_")[0]: p for p in files}
    full = Image.new("RGBA", Image.open(files[0]).size, (0, 0, 0, 0))
    for p in files:
        if "reference" in os.path.basename(p):
            continue
        full.alpha_composite(Image.open(p).convert("RGBA"))
    head = full.crop((430, 80, 850, 500))
    head.resize((64, 64), Image.LANCZOS).save(os.path.join(SPRITES, "icon.png"))
    head.resize((256, 256), Image.LANCZOS).save(
        os.path.join(ROOT, "icon.ico"),
        sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("图标已更新")


if __name__ == "__main__":
    for style_name, style_cfg in STYLES.items():
        build(style_name, style_cfg)
    build_icon()
