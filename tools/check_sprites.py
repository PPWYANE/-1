# -*- coding: utf-8 -*-
"""抠图素材自动体检（纯文字报告，不生成图片）。

检查两类历史问题：
  1. 孤立碎块 —— 等分切帧时相邻帧越界切进来的鞋尖等（曾出现在 hero_side_2/4）
  2. 近白残留 —— 被角色围死、边缘泛洪进不去的白底（曾出现在史莱姆两腿之间）

理想结果：每张 blocks=1，且"孤立块"列为空。
近白像素（white）不是错误——白裙、白袜、猫娘白爪套本来就近白，只作参考。

用法： python tools/check_sprites.py
"""
import os
import sys

from PIL import Image

SRC = r"E:\workbuddy\game\assets"

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

NBR = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))


def comps(img):
    w, h = img.size
    px = img.load()
    seen = bytearray(w * h)
    res = []
    for y in range(h):
        for x in range(w):
            if seen[y * w + x] or px[x, y][3] == 0:
                continue
            st = [(x, y)]
            seen[y * w + x] = 1
            comp = []
            while st:
                cx, cy = st.pop()
                comp.append((cx, cy))
                for dx, dy in NBR:
                    nx, ny = cx + dx, cy + dy
                    if 0 <= nx < w and 0 <= ny < h and not seen[ny * w + nx] and px[nx, ny][3] > 0:
                        seen[ny * w + nx] = 1
                        st.append((nx, ny))
            res.append(comp)
    return res


def main():
    files = sorted(f for f in os.listdir(SRC) if f.endswith(".png"))
    bad = 0
    print("%-24s %6s %6s %6s %s" % ("file", "px", "blocks", "white", "孤立块(>=30px)"))
    for f in files:
        im = Image.open(os.path.join(SRC, f)).convert("RGBA")
        w, h = im.size
        px = im.load()
        cs = sorted(comps(im), key=len, reverse=True)
        total = sum(len(c) for c in cs)
        white = 0
        for y in range(h):
            for x in range(w):
                r, g, b, a = px[x, y]
                if a > 0 and r >= 235 and g >= 235 and b >= 235:
                    white += 1
        others = []
        for c in cs[1:]:
            if len(c) < 30:
                continue
            xs = [p[0] for p in c]
            ys = [p[1] for p in c]
            edge = min(xs) <= 3 or min(ys) <= 3 or max(xs) >= w - 4 or max(ys) >= h - 4
            others.append("%dpx@(%d,%d)-(%d,%d)%s" % (len(c), min(xs), min(ys), max(xs), max(ys),
                                                      " EDGE" if edge else ""))
        flag = ""
        if others:
            flag = "  <== 有孤立碎块"
            bad += 1
        elif len(cs) > 1:
            flag = "  (仅剩 <30px 的极小碎点)"
        print("%-24s %6d %6d %6d %s%s" % (f, total, len(cs), white, " | ".join(others) or "-", flag))

    print("\n共 %d 张，%s" % (len(files), "全部干净" if bad == 0 else "%d 张需处理" % bad))
    return 0 if bad == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
