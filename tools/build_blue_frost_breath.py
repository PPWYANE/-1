# -*- coding: utf-8 -*-
"""为蓝龙娘制作完全区别于红龙娘喷火的专属「呼出寒气」4 帧透明叠加层（pet_dragon_blue_breath_0..3.png）
以及对应的站立呼出寒气预览帧（pet_dragon_blue_atk_0..3.png）：
- 表情：从容轻闭眼 + 小巧吹气圆嘴（o），而非红龙的狰狞用力喷火
- 视觉：柔和翻涌的冰雾寒气云团 + 晶莹剔透的四芒冰晶雪花 + 飘散寒霜粒子
"""
import math
import os
import sys
from PIL import Image, ImageDraw, ImageFilter

ROOT = r"E:\workbuddy"
ASSETS = os.path.join(ROOT, "game", "assets")
W = H = 128
FILL = (0, 0, 0, 0)

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def draw_ice_star(d, cx, cy, r, col_fill, col_out):
    """画一颗精致的小四芒冰晶星。"""
    pts = [
        (cx, cy - r), (cx + r * 0.35, cy - r * 0.35),
        (cx + r, cy), (cx + r * 0.35, cy + r * 0.35),
        (cx, cy + r), (cx - r * 0.35, cy + r * 0.35),
        (cx - r, cy), (cx - r * 0.35, cy - r * 0.35),
    ]
    d.polygon(pts, fill=col_fill, outline=col_out)


