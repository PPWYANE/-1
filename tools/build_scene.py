# -*- coding: utf-8 -*-
"""
把 素材/场景/元素/ 里下载回来的地图素材，整理成 game/assets/sc_*.png。

分类规则（按文件名显式映射，不猜）
--------------------------------
1) tile（地砖）：RGB 无透明通道，四边铺满整格 -> 原样复制，只改英文名
   草地 / 泥土地面 / 草地带木桩 / 草地带树 / 路
2) deco（装饰物）：RGBA 带透明通道 -> 用 alpha bbox 裁掉多余透明边，
   只保留实测内容区。运行时统一按「底边中点」对齐世界坐标，
   所以所有 deco 都天然脚底对齐，不需要额外锚点表。

为什么要裁 bbox
--------------
原图 128x128 里物体只占中间一小块（比如树只占 38x92）。
不裁的话每张图都要记一个各自的锚点偏移，容易错；
裁掉后运行时统一 `drawImage(img, x - w/2, y - h)`，脚底自动贴地。

用法
----
    python tools/build_scene.py            # 生成/覆盖 assets/sc_*.png
    python tools/build_scene.py --check    # 只报告，不写文件

产物
----
    game/assets/sc_*.png   共 N 张，命名与 index.html 里的 SCENE 常量一一对应
"""
import argparse
import sys
from pathlib import Path

from PIL import Image

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "素材" / "场景" / "元素"
OUT = ROOT / "game" / "assets"

# ---- tile：RGB、整格铺满的地砖 ----
TILES = {
    "草地 (1).png": "sc_grass_0",
    "草地 (2).png": "sc_grass_1",
    "泥土地面 (1).png": "sc_soil_light_0",
    "泥土地面 (2).png": "sc_soil_light_1",
    "泥土地面 (3).png": "sc_soil_dark_0",
    "泥土地面 (4).png": "sc_soil_dark_1",
    "草地带木桩 (1).png": "sc_gr_pebble_0",
    "草地带木桩 (2).png": "sc_gr_pebble_1",
    "草地带树 (1).png": "sc_gr_tree_0",
    "草地带树 (2).png": "sc_gr_tree_1",
    "草地带树 (3).png": "sc_gr_tree_2",
    "草地带树 (4).png": "sc_gr_tree_3",
    "草地带树 (5).png": "sc_gr_tree_4",
    "草地带树 (6).png": "sc_gr_tree_5",
    "路 (1).png": "sc_road_0",
    "路 (2).png": "sc_road_1",
    "路 (3).png": "sc_road_2",
    "路 (4).png": "sc_road_3",
    "路 (5).png": "sc_road_4",
    "路 (6).png": "sc_road_5",
    "路 (7).png": "sc_road_6",
    "路 (8).png": "sc_road_7",
    "路 (9).png": "sc_road_8",
    "路 (10).png": "sc_road_9",
}

# ---- deco：RGBA、需要裁 bbox 并脚底对齐的装饰物 ----
DECOS = {
    "树 (1).png": "sc_tree_0",
    "树 (2).png": "sc_tree_1",
    "树 (3).png": "sc_tree_2",
    "石头 (1).png": "sc_rock_0",
    "石头 (2).png": "sc_rock_1",
    "石头 (3).png": "sc_rock_2",
    "石头 (4).png": "sc_rock_3",
    "石碑.png": "sc_stele",
    "木头.png": "sc_log",
    "草丛 (1).png": "sc_bush_0",
    "草丛 (2).png": "sc_bush_1",
    # 之前 AI 生成的草本元素，64x64 已抠白，当零散小草簇用
    "grass_0.png": "sc_tuft_0",
    "grass_1.png": "sc_tuft_1",
    "grass_2.png": "sc_tuft_2",
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只报告，不写文件")
    args = ap.parse_args()

    if not SRC.is_dir():
        print("[失败] 找不到素材目录 %s" % SRC)
        return 1
    OUT.mkdir(parents=True, exist_ok=True)

    missing = [f for f in list(TILES) + list(DECOS) if not (SRC / f).is_file()]
    if missing:
        print("[失败] 素材缺失：%s" % ", ".join(missing))
        return 1

    print("== tile（原样复制） ==")
    tile_bytes = 0
    for src_name, dst_name in TILES.items():
        im = Image.open(SRC / src_name)
        if im.mode != "RGB":
            print("  [警告] %s 不是 RGB（%s），仍当地砖处理" % (src_name, im.mode))
        if im.size != (128, 128):
            print("  [警告] %s 尺寸 %s 不是 128x128" % (src_name, im.size))
        if not args.check:
            im.save(OUT / (dst_name + ".png"), optimize=True)
        tile_bytes += (OUT / (dst_name + ".png")).stat().st_size if not args.check else 0
        print("  %-22s -> %-16s %s" % (src_name, dst_name + ".png", im.size))

    print("\n== deco（裁 bbox + 脚底对齐） ==")
    deco_bytes = 0
    rows = []
    for src_name, dst_name in DECOS.items():
        im = Image.open(SRC / src_name).convert("RGBA")
        full = im.size
        bbox = im.getchannel("A").getbbox()
        if bbox is None:
            print("  [失败] %s 全透明，没有内容" % src_name)
            return 1
        cut = im.crop(bbox)
        if not args.check:
            cut.save(OUT / (dst_name + ".png"), optimize=True)
            deco_bytes += (OUT / (dst_name + ".png")).stat().st_size
        rows.append((src_name, dst_name, full, bbox, cut.size))

    for src_name, dst_name, full, bbox, size in rows:
        l, t, r, b = bbox
        print("  %-14s -> %-12s %-9s bbox=(%3d,%3d,%3d,%3d) 脚底=%3d 内容=%dx%d"
              % (src_name, dst_name + ".png", "%dx%d" % full, l, t, r, b, b, size[0], size[1]))

    if args.check:
        print("\n[检查模式] 未写入任何文件")
        return 0

    print("\n[完成] %d 张 tile + %d 张 deco 已写入 %s"
          % (len(TILES), len(DECOS), OUT))
    print("  地砖总体积 %.1f KB，装饰物总体积 %.1f KB"
          % (tile_bytes / 1024, deco_bytes / 1024))

    # 自检：文件真的落盘了，且尺寸合理
    bad = []
    for name in list(TILES.values()) + list(DECOS.values()):
        p = OUT / (name + ".png")
        if not p.is_file() or p.stat().st_size == 0:
            bad.append(name)
            continue
        w, h = Image.open(p).size
        if w == 0 or h == 0 or w > 200 or h > 200:
            bad.append("%s(%dx%d)" % (name, w, h))
    if bad:
        print("[失败] 产物异常：%s" % ", ".join(bad))
        return 1
    print("  自检通过：%d 张全部落盘且尺寸正常" % (len(TILES) + len(DECOS)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
