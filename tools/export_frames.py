# -*- coding: utf-8 -*-
"""把游戏里正在用的精灵帧，导出成「可修的单帧 PNG」。

为什么要这一步：
  素材是 AI 生成的 GIF，进游戏要经过 GIF→拆帧→抠底→缩放 这么一条管线。
  想修其中某几帧的白边，从 GIF 层面改是没意义的（一重新跑管线又被覆盖），
  而用户不打算碰 GIF。所以直接把**成品帧**复制出来给他改：
  改完用 apply_frames.py 覆盖回 game/assets，不进任何重处理，他改什么样就是什么样。

产出：
  素材/怪物素材/可修帧/<中文名>/01.png ... NN.png    ← 拿去改的
  素材/怪物素材/可修帧/<中文名>/_预览.png             ← 2 倍放大 + 帧号 + 棋盘底
  「棋盘底」是为了看清白边：白底上白边是隐形的，灰白格子上一眼就露。
"""
import os
import shutil

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "game", "assets")
OUT = os.path.join(ROOT, "素材", "怪物素材", "可修帧")

# key -> (中文目录名, 说明)
SETS = [
    ("slime",       "史莱姆",   "第一档 · 基础"),
    ("catgirl",     "猫娘",     "第二档 · 快"),
    ("devil",       "小恶魔",   "第三档 · 硬"),
    ("spider",      "蜘蛛娘",   "第四档 · 6 分钟后登场"),
    ("dragon_blue", "蓝龙娘",   "精英怪 · 5.5 分钟后登场"),
    ("dragon_red",  "红龙娘",   "Boss · 每 5 分钟一只"),
]

FONT_PATH = "C:/Windows/Fonts/msyh.ttc"
ZOOM = 2
PER_ROW = 6


def checker_bg(w, h, cell=8):
    """灰白棋盘：透明区域在图上显示成格子，白边/残底会一眼露出来。"""
    im = Image.new("RGB", (w, h), (255, 255, 255))
    d = ImageDraw.Draw(im)
    for y in range(0, h, cell):
        for x in range(0, w, cell):
            if ((x // cell) + (y // cell)) % 2:
                d.rectangle([x, y, x + cell - 1, y + cell - 1], fill=(222, 222, 226))
    return im


def make_preview(files, title, dst):
    """先按原始 128×128 画布逐帧拼版，再整体放大 —— 不要先放大再贴。

    这样每格里的角色位置和游戏里完全一致，角色在画布内左右漂移一眼能看出来；
    反过来先放大再贴，每帧都被单独居中，会把这个信息抹掉。
    """
    n = len(files)
    cell = 128
    label_h = 18
    pad = 6
    rows = (n + PER_ROW - 1) // PER_ROW
    W = PER_ROW * (cell + pad) + pad
    H = rows * (cell + label_h + pad) + pad + 26
    plate = checker_bg(W, H, 8)
    d = ImageDraw.Draw(plate)
    try:
        f_big = ImageFont.truetype(FONT_PATH, 16)
        f_small = ImageFont.truetype(FONT_PATH, 11)
    except Exception:
        f_big = f_small = ImageFont.load_default()
    d.text((pad, 5), title, font=f_big, fill=(30, 30, 30))
    for i, fp in enumerate(files):
        r, c = divmod(i, PER_ROW)
        x = pad + c * (cell + pad)
        y = 26 + pad + r * (cell + label_h + pad)
        im = Image.open(fp).convert("RGBA")
        plate.paste(im, (x, y), im)
        d.rectangle([x - 1, y - 1, x + cell, y + cell], outline=(120, 120, 130))
        d.text((x + 1, y + cell + 1), "%02d" % (i + 1), font=f_small, fill=(180, 40, 40))
    plate = plate.resize((W * ZOOM, H * ZOOM), Image.NEAREST)
    plate.save(dst)


def main():
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    total = 0
    for key, cn, desc in SETS:
        files = sorted(
            (f for f in os.listdir(SRC) if f.startswith("enemy_%s_" % key) and f.endswith(".png")),
            key=lambda s: int(s.rsplit("_", 1)[1].split(".")[0]),
        )
        if not files:
            print("跳过（没有帧）：%s" % key)
            continue
        d = os.path.join(OUT, cn)
        os.makedirs(d, exist_ok=True)
        paths = []
        for i, f in enumerate(files):
            src = os.path.join(SRC, f)
            dst = os.path.join(d, "%02d.png" % (i + 1))
            shutil.copyfile(src, dst)
            paths.append(dst)
        make_preview(paths, "%s（%s）共 %d 帧" % (cn, desc, len(paths)),
                     os.path.join(d, "_预览.png"))
        total += len(paths)
        print("%-10s %2d 帧 -> %s" % (cn, len(paths), os.path.relpath(d, ROOT)))
    print("\n共导出 %d 张单帧。改完跑 tools/apply_frames.py 覆盖回游戏。" % total)


if __name__ == "__main__":
    main()
