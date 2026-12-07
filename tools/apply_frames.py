# -*- coding: utf-8 -*-
"""把「可修帧」目录里改好的单帧，覆盖回游戏。

和 export_frames.py 配对用：
    python tools/export_frames.py    # 导出可修帧
    （用 PS / 画图 改 素材/怪物素材/可修帧/<族>/*.png）
    python tools/apply_frames.py     # 覆盖回 game/assets，并同步帧数
    python tools/build_single.py     # 重新打包成单文件 HTML

规则（都是刻意的）：
  · 只认 128×128 —— 尺寸变了就说明在 PS 里动了画布/裁过图，
    贴回游戏会整体错位（所有帧共用同一套缩放和"底部=脚下"的约定）。直接拒绝，不做"自动缩放"。
  · 文件名顺序 = 播放顺序。删掉一帧就少一帧，不用改别的；帧数变了会自动更新 index.html。
  · 覆盖前先把旧帧整族备份到 game/assets/_备份_<时间>/，改坏了能拿回来。
  · 不碰 GIF、不重跑抠底 —— 你改成什么样，进游戏就是什么样。
"""
import os
import re
import shutil
import sys
import time

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(ROOT, "素材", "怪物素材", "可修帧")
ASSETS = os.path.join(ROOT, "game", "assets")
INDEX = os.path.join(ROOT, "game", "index.html")

# 中文目录名 -> 精灵 key（和 index.html 的 ENEMY_SPR 一致）
SETS = {
    "史莱姆": "slime",
    "猫娘": "catgirl",
    "小恶魔": "devil",
    "蜘蛛娘": "spider",
    "蓝龙娘": "dragon_blue",
    "红龙娘": "dragon_red",
}
CELL = 128


def natural(name):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", name)]


def read_frames(dirpath):
    fs = [f for f in os.listdir(dirpath)
          if f.lower().endswith(".png") and not f.startswith("_")]
    fs.sort(key=natural)
    return fs


def update_frames_by(html, key, count, default_count):
    """把 FRAMES_BY 里 key 的帧数改成 count；等于默认值时把这一项删掉。"""
    m = re.search(r"(FRAMES_BY:\s*\{)([^}]*)(\})", html)
    if not m:
        return html, "找不到 FRAMES_BY，未改动帧数"
    body = m.group(2)
    items = {}
    for km in re.finditer(r"([A-Za-z_][\w]*)\s*:\s*(\d+)", body):
        items[km.group(1)] = int(km.group(2))
    if count == default_count:
        items.pop(key, None)
    else:
        items[key] = count
    new_body = (" " + ", ".join("%s: %d" % (k, v) for k, v in items.items()) + " ") if items else ""
    html = html[:m.start(2)] + new_body + html[m.end(2):]
    return html, "FRAMES_BY 已更新：%s" % (new_body.strip() or "（空，全部用默认值）")


def main():
    if not os.path.isdir(SRC_DIR):
        print("找不到 %s，先跑 python tools/export_frames.py" % SRC_DIR)
        return 1
    stamp = time.strftime("%Y%m%d-%H%M%S")
    bak = os.path.join(ASSETS, "_备份_%s" % stamp)

    html = open(INDEX, encoding="utf-8").read()
    default_m = re.search(r"FRAMES:\s*(\d+)", html)
    default_count = int(default_m.group(1)) if default_m else 9
    html_changed = False

    plan, problems = [], []
    for cn, key in SETS.items():
        d = os.path.join(SRC_DIR, cn)
        if not os.path.isdir(d):
            continue
        files = read_frames(d)
        if not files:
            continue
        bad = []
        for f in files:
            p = os.path.join(d, f)
            with Image.open(p) as im:
                if im.size != (CELL, CELL):
                    bad.append("%s 是 %dx%d" % (f, im.size[0], im.size[1]))
        if bad:
            problems.append("%s：%s" % (cn, "；".join(bad)))
            continue
        plan.append((cn, key, d, files))

    if problems:
        print("以下帧尺寸不是 %dx%d，已整族跳过（尺寸不一致会让角色在游戏里错位）：" % (CELL, CELL))
        for p in problems:
            print("  ✗ " + p)
        print("\n在 PS 里请保持画布 128×128，只改内容，不要裁边、不要缩放整张图。")
        if not plan:
            return 1

    if not plan:
        print("没有可用的帧。")
        return 1

    os.makedirs(bak, exist_ok=True)
    for cn, key, d, files in plan:
        old = sorted((f for f in os.listdir(ASSETS)
                      if f.startswith("enemy_%s_" % key) and f.endswith(".png")), key=natural)
        for f in old:
            shutil.copy2(os.path.join(ASSETS, f), os.path.join(bak, f))
        for f in old:
            os.remove(os.path.join(ASSETS, f))
        for i, f in enumerate(files):
            shutil.copyfile(os.path.join(d, f), os.path.join(ASSETS, "enemy_%s_%d.png" % (key, i)))
        note = ""
        if len(files) != len(old):
            html, note = update_frames_by(html, key, len(files), default_count)
            html_changed = True
        print("%-8s %2d 帧 -> game/assets（原 %d 帧）%s" % (cn, len(files), len(old), note))

    if html_changed:
        open(INDEX, "w", encoding="utf-8", newline="").write(html)

    print("\n旧帧备份：%s" % os.path.relpath(bak, ROOT))
    print("下一步：python tools/build_single.py   （生成 dist/幸存者原型.html）")
    print("如果要出 exe：python tools/build_exe.py --zip")
    return 0


if __name__ == "__main__":
    sys.exit(main())
