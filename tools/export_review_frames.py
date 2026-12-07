# -*- coding: utf-8 -*-
"""导出所有最新动画的单帧到 E:\workbuddy\动画验收\ 供用户逐帧检查与手工精修。
每个子目录包含：
  - 01.png, 02.png, ...（原始 128x128 透明 PNG，可直接用 PS/Aseprite 等软件修改并原地保存）
  - _草地总览.png（深绿草地底色 + 2倍放大 + 帧编号，一眼找出未抠净的白边）
并在根目录生成 _manifest.json，供 apply_review_frames.py 精准无损回写到 game/assets/。
"""
import json
import os
import shutil
import sys
from PIL import Image, ImageDraw

ROOT = r"E:\workbuddy"
ASSETS = os.path.join(ROOT, "game", "assets")
REVIEW_DIR = os.path.join(ROOT, "动画验收")

GROUPS = [
    ("01_红龙娘_待机(8帧)",   "pet_dragon_idle",      8),
    ("02_红龙娘_喷火(4帧)",   "pet_dragon_atk",       4),
    ("03_红龙娘_行走(16帧)",  "enemy_dragon_red",    16),
    ("04_蓝龙娘_待机(8帧)",   "pet_dragon_blue_idle", 8),
    ("05_蓝龙娘_吐冰息(4帧)", "pet_dragon_blue_atk",  4),
    ("06_蓝龙娘_行走(21帧)",  "enemy_dragon_blue",   21),
    ("07_史莱姆_待机(4帧)",   "pet_slime_idle",       4),
    ("08_史莱姆_攻击(4帧)",   "pet_slime_atk",        4),
    ("09_猫娘_待机(4帧)",     "pet_cat_idle",         4),
    ("10_猫娘_攻击(4帧)",     "pet_cat_atk",          4),
    ("11_小恶魔_待机(4帧)",   "pet_devil_idle",       4),
    ("12_小恶魔_攻击(4帧)",   "pet_devil_atk",        4),
    ("13_蜘蛛娘_待机(4帧)",   "pet_spider_idle",      4),
    ("14_蜘蛛娘_攻击(4帧)",   "pet_spider_atk",       4),
    ("15_蜘蛛娘_行走(5帧)",   "enemy_spider",         5),
]

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def make_grass_overview(folder_path, frame_files):
    cols = min(8, len(frame_files))
    rows = (len(frame_files) + cols - 1) // cols
    cell = 160
    pad = 10
    label_h = 20
    canvas = Image.new(
        "RGBA",
        (cols * (cell + pad) + pad, rows * (cell + label_h + pad) + pad),
        (32, 86, 54, 255),
    )
    draw = ImageDraw.Draw(canvas)
    for idx, fn in enumerate(frame_files):
        r, c = divmod(idx, cols)
        ox = pad + c * (cell + pad)
        oy = pad + r * (cell + label_h + pad)
        draw.rectangle((ox, oy, ox + cell - 1, oy + cell - 1), fill=(42, 108, 68, 255), outline=(22, 62, 38, 255))
        im = Image.open(os.path.join(folder_path, fn)).convert("RGBA")
        # 居中显示（128 -> 160 近邻微放大便于肉眼抓白点）
        scaled = im.resize((cell, cell), Image.NEAREST)
        canvas.alpha_composite(scaled, (ox, oy))
        draw.text((ox + 6, oy + cell + 3), fn, fill=(255, 232, 140, 255))
    canvas.save(os.path.join(folder_path, "_草地总览.png"))


def main():
    os.makedirs(REVIEW_DIR, exist_ok=True)
    manifest = {}
    total = 0
    for folder_name, prefix, count in GROUPS:
        sub = os.path.join(REVIEW_DIR, folder_name)
        os.makedirs(sub, exist_ok=True)
        # 清掉旧的单帧避免残余
        for old in os.listdir(sub):
            if old.lower().endswith(".png"):
                os.remove(os.path.join(sub, old))
        files = []
        for i in range(count):
            src_name = f"{prefix}_{i}.png"
            src_path = os.path.join(ASSETS, src_name)
            if not os.path.exists(src_path):
                print(f"  [缺失] {src_path}")
                continue
            dst_name = f"{i + 1:02d}.png"
            dst_path = os.path.join(sub, dst_name)
            shutil.copy2(src_path, dst_path)
            manifest[f"{folder_name}/{dst_name}"] = src_name
            files.append(dst_name)
            total += 1
        if files:
            make_grass_overview(sub, files)
        print(f"  {folder_name:<18} -> {len(files):2d} 帧")

    with open(os.path.join(REVIEW_DIR, "_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    readme = (
        "=== 动画单帧验收与手工抠图说明 ===\n"
        "1. 每个子目录里都有：\n"
        "   - 01.png, 02.png ... ：游戏实际使用的 128x128 透明单帧，可直接打开擦除白边后原地保存。\n"
        "   - _草地总览.png ：深绿草地底色带编号总览图，方便一眼看出哪一帧还有白底残留。\n"
        "2. 请保持单帧文件名（如 01.png）与透明底 PNG 格式不变。\n"
        "3. 全部修完后直接告诉我，我会运行 tools/apply_review_frames.py 把你修好的帧无损导入游戏并重新打包！\n"
    )
    with open(os.path.join(REVIEW_DIR, "使用说明.txt"), "w", encoding="utf-8") as f:
        f.write(readme)

    print(f"\n完成！共导出 {len(GROUPS)} 组、{total} 张单帧到：{REVIEW_DIR}")


if __name__ == "__main__":
    main()
