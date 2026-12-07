# -*- coding: utf-8 -*-
"""
场景素材的「画风统一」后处理：在 build_scene.py 之后运行。

为什么要这一步
--------------
角色素材是日系 Q 版：深色粗描边 + 明暗渐变 + 300~600 种颜色。
场景素材是极简扁平：**完全没有描边** + 平涂 + 11~29 种颜色。
两者贴在一起，角色像"贴纸贴在色卡上"，玩家一眼就觉得不是一个世界的东西。

实测数据（`tools/check_style.py` 可复现）：

    | 类目     | 色块种类 | 平均亮度 |
    |----------|----------|----------|
    | 主角     | 305~329  | 145~163  |
    | 敌人     | 558~641  | 118~130  |
    | 草地地砖 | 3        | 125      |
    | 装饰物   | 11~29    | 82~122   |

三件事最拉大落差，也最容易用程序补：

1) **描边**：角色有近黑描边，装饰物一个都没有 -> `outline_deco()`
   给每个装饰物外侧加一圈深色轮廓，和角色变成同一种"手绘卡通"语言。
   **但宽度要克制**：一开始给 2px，在 60~100px 的小物件上等于给东西套了个
   黑边相框，玩家反馈"太厚、过于卡通化"。现在 1px + 提亮的暗绿色，
   只留"一圈柔和的暗轮廓"，既能和角色呼应，又不抢戏。

2) **饱和度**：草地是 (39,174,96)，饱和度 63%，比角色艳一大截。
   艳色地面会抢走视觉焦点，角色反而"沉下去" -> `tone_tile()`
   把地砖整体往灰度拉 28%，色相不变。

3) **亮度**：角色 145~163，地面 125，角色像单独打了光。
   降饱和会顺带把地面亮度拉到角色附近，两者落在同一光环境里。

不做的事
--------
- 不改尺寸：放大位图会糊，树要更大的话在渲染层用 drawImage 缩放。
- 不给地砖加纹理：地砖是 128x128 平铺的，格内纹理必然被看出重复
  （实测过：草叶笔触在同一格里重复 651 次，比不加更脏）。
  地面的层次感交给渲染层的「跨格大尺度明暗」，见 index.html 的 drawAmbient()。

用法
----
    python tools/build_style.py              # 处理 game/assets/sc_*.png（就地覆盖）
    python tools/build_style.py --check      # 只报告当前状态，不写文件
    python tools/build_style.py --sat 1.0    # 关掉降饱和，只加描边
"""
import argparse
import random
import sys
from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter
from PIL.PngImagePlugin import PngInfo

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "game" / "assets"

# 描边色：比纯黑柔一点、带一点绿，压在草地上不会像硬抠的黑色杂边。
#
# 宽度从 2px 收到 1px（R26）：2px 在 60~100px 的小物件上占比太大，
# 树和石头看着像贴纸/漫画分镜，玩家原话「描边太厚，显得过于卡通化」。
# 描边这个手段本身是对的（没有描边的扁平色块和角色差得更远），
# 但要「刚好看得见一圈」而不是「一圈占了物件的 1/15」。
# 颜色也同时提亮一档 —— 用 (16,24,20) 这种近黑时，1px 依然像硬抠的杂边；
# 提到 (40,52,44) 后是一条柔和的暗轮廓，和角色那种近黑线仍能呼应但不抢眼。
OUTLINE_COLOR = (40, 52, 44)
OUTLINE_PX = 1

# 地砖降饱和系数：1.0 = 不动，0.72 = 往灰度靠 28%
TILE_SAT = 0.72
# 地砖压暗系数：降饱和只改饱和度、几乎不动亮度（灰度化天然保亮度），
# 要把地面从 126 拉到角色附近还得单独乘一次
TILE_DARK = 0.90
# 逐像素颗粒幅度：抹平方块后全靠它把纯色打散，0 = 关掉
GRAIN_AMP = 7

# 需要加描边的装饰物（模糊匹配前缀）
DECO_PREFIX = ("sc_tree_", "sc_rock_", "sc_stele", "sc_log", "sc_bush_")
# 需要调色的地砖（tile 无 alpha，四边铺满）
TILE_PREFIX = ("sc_grass_", "sc_soil_", "sc_gr_pebble_", "sc_gr_tree_", "sc_road_")
# 需要抹平杂色块的地砖。
# 一开始只处理 sc_grass_*，结果画面上方块还在 —— 因为**路砖和森林砖的
# 草地底色也带着同一套方块花纹**，而路网占了画面中央一大片。
# 现在全部 tile 都过一遍：flatten 只抹「接近本图主色」的像素，
# 路的米黄 (182,146,91) 与草地主色 (56,144,93) 曼哈顿距离 130，不会被误伤。
FLATTEN_PREFIX = TILE_PREFIX
# 按砖的类型分组给参数（tol, min_share）——
# 路砖有草绿+米黄两个基色，方块色 (48,125,81) 占 7%，min_share 必须低于 0.15
# 才能同时把草和路都认成基色；森林砖的树色占 5~20%，min_share 要高于它，
# 否则树会被当成"基色"保留、而周围的方块反而被归并到树色上，整张砖发花。
FLATTEN_PARAMS = {
    "road":    (75, 0.15),   # 草 + 路 两个基色，容差放宽（路上方块距路色 41）
    "default": (45, 0.30),   # 只有草地是基色；树距草色 58 > 45，安全保留
}


