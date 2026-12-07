# -*- coding: utf-8 -*-
"""将用户在 E:\workbuddy\动画验收\ 中手工抠图精修后的单帧无损回写到 E:\workbuddy\game\assets\。
支持修图软件自动裁切透明边后的非 128x128 图：绝不拉伸变形，1:1 原像素脚底对齐 + 头部重心对齐放回 128x128 画布！
"""
import json
import os
import sys
from PIL import Image

ROOT = r"E:\workbuddy"
ASSETS = os.path.join(ROOT, "game", "assets")
REVIEW_DIR = os.path.join(ROOT, "动画验收")
OUT_SIZE = 128

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def normalize_to_128(im, head_ratio=0.38):
    """若尺寸不是 128x128（如修图软件自动裁去透明边），绝不拉伸变形：
    - 若超出 128，等比缩放至内接 128；
    - 1:1 放回 128x128 透明画布，脚底贴 y=127，水平按头部重心对齐到 x=64。
    """
    im = im.convert("RGBA")
    w, h = im.size
    if (w, h) == (OUT_SIZE, OUT_SIZE):
        return im
    if w > OUT_SIZE or h > OUT_SIZE:
        sc = min(OUT_SIZE / float(w), OUT_SIZE / float(h))
        im = im.resize((max(1, round(w * sc)), max(1, round(h * sc))), Image.LANCZOS)
        w, h = im.size

    # 计算头部重心 x（取上方 head_ratio 区域的 alpha 加权质心，防止龙翼/尾巴把人物拉偏）
    y_end = max(1, int(h * head_ratio))
    sub = im.getchannel("A").crop((0, 0, w, y_end))
    apx = sub.load()
    wsum = xsum = 0
    for yy in range(sub.height):
        for xx in range(sub.width):
            al = apx[xx, yy]
            if al > 60:
                wsum += al
                xsum += xx * al
    head_cx = (xsum / wsum) if wsum > 0 else w * 0.5

    ox = int(round(OUT_SIZE * 0.5 - head_cx))
    # 确保角色主体不越出画布左右边界
    ox = max(0, min(OUT_SIZE - w, ox))
    oy = max(0, OUT_SIZE - h - 1)

    canvas = Image.new("RGBA", (OUT_SIZE, OUT_SIZE), (0, 0, 0, 0))
    canvas.paste(im, (ox, oy), im)
    return canvas


def main():
    mf_path = os.path.join(REVIEW_DIR, "_manifest.json")
    if not os.path.exists(mf_path):
        print("找不到 _manifest.json，请先运行 export_review_frames.py")
        sys.exit(1)
    with open(mf_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    updated = 0
    unchanged = 0
    for rel_path, asset_name in manifest.items():
        src = os.path.join(REVIEW_DIR, *rel_path.split("/"))
        dst = os.path.join(ASSETS, asset_name)
        if not os.path.exists(src):
            print(f"  [跳过] 找不到 {rel_path}")
            continue
        raw = Image.open(src).convert("RGBA")
        hr = 0.34 if "dragon" in asset_name else 0.50
        im = normalize_to_128(raw, head_ratio=hr)
        same = False
        if os.path.exists(dst):
            old = Image.open(dst).convert("RGBA")
            if old.size == im.size and old.tobytes() == im.tobytes():
                same = True
        if same:
            unchanged += 1
        else:
            im.save(dst)
            updated += 1
            extra = f" (原 {raw.size[0]}x{raw.size[1]} 无损居中补边)" if raw.size != (128, 128) else ""
            print(f"  [已回写] {rel_path} -> game/assets/{asset_name}{extra}")

    print(f"\n回写完成：共更新 {updated} 帧，未改动 {unchanged} 帧。")


if __name__ == "__main__":
    main()
