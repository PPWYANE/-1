# -*- coding: utf-8 -*-
"""将用户在 E:\workbuddy\动画验收\ 中手工抠图精修后的单帧无损回写到 E:\workbuddy\game\assets\。"""
import json
import os
import sys
from PIL import Image

ROOT = r"E:\workbuddy"
ASSETS = os.path.join(ROOT, "game", "assets")
REVIEW_DIR = os.path.join(ROOT, "动画验收")

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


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
        im = Image.open(src).convert("RGBA")
        if im.size != (128, 128):
            im = im.resize((128, 128), Image.LANCZOS)
        # 检查是否与当前素材像素不同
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
            print(f"  [已回写] {rel_path} -> game/assets/{asset_name}")

    print(f"\n回写完成：共更新 {updated} 帧，未改动 {unchanged} 帧。")


if __name__ == "__main__":
    main()
