# -*- coding: utf-8 -*-
"""基于用户手工精修的红龙娘单帧，保肤色精准换色同步生成洁净的蓝龙娘：
- pet_dragon_idle_blink.png（基于最新精修 pet_dragon_idle_0.png）
- pet_dragon_blue_idle_0..7.png & pet_dragon_blue_idle_blink.png
- enemy_dragon_blue_0..15.png（16帧，清理旧 16..20 帧）
- pet_dragon_blue_breath_0..3.png（对齐同一头部坐标的冰蓝龙息叠加层）
"""
import colorsys
import os
import sys
from PIL import Image, ImageDraw

ROOT = r"E:\workbuddy"
ASSETS = os.path.join(ROOT, "game", "assets")

sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_dragon_orig_anims as bda

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def recolor_red_to_blue(img):
    """保肤色、保深黑线稿，将红龙娘的绯红/珊瑚红像素精准转为蓝龙娘的宝石蓝+青蓝龙翼。"""
    out = img.copy().convert("RGBA")
    w, h = out.size
    px = out.load()
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            rf, gf, bf = r / 255.0, g / 255.0, b / 255.0
            hh, ss, vv = colorsys.rgb_to_hsv(rf, gf, bf)
            h_deg = hh * 360.0

            # 保护皮肤与腮红：高亮低饱和暖米白/浅桃红（v > 0.66 且 s < 0.34）
            if vv > 0.66 and ss < 0.34:
                continue
            # 保护纯中性深灰/纯黑描边
            if ss < 0.14 or vv < 0.12:
                continue

            # 判断是否为红色系像素（红发、红衣、红翼、红尾、红瞳、红靴）
            is_red = (h_deg <= 26.0 or h_deg >= 325.0)
            if not is_red:
                continue

            # 翅膀膜特征：位于角色左侧（x < 56, y in 42..86）且亮度中等偏高、呈珊瑚红 -> 转标志性青蓝龙翼
            if x < 55 and 40 <= y <= 88 and vv > 0.42:
                new_h = 188.0 / 360.0
                new_s = min(1.0, ss * 1.12)
                new_v = min(1.0, vv * 1.02)
            else:
                # 头发、靴子、尾巴、角高光、瞳孔 -> 宝石冰蓝（hue ~ 208°）
                new_h = 208.0 / 360.0
                new_s = min(1.0, ss * 1.05)
                new_v = vv

            nr, ng, nb = colorsys.hsv_to_rgb(new_h, new_s, new_v)
            px[x, y] = (int(round(nr * 255)), int(round(ng * 255)), int(round(nb * 255)), a)
    return out


def main():
    # 1) 基于用户精修后的 pet_dragon_idle_0.png 重生成红龙娘眨眼帧
    red_idle_0 = Image.open(os.path.join(ASSETS, "pet_dragon_idle_0.png")).convert("RGBA")
    red_blink = bda.paint_eye_expression(red_idle_0, is_blue=False, dx=0, dy=0, mode="closed", mouth_open=0)
    red_blink.save(os.path.join(ASSETS, "pet_dragon_idle_blink.png"))

    # 2) 红龙娘待机 8 帧 + 眨眼帧 -> 精准换色生成蓝龙娘待机 8 帧 + 眨眼帧
    blue_idles = []
    for i in range(8):
        im = Image.open(os.path.join(ASSETS, f"pet_dragon_idle_{i}.png")).convert("RGBA")
        bim = recolor_red_to_blue(im)
        bim.save(os.path.join(ASSETS, f"pet_dragon_blue_idle_{i}.png"))
        blue_idles.append(bim)
    blue_blink = recolor_red_to_blue(red_blink)
    blue_blink.save(os.path.join(ASSETS, "pet_dragon_blue_idle_blink.png"))

    # 3) 红龙娘精修行走 16 帧 -> 精准换色生成蓝龙娘行走 16 帧（删除旧的 16..20 帧）
    blue_walks = []
    for i in range(16):
        im = Image.open(os.path.join(ASSETS, f"enemy_dragon_red_{i}.png")).convert("RGBA")
        bim = recolor_red_to_blue(im)
        bim.save(os.path.join(ASSETS, f"enemy_dragon_blue_{i}.png"))
        blue_walks.append(bim)
    for old_i in range(16, 25):
        p = os.path.join(ASSETS, f"enemy_dragon_blue_{old_i}.png")
        if os.path.exists(p):
            os.remove(p)

    # 4) 蓝龙娘透明吐冰息叠加层（现在与红龙娘完全同头部坐标：ex0=73, ey0=38, mouth=(85,51)）
    blue_breaths = []
    for ph in range(4):
        ov = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        ex0, ey0 = 73, 38
        skin_light = (247, 235, 224, 255)
        blush = (236, 200, 194, 255)
        line_dark = (26, 22, 34, 255)
        d.rectangle([ex0 + 1, ey0 + 1, ex0 + 7, ey0 + 6], fill=skin_light)
        d.line([(ex0 + 1, ey0 + 7), (ex0 + 6, ey0 + 7)], fill=blush)
        if ph in (1, 2):
            d.line([(ex0, ey0 + 2), (ex0 + 4, ey0 + 4), (ex0 + 7, ey0 + 4)], fill=line_dark, width=2)
            d.line([(ex0 + 1, ey0 + 6), (ex0 + 5, ey0 + 5)], fill=line_dark, width=1)
        else:
            d.line([(ex0, ey0 + 4), (ex0 + 3, ey0 + 5), (ex0 + 6, ey0 + 5), (ex0 + 7, ey0 + 4)], fill=line_dark, width=2)
        mx0, my0 = 80, 49
        if ph in (0, 3):
            d.ellipse([mx0 + 1, my0 + 1, mx0 + 4, my0 + 4], fill=(212, 86, 98, 255), outline=line_dark)
        else:
            d.ellipse([mx0, my0, mx0 + 5, my0 + 5], fill=(175, 68, 92, 255), outline=line_dark)
            d.rectangle([mx0 + 2, my0 + 1, mx0 + 4, my0 + 3], fill=(125, 232, 255, 255))
        ov = bda.draw_cel_breath(ov, ph, mouth_x=85, mouth_y=51, is_blue=True)
        ov.save(os.path.join(ASSETS, f"pet_dragon_blue_breath_{ph}.png"))
        blue_breaths.append(ov)
        # 同步保存站立吐冰息 atk 帧供预览
        atk = blue_idles[0].copy()
        atk.alpha_composite(ov)
        atk.save(os.path.join(ASSETS, f"pet_dragon_blue_atk_{ph}.png"))

    # 5) 输出草地验收对比图（上排蓝龙待机4帧，中排蓝龙行走4帧，下排蓝龙吐冰息4帧）
    prev = Image.new("RGBA", (4 * 134 + 6, 3 * 134 + 6), (36, 92, 58, 255))
    rows = [
        [blue_idles[0], blue_idles[2], blue_idles[4], blue_idles[6]],
        [blue_walks[0], blue_walks[4], blue_walks[8], blue_walks[12]],
        [Image.alpha_composite(blue_idles[0], b) for b in blue_breaths],
    ]
    for r, arr in enumerate(rows):
        for c, im in enumerate(arr):
            prev.alpha_composite(im, (6 + c * 134, 6 + r * 134))
    out_prev = os.path.join(ROOT, "_tmp", "blue_recolor_check.png")
    prev.save(out_prev)
    print(f"蓝龙娘精准换色完成！验收图：{out_prev}")


if __name__ == "__main__":
    main()