def is_deco(name: str) -> bool:
    return name.startswith(DECO_PREFIX)


def is_tile(name: str) -> bool:
    return name.startswith(TILE_PREFIX)


def outline_deco(im: Image.Image, px: int = OUTLINE_PX,
                 color=OUTLINE_COLOR) -> Image.Image:
    """给透明底装饰物加外描边。

    做法：把 alpha 通道做最大值滤波（膨胀）得到外轮廓，填深色当底，
    再把原图叠上去。膨胀前要先把画布撑大 px 圈，否则贴边的物体
    描边会被画布边界裁掉（树和草丛都是贴着 bbox 边的）。
    """
    pad = px + 2
    w, h = im.size
    canvas = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    canvas.alpha_composite(im, (pad, pad))
    grown = canvas.getchannel("A").filter(ImageFilter.MaxFilter(px * 2 + 1))
    sil = Image.new("RGBA", canvas.size, color + (0,))
    sil.putalpha(grown)
    sil.alpha_composite(canvas)
    return sil


def flatten_tile(im: Image.Image, tol: int = 45,
                 min_share: float = 0.04) -> Image.Image:
    """把地砖上「和本图主色接近」的杂色方块抹平。

    这批素材的每张 tile 都是「1~2 个主色 + 一堆 32px 的方块花纹」。
    整片铺开后满屏规则马赛克，玩家第一反应是「贴图错误」，
    这是实测下来最影响观感的一处，比装饰物杂乱更严重。

    做法：先把占比 >= min_share 的颜色当成「基色」（草地砖只有草绿，
    路砖有草绿 + 米黄两个），其余每个像素归并到距离最近的基色，
    前提是距离 <= tol。超过 tol 的保留原样 —— 树的深绿、路缘过渡
    都靠这一条活下来；不加这个限制，森林砖上的树会被整片抹成草地。

    为什么 tol 要给到 45 而不是更小：实测方块色和基色的曼哈顿距离
    在 39~62 之间（路砖上的 (48,125,81) 距草色 39，(148,141,89) 距路色 41），
    一开始用 34，方块一个都没抹掉。
    """
    rgb = im.convert("RGB")
    w, h = rgb.size
    px = rgb.load()
    cnt = {}
    for y in range(h):
        for x in range(w):
            c = px[x, y]
            cnt[c] = cnt.get(c, 0) + 1
    total = w * h
    bases = [c for c, n in cnt.items() if n / total >= min_share]
    if not bases:
        bases = [max(cnt, key=cnt.get)]

    def dist(a, b):
        return abs(a[0] - b[0]) + abs(a[1] - b[1]) + abs(a[2] - b[2])

    for y in range(h):
        for x in range(w):
            c = px[x, y]
            best = min(bases, key=lambda b: dist(c, b))
            if c != best and dist(c, best) <= tol:
                px[x, y] = best
    out = rgb
    if im.mode == "RGBA":
        out = rgb.convert("RGBA")
        out.putalpha(im.getchannel("A"))
    return out


