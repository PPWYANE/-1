# -*- coding: utf-8 -*-
"""把抠好的素材导出成「可逐一检查」的文件夹。

产物（每次改完素材重跑一次即可）：
    抠图检查/
      01_hero_idle.png        ← 4 倍放大 + 深绿底，肉眼能看出 1px 残留
      ...
      25_enemy_catgirl_5.png
      原图/                   ← 25 张游戏实际使用的 128×128 透明 PNG
      总览_主角侧面.png 等     ← 每套 6 帧并排，看动作连贯性
      说明.txt

用法： python tools/export_check.py
"""
import os
import shutil
import sys
from PIL import Image, ImageDraw, ImageFont

ROOT = r"E:\workbuddy"
SRC = os.path.join(ROOT, "game", "assets")
DST = os.path.join(ROOT, "抠图检查")

ZOOM = 4                     # 单张放大倍数
BG = (26, 42, 26)            # 深绿底（接近游戏内草原底色 #1a2a1a）
FG = (235, 240, 235)
DIM = (150, 165, 150)

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ORDER = (
    ["hero_idle"]
    + ["hero_side_%d" % i for i in range(6)]
    + ["hero_back_%d" % i for i in range(6)]
    + ["enemy_slime_%d" % i for i in range(6)]
    + ["enemy_catgirl_%d" % i for i in range(6)]
    + ["enemy_devil_%d" % i for i in range(6)]
)

GROUPS = [
    ("主角·待机", ["hero_idle"]),
    ("主角·侧面跑步（朝右，向左走是镜像）", ["hero_side_%d" % i for i in range(6)]),
    ("主角·背面跑步（纯向上移动时使用）", ["hero_back_%d" % i for i in range(6)]),
    ("怪物·史莱姆 normal（基础怪）", ["enemy_slime_%d" % i for i in range(6)]),
    ("怪物·猫娘 fast（第二档怪）", ["enemy_catgirl_%d" % i for i in range(6)]),
    ("怪物·小恶魔 tank（第三档怪，6 帧）", ["enemy_devil_%d" % i for i in range(6)]),
]


def font(size=14):
    for p in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf",
              r"C:\Windows\Fonts\arial.ttf"):
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def composed(name, zoom=ZOOM):
    """透明图 → 深底放大图（最近邻，保留硬边，便于看残留像素）"""
    p = os.path.join(SRC, name + ".png")
    im = Image.open(p).convert("RGBA")
    big = im.resize((im.width * zoom, im.height * zoom), Image.NEAREST)
    return big


def make_single(name, idx):
    big = composed(name)
    label_h = 22
    canvas = Image.new("RGB", (big.width, big.height + label_h), BG)
    canvas.paste(big, (0, 0), big)
    d = ImageDraw.Draw(canvas)
    d.text((4, big.height + 3), "%02d  %s.png" % (idx, name), fill=DIM, font=font(13))
    return canvas


def make_overview(title, names, cell=128 * 3, pad=10, cols=3):
    rows = (len(names) + cols - 1) // cols
    label_h = 20
    W = cols * (cell + pad) + pad
    H = rows * (cell + label_h + pad) + pad + 24
    canvas = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(canvas)
    d.text((pad, 5), title, fill=FG, font=font(15))
    for i, n in enumerate(names):
        r, c = divmod(i, cols)
        x = pad + c * (cell + pad)
        y = 24 + r * (cell + label_h + pad)
        cellim = composed(n, zoom=cell // 128)
        canvas.paste(cellim, (x, y), cellim)
        d.text((x + 2, y + cell + 3), n.replace("_", " "), fill=DIM, font=font(12))
    return canvas


def main():
    if not os.path.isdir(SRC):
        print("找不到", SRC)
        return 1
    if os.path.isdir(DST):
        shutil.rmtree(DST)
    os.makedirs(os.path.join(DST, "原图"), exist_ok=True)

    missing = [n for n in ORDER if not os.path.exists(os.path.join(SRC, n + ".png"))]
    if missing:
        print("缺图:", missing)

    for i, name in enumerate(ORDER, 1):
        img = make_single(name, i)
        img.save(os.path.join(DST, "%02d_%s.png" % (i, name)))
        shutil.copy2(os.path.join(SRC, name + ".png"),
                     os.path.join(DST, "原图", "%02d_%s.png" % (i, name)))

    for title, names in GROUPS:
        ov = make_overview(title, names)
        safe = title.split("（")[0].replace("·", "_")
        ov.save(os.path.join(DST, "总览_%s.png" % safe))

    readme = """抠图素材检查包
==============================

怎么用
------
1. 先看「总览_*.png」，一套 6 帧并排，看动作连不连贯、有没有多余东西。
2. 想逐个细看，就按 01 → 25 顺序打开根目录里的图：
   都是 4 倍放大 + 深绿底（和游戏内草地一个色），1 像素的残留也能看出来。
3. 「原图」文件夹里是游戏真正用的 128×128 透明 PNG，
   用支持透明的看图工具打开是白底，容易看漏，所以才有上面那套深底放大版。

编号顺序
--------
01        主角 待机
02 ~ 07   主角 侧面跑步 6 帧（朝右，向左走用镜像）
08 ~ 13   主角 背面跑步 6 帧（只有纯向上移动时才用）
14 ~ 19   怪物 史莱姆（normal，基础怪）
20 ~ 25   怪物 猫娘（fast，第二档怪）
26 ~ 34   怪物 小恶魔（tank，第三档怪，9 帧）

素材来源
--------
· 主角侧面 / 史莱姆 / 猫娘：直接用「素材/…/拆分」里你抠好的逐帧图，
  不再等分切格子（所以裙摆不会被切掉）。
· 主角背面：本轮**没有重建**，沿用之前那一版（你说不需要改）。
· 小恶魔：来自 GIF，共 9 帧。GIF 原图的"透明"其实是画进去的灰白棋盘格，
  已按底色抠掉。

下面这些是「有意为之」，不是抠漏
------------------------------
· 史莱姆两腿之间是透空的（原本那里是和背景一样的白底，被腿围成一个封闭口袋，
  泛洪进不去，已专门挖掉）。
· 主角、猫娘脚边有一圈黑色轮廓——那是原图自带的描边，不是残留。
· **猫娘脚下的灰色投影是保留的**（不是没抠干净）。它本来就在素材里，能让人物看起来
  站在地上、更有立体感，所以保留；游戏里对这种"自带投影"的种族就不再画代码椭圆阴影，
  避免两层叠成一坨黑饼。
· 史莱姆、小恶魔没有自带投影，游戏里统一用代码画很淡的椭圆阴影。
· 角色都不是居中的：水平按「帧中心」对齐（不是按图像内容居中），
  这样跑动时裙摆/腿的摆动才不会被抵消掉。垂直是脚底对齐。

发现问题怎么报
--------------
说「第几号图 + 哪个方位」就行，例如「17 号图右下角有个白点」。
"""
    with open(os.path.join(DST, "说明.txt"), "w", encoding="utf-8-sig", newline="\r\n") as f:
        f.write(readme)

    files = sorted(os.listdir(DST))
    print("导出完成：%s" % DST)
    print("  单张检查图 %d 张（%dx 放大）" % (len(ORDER), ZOOM))
    print("  原尺寸透明图 %d 张" % len(ORDER))
    print("  总览图 %d 张" % len(GROUPS))
    print("  根目录文件：", ", ".join(f for f in files if f.endswith(".png") or f.endswith(".txt"))[:200])
    return 0


if __name__ == "__main__":
    sys.exit(main())