def make_frost_exhale_overlay(phase):
    ov = Image.new("RGBA", (W, H), FILL)
    d = ImageDraw.Draw(ov)

    # 1) 脸部：温柔微闭眼 + 吹出寒气的小圆嘴（对齐精修换色后的蓝龙娘头部坐标 ex0=73, ey0=38）
    ex0, ey0 = 73, 38
    skin_light = (247, 235, 224, 255)
    blush = (232, 206, 214, 255)
    line_dark = (24, 24, 42, 255)

    d.rectangle([ex0 + 1, ey0 + 1, ex0 + 7, ey0 + 6], fill=skin_light)
    d.line([(ex0 + 1, ey0 + 7), (ex0 + 6, ey0 + 7)], fill=blush)
    # 从容轻闭眼弧线
    d.line([(ex0, ey0 + 4), (ex0 + 3, ey0 + 5), (ex0 + 6, ey0 + 5), (ex0 + 7, ey0 + 4)], fill=line_dark, width=2)

    # 吹气小圆嘴
    mx, my = 81, 50
    if phase in (1, 2):
        d.ellipse([mx, my, mx + 4, my + 4], fill=(158, 198, 236, 255), outline=line_dark)
        d.point((mx + 2, my + 2), fill=(240, 252, 255, 255))
    else:
        d.ellipse([mx + 1, my + 1, mx + 4, my + 4], fill=(195, 118, 146, 255), outline=line_dark)

    # 2) 翻涌寒气云雾层（先画柔雾，再叠加清脆冰晶雪花，与红龙的锯齿烈焰完全不同！）
    mist_raw = Image.new("RGBA", (W, H), FILL)
    md = ImageDraw.Draw(mist_raw)
    crisp = Image.new("RGBA", (W, H), FILL)
    cd = ImageDraw.Draw(crisp)

    ox, oy = 85, 52
    c_mist_deep = (125, 211, 252, 165)
    c_mist_mid  = (186, 230, 253, 190)
    c_mist_core = (240, 249, 255, 215)
    c_star_fill = (240, 252, 255, 245)
    c_star_out  = (14, 116, 178, 220)

    if phase == 0:
        # 刚呼出的一小团冰冷白气
        for bx, by, rx, ry, col in (
            (ox + 4, oy, 4, 3, c_mist_core),
            (ox + 9, oy - 1, 5, 4, c_mist_mid),
            (ox + 12, oy + 2, 4, 3, c_mist_deep),
        ):
            md.ellipse([bx - rx, by - ry, bx + rx, by + ry], fill=col)
        draw_ice_star(cd, ox + 11, oy - 4, 3.0, c_star_fill, c_star_out)

    elif phase == 1:
        # 翻涌扩大的扇形寒气云团 + 冰晶飘出
        puffs = [
            (ox + 4,  oy,      5, 4, c_mist_core),
            (ox + 11, oy - 3,  8, 6, c_mist_mid),
            (ox + 13, oy + 3,  7, 6, c_mist_mid),
            (ox + 21, oy - 5, 10, 7, c_mist_deep),
            (ox + 22, oy + 4,  9, 7, c_mist_deep),
            (ox + 27, oy - 1,  8, 6, c_mist_mid),
        ]
        for bx, by, rx, ry, col in puffs:
            md.ellipse([bx - rx, by - ry, bx + rx, by + ry], fill=col)
        draw_ice_star(cd, ox + 17, oy - 7, 3.5, c_star_fill, c_star_out)
        draw_ice_star(cd, ox + 28, oy + 1, 4.0, c_star_fill, c_star_out)
        draw_ice_star(cd, ox + 20, oy + 8, 2.8, c_star_fill, c_star_out)

    elif phase == 2:
        # 饱满弥漫的寒霜气雾 + 晶莹冰晶群
        puffs = [
            (ox + 5,  oy,      6,  4, c_mist_core),
            (ox + 13, oy - 4,  9,  7, c_mist_mid),
            (ox + 14, oy + 4,  9,  7, c_mist_mid),
            (ox + 24, oy - 7, 12,  8, c_mist_deep),
            (ox + 25, oy + 6, 11,  8, c_mist_deep),
            (ox + 33, oy - 2, 11,  9, c_mist_mid),
            (ox + 35, oy + 4,  9,  7, c_mist_deep),
        ]
        for bx, by, rx, ry, col in puffs:
            md.ellipse([bx - rx, by - ry, bx + rx, by + ry], fill=col)
        for sx, sy, sr in ((ox + 16, oy - 9, 3.2), (ox + 27, oy - 11, 4.0),
                           (ox + 36, oy - 3, 4.4), (ox + 31, oy + 9, 3.5), (ox + 21, oy + 3, 3.0)):
            if sx + sr < W - 1:
                draw_ice_star(cd, sx, sy, sr, c_star_fill, c_star_out)

    else:
        # 寒气徐徐散开 + 余留飘雪
        puffs = [
            (ox + 14, oy - 3,  7, 5, (186, 230, 253, 125)),
            (ox + 24, oy - 6,  9, 6, (125, 211, 252, 105)),
            (ox + 27, oy + 5,  8, 6, (125, 211, 252, 100)),
            (ox + 34, oy,      7, 5, (186, 230, 253, 95)),
        ]
        for bx, by, rx, ry, col in puffs:
            md.ellipse([bx - rx, by - ry, bx + rx, by + ry], fill=col)
        for sx, sy, sr in ((ox + 20, oy - 8, 2.8), (ox + 33, oy - 4, 3.2), (ox + 28, oy + 7, 2.6)):
            draw_ice_star(cd, sx, sy, sr, c_star_fill, c_star_out)

    mist_soft = mist_raw.filter(ImageFilter.GaussianBlur(radius=2.0))
    ov.alpha_composite(mist_soft)
    ov.alpha_composite(crisp)
    return ov


def main():
    base_idle = Image.open(os.path.join(ASSETS, "pet_dragon_blue_idle_0.png")).convert("RGBA")
    for ph in range(4):
        ov = make_frost_exhale_overlay(ph)
        ov.save(os.path.join(ASSETS, f"pet_dragon_blue_breath_{ph}.png"))
        atk = base_idle.copy()
        atk.alpha_composite(ov)
        atk.save(os.path.join(ASSETS, f"pet_dragon_blue_atk_{ph}.png"))
    print("蓝龙娘专属「呼出寒气」4帧生成完毕！")


if __name__ == "__main__":
    main()