def add_grain(im: Image.Image, amp: int = 7, seed: int = 0,
              cell: int = 2) -> Image.Image:
    """给地砖加细颗粒。

    抹平方块之后整片地面变成一块塑料纯色，比有方块时更糟——
    方块至少还是"信息"，纯色就是"没做完"。补细节有两种办法，
    实测只有颗粒可用：

    - **草叶笔触**：在 128 格内画十几条草叶，单格看好，铺成 4×3 后
      每格草叶位置完全一样，重复感一眼就看出来（试过 12 条 / 24 条细叶，
      全都如此）。地砖是平铺的，格内有结构就必然被看穿。
    - **细颗粒**：随机明度扰动配上逐张不同的种子，平铺后察觉不到重复，
      但能把纯色打散成"有质感的表面"。

    cell=2 是体积和观感的折中：逐像素随机 (cell=1) 时 PNG 完全压不动，
    24 张地砖从 44 KB 涨到 1.2 MB（单文件版直接翻倍）；
    改成 2×2 同色块后相邻像素有相关性，压缩率回来，视觉上 2px 的
    颗粒在 128 格地砖上依然细到看不出一格一格的。
    """
    rgb = im.convert("RGB")
    w, h = rgb.size
    px = rgb.load()
    rnd = random.Random(seed * 7919 + 13)
    lw, lh = (w + cell - 1) // cell, (h + cell - 1) // cell
    noise = [[rnd.randint(-amp, amp) for _ in range(lw)] for _ in range(lh)]
    for y in range(h):
        row = noise[y // cell]
        for x in range(w):
            r, g, b = px[x, y]
            k = row[x // cell]
            px[x, y] = (min(255, max(0, r + k)),
                        min(255, max(0, g + k)),
                        min(255, max(0, b + k)))
    out = rgb
    if im.mode == "RGBA":
        out = rgb.convert("RGBA")
        out.putalpha(im.getchannel("A"))
    return out


def tone_tile(im: Image.Image, sat: float = TILE_SAT,
              dark: float = TILE_DARK) -> Image.Image:
    """地砖降饱和 + 压暗。色相不动。

    降饱和用 ImageEnhance.Color 而不是转 HSL 再转回来：
    后者在 8bit 下反复取整会让大片纯色出现色带。

    压暗必须单独做：灰度化保持亮度，所以 enhance(Color) 之后
    平均亮度几乎不变（实测 126 -> 125），跟角色 still 差 20 档。
    """
    if sat >= 0.999 and dark >= 0.999:
        return im
    alpha = im.getchannel("A") if im.mode == "RGBA" else None
    rgb = im.convert("RGB")
    rgb = ImageEnhance.Color(rgb).enhance(sat)
    if dark < 0.999:
        px = rgb.load()
        for y in range(rgb.height):
            for x in range(rgb.width):
                r, g, b = px[x, y]
                px[x, y] = (int(r * dark), int(g * dark), int(b * dark))
    if alpha is not None:
        rgb = rgb.convert("RGBA")
        rgb.putalpha(alpha)
    return rgb


def stat(im: Image.Image):
    """报告色块种类数与平均亮度，用来验证"细节密度差"是否缩小。"""
    px = [p for p in im.convert("RGBA").getdata() if p[3] > 40]
    if not px:
        return 0, 0.0
    kinds = len({(p[0] // 12, p[1] // 12, p[2] // 12) for p in px})
    lum = sum(0.3 * p[0] + 0.6 * p[1] + 0.1 * p[2] for p in px) / len(px)
    return kinds, lum


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只报告，不写文件")
    ap.add_argument("--sat", type=float, default=TILE_SAT, help="地砖饱和度系数")
    ap.add_argument("--dark", type=float, default=TILE_DARK, help="地砖亮度系数")
    ap.add_argument("--grain", type=int, default=GRAIN_AMP, help="地砖颗粒幅度（0=不加）")
    ap.add_argument("--outline", type=int, default=OUTLINE_PX,
                    help="装饰物描边宽度，0=不加描边（默认 %d）" % OUTLINE_PX)
    args = ap.parse_args()

    files = sorted(ASSETS.glob("sc_*.png"))
    if not files:
        print("没找到 game/assets/sc_*.png，先跑 tools/build_scene.py")
        return 1

    n_deco = n_tile = n_skip = 0
    print(f"{'文件':26} {'处理前':>16}   {'处理后':>16}")
    for idx, f in enumerate(files):
        name = f.stem
        im = Image.open(f).convert("RGBA")
        # 幂等保护：描边是「外扩」，重复跑会把轮廓一圈圈描粗。
        # 打过的图带 styled 标记，直接跳过（要重做先跑 build_scene.py）
        styled = "styled" in Image.open(f).info
        k0, l0 = stat(im)
        if is_deco(name):
            if styled:
                n_skip += 1
                continue
            out = outline_deco(im, args.outline) if args.outline > 0 else im
            n_deco += 1
        elif is_tile(name):
            if styled:
                n_skip += 1
                continue
            # 顺序：先抹平方块（按原始主色判断），再统一降饱和压暗
            out = flatten_tile(im, *FLATTEN_PARAMS.get(
                "road" if name.startswith("sc_road_") else "default",
                FLATTEN_PARAMS["default"])) if name.startswith(FLATTEN_PREFIX) else im
            out = tone_tile(out, args.sat, args.dark)
            out = add_grain(out, args.grain, idx)
            n_tile += 1
        else:
            continue
        k1, l1 = stat(out)
        print(f"{name:26} {k0:5}色 {l0:6.0f}亮   ->  {k1:5}色 {l1:6.0f}亮"
              f"   {'(写盘)' if not args.check else ''}")
        if not args.check:
            meta = PngInfo()
            meta.add_text("styled", "1")
            out.save(f, pnginfo=meta)

    print(f"\n装饰物 {n_deco} 张加描边（{args.outline}px {OUTLINE_COLOR}）"
          f"，地砖 {n_tile} 张降饱和 ×{args.sat} / 压暗 ×{args.dark}")
    if n_skip:
        print(f"已处理过、跳过 {n_skip} 张（要重做先跑 build_scene.py 还原原始素材）")
    if args.check:
        print("--check 模式：未写盘")
    return 0


if __name__ == "__main__":
    sys.exit(main())
