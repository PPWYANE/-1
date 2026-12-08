# -*- coding: utf-8 -*-
"""
生成灾厄级怪物娘 Boss「血月冥镰·莉莉丝」(enemy_calamity_0..7.png，8帧 128x128 透明 PNG)。
v2 精修：对齐 hero_idle / enemy_devil / enemy_dragon_red 的正宗动漫 Q 版大头微像素五官、
微垂女王眼眸、轻盈刘海层次、舒展双层魔翼扇动、清晰古金血月光环与巨型弯月魔镰。
"""
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "game" / "assets"
TMP = ROOT / "_tmp"

INK = (26, 15, 32, 255)
INK_SOFT = (52, 28, 56, 255)


def cubic_bezier(p0, p1, p2, p3, steps=16):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1.0 - t
        x = (mt**3)*p0[0] + 3*(mt**2)*t*p1[0] + 3*mt*(t**2)*p2[0] + (t**3)*p3[0]
        y = (mt**3)*p0[1] + 3*(mt**2)*t*p1[1] + 3*mt*(t**2)*p2[1] + (t**3)*p3[1]
        pts.append((x, y))
    return pts


def quad_bezier(p0, p1, p2, steps=12):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1.0 - t
        x = (mt**2)*p0[0] + 2*mt*t*p1[0] + (t**2)*p2[0]
        y = (mt**2)*p0[1] + 2*mt*t*p1[1] + (t**2)*p2[1]
        pts.append((x, y))
    return pts


def draw_outlined_poly(d, pts, fill, outline=INK, width=4):
    d.polygon(pts, fill=fill)
    if width > 0 and len(pts) >= 2:
        closed = list(pts) + [pts[0]]
        d.line(closed, fill=outline, width=width, joint="curve")


def draw_wing(d, ox, oy, flip_dir, flap, scale=1.0, back=False):
    """舒展哥特蝠翼，带大弧度扇动与暗红膜纹理。"""
    s = scale
    dir_x = -1.0 if flip_dir < 0 else 1.0
    ang = flap * 0.34
    ca, sa = math.cos(ang), math.sin(ang)

    def rot(lx, ly):
        rx = lx * ca - ly * sa
        ry = lx * sa + ly * ca
        return (ox + dir_x * rx * s, oy + ry * s)

    p0 = rot(0, 0)
    p1 = rot(34, -42)
    p2 = rot(82, -56)
    p3 = rot(106, -20)
    p4 = rot(78, 8)
    p5 = rot(88, 24)
    p6 = rot(56, 18)
    p7 = rot(60, 34)
    p8 = rot(30, 24)
    p9 = rot(12, 26)

    upper = cubic_bezier(p0, p1, p2, p3, 14)
    sc1 = quad_bezier(p3, rot(86, -4), p4, 8)
    sc2 = quad_bezier(p4, rot(84, 14), p5, 6)
    sc3 = quad_bezier(p5, rot(68, 16), p6, 8)
    sc4 = quad_bezier(p6, rot(58, 26), p7, 6)
    sc5 = quad_bezier(p7, rot(42, 22), p8, 8)
    sc6 = quad_bezier(p8, rot(18, 24), p9, 6)

    poly = upper + sc1[1:] + sc2[1:] + sc3[1:] + sc4[1:] + sc5[1:] + sc6[1:]
    mem_col = (108, 20, 44, 255) if back else (152, 28, 60, 255)
    mem_hi = (206, 52, 86, 255) if not back else (140, 32, 60, 255)
    bone_col = (38, 24, 52, 255) if back else (54, 34, 72, 255)

    draw_outlined_poly(d, poly, mem_col, INK, width=4)
    inner = [rot(10, -4), rot(42, -32), rot(84, -38), rot(70, -4), rot(46, 8), rot(18, 12)]
    d.polygon(inner, fill=mem_hi)
    d.line(upper, fill=bone_col, width=7, joint="curve")
    d.line(upper, fill=INK, width=2)
    for tip in (p4, p6, p8):
        d.line([rot(20, -16), tip], fill=INK_SOFT, width=3)


def draw_blood_moon_halo(canvas, cx, cy, pulse):
    """清晰不透明古金双环血月光轮（微像素化后依然完整锐利）。"""
    d = ImageDraw.Draw(canvas)
    r = 52
    # 深墨描边 + 古金主环 + 暖金内亮线（高不透明度确保微像素量化不丢失）
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=INK, width=7)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(222, 172, 74, 255), width=4)
    d.ellipse((cx - r + 2, cy - r + 2, cx + r - 2, cy + r - 2), outline=(255, 232, 162, 255), width=1)
    # 顶部及两侧金色放射星芒尖
    for deg, L in [(-90, 12), (-132, 8), (-48, 8), (-168, 7), (-12, 7)]:
        rad = math.radians(deg)
        x1 = cx + math.cos(rad) * (r - 1)
        y1 = cy + math.sin(rad) * (r - 1)
        x2 = cx + math.cos(rad) * (r + L)
        y2 = cy + math.sin(rad) * (r + L)
        d.line([(x1, y1), (x2, y2)], fill=INK, width=5)
        d.line([(x1, y1), (x2, y2)], fill=(246, 206, 108, 255), width=2)


def draw_scythe(canvas, hx, hy, swing_deg, pulse):
    """标志性巨型「血月弯月魔镰」。"""
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    rad = math.radians(swing_deg)
    ca, sa = math.cos(rad), math.sin(rad)

    def pt(lx, ly):
        return (hx + lx * ca - ly * sa, hy + lx * sa + ly * ca)

    # 长柄
    s_bot = pt(-58, 66)
    s_top = pt(48, -68)
    d.line([s_bot, s_top], fill=INK, width=9)
    d.line([s_bot, s_top], fill=(66, 54, 80, 255), width=5)
    d.line([pt(-54, 62), pt(44, -64)], fill=(134, 118, 152, 255), width=2)

    # 尾端金矛尖
    pom = [pt(-66, 75), pt(-54, 68), pt(-60, 59)]
    draw_outlined_poly(d, pom, (224, 174, 74, 255), INK, 3)

    # 血月弯月巨刃
    b0 = pt(42, -62)
    b_outer = cubic_bezier(b0, pt(94, -84), pt(106, -18), pt(82, 42), 18)
    b_inner = cubic_bezier(pt(82, 42), pt(86, -12), pt(70, -48), pt(38, -46), 16)
    blade_poly = b_outer + b_inner[1:]

    draw_outlined_poly(d, blade_poly, (162, 20, 52, 255), INK, 4)
    edge_poly = cubic_bezier(pt(52, -64), pt(88, -74), pt(98, -16), pt(82, 36), 14) + \
                cubic_bezier(pt(82, 36), pt(88, -14), pt(78, -54), pt(50, -56), 14)[1:]
    d.polygon(edge_poly, fill=(244, 68, 102, 255))
    d.line(cubic_bezier(pt(64, -66), pt(92, -60), pt(98, -10), pt(82, 34), 14),
           fill=(255, 228, 236, 255), width=3)

    # 镰首古金宝石箍
    collar = [pt(36, -68), pt(54, -72), pt(58, -56), pt(40, -50)]
    draw_outlined_poly(d, collar, (228, 178, 78, 255), INK, 3)
    cx, cy = pt(47, -61)
    d.ellipse((cx - 5, cy - 5, cx + 5, cy + 5), fill=(255, 52, 88, 255), outline=INK, width=2)

    canvas.alpha_composite(layer)


def render_frame_uncropped(frame_idx, total_frames=8):
    W = 256
    im = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    phase = (frame_idx / total_frames) * math.tau
    bob = math.sin(phase) * 5.5
    flap = math.sin(phase - 0.45)
    sway = math.sin(phase + 0.35) * 4.5
    pulse = 0.5 + 0.5 * math.sin(phase * 2)

    cx = 128.0
    head_y = 92.0 + bob
    body_y = 152.0 + bob

    # 1) 古金血月光环（清晰居中于脑后偏上）
    draw_blood_moon_halo(im, cx - 2, head_y - 16, pulse)
    d = ImageDraw.Draw(im)

    # 2) 舒展双层恶魔魔翼（大弧度扇动，气场拉满）
    draw_wing(d, cx - 10, body_y - 18, -1, flap * 1.0, scale=1.08, back=False)
    draw_wing(d, cx - 8, body_y + 2, -1, -flap * 0.7 - 0.25, scale=0.68, back=True)
    draw_wing(d, cx + 16, body_y - 18, +1, flap * 0.9, scale=0.66, back=True)

    # 3) 背后暗夜长发（流畅弧线 + 绯红渐染发梢）
    back_l = cubic_bezier((cx - 42, head_y - 10), (cx - 58 - sway * 0.6, head_y + 34), (cx - 52 - sway * 1.3, head_y + 78), (cx - 38 - sway * 1.4, head_y + 104), 12)
    back_b = [(cx - 18 - sway * 0.9, head_y + 98), (cx + 2 - sway * 0.6, head_y + 104), (cx + 22 - sway * 0.4, head_y + 92)]
    back_r = cubic_bezier((cx + 22 - sway * 0.4, head_y + 92), (cx + 38, head_y + 52), (cx + 40, head_y + 16), (cx + 32, head_y - 14), 12)
    draw_outlined_poly(d, back_l + back_b + back_r, (36, 22, 52, 255), INK, 4)

    tips = [
        (cx - 50 - sway * 1.0, head_y + 66),
        (cx - 38 - sway * 1.4, head_y + 102),
        (cx - 18 - sway * 0.9, head_y + 96),
        (cx + 2 - sway * 0.6, head_y + 102),
        (cx + 20 - sway * 0.4, head_y + 90),
        (cx + 24, head_y + 64),
    ]
    d.polygon(tips, fill=(148, 26, 58, 255))
    d.line([(cx - 42 - sway, head_y + 72), (cx - 32 - sway * 1.2, head_y + 96)], fill=(214, 52, 90, 255), width=4)

    # 4) 纤细暗靴 & 哥特血红燕尾长裙
    boot_l = [(cx - 13, body_y + 54), (cx - 5, body_y + 54), (cx - 7, body_y + 82), (cx - 17, body_y + 84), (cx - 20, body_y + 78)]
    boot_r = [(cx + 8, body_y + 54), (cx + 17, body_y + 54), (cx + 22, body_y + 80), (cx + 13, body_y + 84), (cx + 6, body_y + 80)]
    draw_outlined_poly(d, boot_l, (34, 22, 44, 255), INK, 4)
    draw_outlined_poly(d, boot_r, (48, 30, 60, 255), INK, 4)

    inner_skirt = [
        (cx - 20, body_y + 12), (cx + 20, body_y + 12),
        (cx + 42 - sway * 0.5, body_y + 62),
        (cx + 16, body_y + 70), (cx - 12, body_y + 70),
        (cx - 44 - sway * 0.7, body_y + 60),
    ]
    draw_outlined_poly(d, inner_skirt, (148, 22, 48, 255), INK, 4)
    d.polygon([(cx - 14, body_y + 18), (cx + 10, body_y + 18), (cx + 20, body_y + 64), (cx - 20, body_y + 64)],
              fill=(196, 38, 68, 255))
    d.line([(cx - 40 - sway * 0.6, body_y + 56), (cx - 12, body_y + 65), (cx + 16, body_y + 65), (cx + 38 - sway * 0.4, body_y + 57)],
           fill=(232, 184, 84, 255), width=4)

    bodice = [
        (cx - 15, body_y - 16), (cx + 15, body_y - 16), (cx + 21, body_y + 16),
        (cx + 34 - sway * 0.3, body_y + 44), (cx + 14, body_y + 34), (cx, body_y + 45),
        (cx - 16, body_y + 34), (cx - 38 - sway * 0.5, body_y + 45), (cx - 21, body_y + 16),
    ]
    draw_outlined_poly(d, bodice, (38, 26, 48, 255), INK, 4)
    collar = [(cx - 14, body_y - 16), (cx + 14, body_y - 16), (cx + 8, body_y - 1), (cx, body_y + 6), (cx - 8, body_y - 1)]
    draw_outlined_poly(d, collar, (246, 236, 224, 255), INK, 3)
    d.line([(cx - 7, body_y + 5), (cx + 7, body_y + 14)], fill=(228, 178, 82, 255), width=2)
    d.line([(cx + 7, body_y + 5), (cx - 7, body_y + 14)], fill=(228, 178, 82, 255), width=2)
    d.ellipse((cx - 5, body_y - 8, cx + 5, body_y + 2), fill=(235, 34, 70, 255), outline=(235, 192, 92, 255), width=2)

    # 5) 血月魔镰（随悬浮优雅微摆）
    draw_scythe(im, cx + 8, body_y + 2, swing_deg=math.sin(phase) * 5.0, pulse=pulse)
    d = ImageDraw.Draw(im)

    # 双臂与精致小手
    arm_l = [(cx - 16, body_y - 10), (cx - 28, body_y + 6), (cx - 15, body_y + 15), (cx - 6, body_y + 4)]
    arm_r = [(cx + 14, body_y - 9), (cx + 30, body_y + 3), (cx + 22, body_y + 13), (cx + 10, body_y + 4)]
    draw_outlined_poly(d, arm_l, (44, 30, 56, 255), INK, 4)
    draw_outlined_poly(d, arm_r, (44, 30, 56, 255), INK, 4)
    d.ellipse((cx - 20, body_y + 6, cx - 10, body_y + 16), fill=(252, 232, 224, 255), outline=INK, width=3)
    d.ellipse((cx + 19, body_y + 2, cx + 29, body_y + 12), fill=(252, 232, 224, 255), outline=INK, width=3)

    # 6) 精修动漫 Q 版脸型（柔和圆润小下巴，非死板大圆）
    ear = [(cx - 34, head_y + 8), (cx - 52, head_y + 2), (cx - 38, head_y + 22)]
    draw_outlined_poly(d, ear, (248, 224, 214, 255), INK, 4)
    d.line([(cx - 44, head_y + 6), (cx - 37, head_y + 13)], fill=(214, 162, 158, 255), width=2)

    face_pts = (
        cubic_bezier((cx - 35, head_y - 24), (cx - 39, head_y + 14), (cx - 22, head_y + 39), (cx + 10, head_y + 41), 14)
        + cubic_bezier((cx + 10, head_y + 41), (cx + 36, head_y + 39), (cx + 42, head_y + 14), (cx + 38, head_y - 24), 14)[1:]
        + [(cx, head_y - 36)]
    )
    draw_outlined_poly(d, face_pts, (252, 234, 226, 255), INK, 4)
    # 柔和腮红
    blush = Image.new("RGBA", im.size, (0, 0, 0, 0))
    bd = ImageDraw.Draw(blush)
    bd.ellipse((cx - 19, head_y + 18, cx - 5, head_y + 26), fill=(246, 120, 148, 125))
    bd.ellipse((cx + 24, head_y + 18, cx + 36, head_y + 26), fill=(246, 120, 148, 125))
    blush = blush.filter(ImageFilter.GaussianBlur(2))
    im.alpha_composite(blush)
    d = ImageDraw.Draw(im)

    # 正宗动漫女王微垂红瞳（无上眼白、厚重微斜上睫毛、深红->亮红->暖金下月牙渐变）
    def draw_regal_anime_eye(ex, ey, ew, eh, slant=0.0):
        # 眼白底（仅下侧与外角露出极少眼白，彻底消除“瞪眼感”）
        d.ellipse((ex - ew, ey - eh * 0.72, ex + ew, ey + eh * 0.88), fill=(252, 245, 248, 255))
        # 饱满垂直椭圆虹膜（顶到上睫毛下）
        iw, ih = ew * 0.80, eh * 0.86
        d.ellipse((ex - iw + 1, ey - ih * 0.88, ex + iw + 1, ey + ih * 0.84), fill=(92, 10, 32, 255))
        # 中段宝石绯红
        d.ellipse((ex - iw * 0.82 + 1, ey - ih * 0.42, ex + iw * 0.82 + 1, ey + ih * 0.80), fill=(208, 24, 66, 255))
        # 下段暖金绯红反光月牙
        d.ellipse((ex - iw * 0.58 + 1, ey + ih * 0.14, ex + iw * 0.58 + 1, ey + ih * 0.74), fill=(252, 168, 86, 255))
        # 深邃瞳孔
        d.ellipse((ex - iw * 0.36 + 1, ey - ih * 0.28, ex + iw * 0.36 + 1, ey + ih * 0.34), fill=(32, 6, 18, 255))
        # 微微压低的女王上眼睑皮肤（遮住虹膜最顶端 20%，自然冷艳！）
        lid_poly = [
            (ex - ew - 3, ey - eh - 5),
            (ex + ew + 3, ey - eh - 5),
            (ex + ew + 3, ey - eh * 0.38 - slant),
            (ex - ew - 3, ey - eh * 0.38 + slant),
        ]
        d.polygon(lid_poly, fill=(252, 234, 226, 255))
        # 锐利粗黑上睫毛（带微挑外眼尾）
        lash = quad_bezier((ex - ew - 4, ey - eh * 0.32 + slant),
                           (ex, ey - eh * 0.62),
                           (ex + ew + 3, ey - eh * 0.36 - slant), 10)
        d.line(lash, fill=INK, width=6, joint="curve")
        # 极细下眼影
        d.arc((ex - ew * 0.9, ey - eh * 0.4, ex + ew * 0.9, ey + eh * 0.9), 30, 150, fill=INK_SOFT, width=2)
        # 晶亮主高光 + 微小副高光
        d.ellipse((ex - iw * 0.55, ey - ih * 0.38, ex - iw * 0.12, ey + ih * 0.04), fill=(255, 255, 255, 255))
        d.ellipse((ex + iw * 0.18, ey + ih * 0.24, ex + iw * 0.42, ey + ih * 0.48), fill=(255, 244, 248, 255))

    draw_regal_anime_eye(cx - 2, head_y + 9, 12.0, 14.0, slant=-1.5)
    draw_regal_anime_eye(cx + 27, head_y + 9, 9.2, 13.5, slant=+1.5)

    # 精致小嘴（自信淡笑，仅 2px 细线）
    d.arc((cx + 12, head_y + 24, cx + 23, head_y + 31), 15, 160, fill=(142, 54, 68, 255), width=2)

    # 7) 顶发与轻盈覆盖额头的动漫刘海（微盖睫毛上沿）
    crown_hair = (
        cubic_bezier((cx - 44, head_y + 10), (cx - 48, head_y - 32), (cx - 26, head_y - 52), (cx + 2, head_y - 52), 12)
        + cubic_bezier((cx + 2, head_y - 52), (cx + 32, head_y - 50), (cx + 46, head_y - 26), (cx + 44, head_y + 10), 12)[1:]
        + [
            (cx + 37, head_y - 4), (cx + 31, head_y + 5),
            (cx + 23, head_y - 7), (cx + 15, head_y + 8),
            (cx + 7, head_y - 6),  (cx - 3, head_y + 7),
            (cx - 14, head_y - 7), (cx - 24, head_y + 6),
            (cx - 33, head_y - 4),
        ]
    )
    draw_outlined_poly(d, crown_hair, (42, 26, 60, 255), INK, 4)
    # 动漫柔亮银紫天使环发丝高光
    d.arc((cx - 32, head_y - 40, cx + 34, head_y - 4), 200, 336, fill=(116, 84, 152, 230), width=6)
    d.arc((cx - 22, head_y - 38, cx + 22, head_y - 10), 210, 280, fill=(186, 158, 218, 225), width=3)

    # 左右垂落鬓角（渐变绯红发尾）
    lock_l = [(cx - 38, head_y - 4), (cx - 24, head_y + 4), (cx - 26, head_y + 52), (cx - 40 - sway * 0.4, head_y + 62), (cx - 46, head_y + 30)]
    lock_r = [(cx + 36, head_y - 4), (cx + 44, head_y + 4), (cx + 46, head_y + 42), (cx + 38, head_y + 50), (cx + 32, head_y + 28)]
    draw_outlined_poly(d, lock_l, (46, 28, 66, 255), INK, 4)
    draw_outlined_poly(d, lock_r, (46, 28, 66, 255), INK, 4)
    d.polygon([(cx - 42, head_y + 38), (cx - 26, head_y + 36), (cx - 28, head_y + 52), (cx - 40 - sway * 0.4, head_y + 60)], fill=(186, 36, 70, 255))
    d.polygon([(cx + 34, head_y + 30), (cx + 44, head_y + 28), (cx + 44, head_y + 42), (cx + 38, head_y + 48)], fill=(186, 36, 70, 255))

    # 8) 双弯黑曜石恶魔角 + 血月小王冠
    horn_l = cubic_bezier((cx - 18, head_y - 42), (cx - 46, head_y - 54), (cx - 56, head_y - 80), (cx - 38, head_y - 88), 12) + \
             cubic_bezier((cx - 38, head_y - 88), (cx - 40, head_y - 68), (cx - 24, head_y - 56), (cx - 8, head_y - 46), 12)[1:]
    horn_r = cubic_bezier((cx + 20, head_y - 42), (cx + 42, head_y - 54), (cx + 48, head_y - 76), (cx + 34, head_y - 84), 12) + \
             cubic_bezier((cx + 34, head_y - 84), (cx + 34, head_y - 66), (cx + 22, head_y - 54), (cx + 10, head_y - 46), 12)[1:]
    draw_outlined_poly(d, horn_l, (46, 22, 42, 255), INK, 4)
    draw_outlined_poly(d, horn_r, (46, 22, 42, 255), INK, 4)
    d.line([(cx - 36, head_y - 66), (cx - 22, head_y - 52)], fill=(182, 42, 76, 255), width=3)
    d.line([(cx + 32, head_y - 64), (cx + 20, head_y - 52)], fill=(182, 42, 76, 255), width=3)

    crown = [
        (cx - 16, head_y - 44), (cx - 18, head_y - 62), (cx - 7, head_y - 52),
        (cx + 2, head_y - 68), (cx + 11, head_y - 52), (cx + 22, head_y - 60),
        (cx + 18, head_y - 44),
    ]
    draw_outlined_poly(d, crown, (234, 186, 80, 255), INK, 3)
    d.ellipse((cx - 2, head_y - 55, cx + 6, head_y - 47), fill=(238, 34, 70, 255), outline=INK, width=2)

    return im


def main():
    TMP.mkdir(parents=True, exist_ok=True)
    raw_frames = [render_frame_uncropped(i, 8) for i in range(8)]

    x0, y0, x1, y1 = 256, 256, 0, 0
    for im in raw_frames:
        bb = im.getchannel("A").getbbox()
        if bb:
            x0 = min(x0, bb[0]); y0 = min(y0, bb[1])
            x1 = max(x1, bb[2]); y1 = max(y1, bb[3])
    ux, uy = x1 - x0, y1 - y0

    # 104px 精致微像素阶 -> 122px 标准 128x128 画布，五官清晰且具轻微像素风手感
    micro_target = 104.0
    ms = min(micro_target / ux, micro_target / uy)
    mw, mh = max(1, int(round(ux * ms))), max(1, int(round(uy * ms)))

    out_target = 122.0
    os_scale = min(out_target / ux, out_target / uy)
    ow, oh = max(1, int(round(ux * os_scale))), max(1, int(round(uy * os_scale)))

    saved = []
    for i, im in enumerate(raw_frames):
        cropped = im.crop((x0, y0, x1, y1))
        micro = cropped.resize((mw, mh), Image.LANCZOS)
        mp = micro.load()
        for yy in range(mh):
            for xx in range(mw):
                r, g, b, a = mp[xx, yy]
                if a < 75:
                    mp[xx, yy] = (0, 0, 0, 0)
                elif a > 170:
                    mp[xx, yy] = (r, g, b, 255)
        pix = micro.resize((ow, oh), Image.NEAREST)
        smooth = cropped.resize((ow, oh), Image.LANCZOS)
        blended = Image.blend(smooth, pix, 0.55)
        blended.putalpha(pix.getchannel("A"))

        canvas = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
        canvas.paste(blended, ((128 - ow) // 2, 128 - oh - 2), blended)
        canvas.save(ASSETS / f"enemy_calamity_{i}.png", optimize=True)
        saved.append(canvas)

    qa = Image.new("RGBA", (1024, 540), (48, 38, 62, 255))
    turf = Image.open(ASSETS / "bm_grass_0.png").convert("RGBA")
    for ty in range(0, 540, 128):
        for tx in range(0, 1024, 128):
            qa.paste(turf, (tx, ty))
    for i, fr in enumerate(saved):
        qa.alpha_composite(fr.resize((120, 120), Image.NEAREST), (16 + i * 124, 24))
    hero_ref = Image.open(ASSETS / "hero_idle.png").convert("RGBA").resize((120, 120), Image.NEAREST)
    devil_ref = Image.open(ASSETS / "enemy_devil_0.png").convert("RGBA").resize((110, 110), Image.NEAREST)
    dragon_ref = Image.open(ASSETS / "enemy_dragon_red_0.png").convert("RGBA").resize((220, 220), Image.NEAREST)
    qa.alpha_composite(hero_ref, (30, 380))
    qa.alpha_composite(devil_ref, (160, 390))
    qa.alpha_composite(dragon_ref, (280, 285))
    qa.alpha_composite(saved[0].resize((260, 260), Image.NEAREST), (510, 245))
    qa.alpha_composite(saved[4].resize((260, 260), Image.NEAREST), (750, 245))
    qa_path = TMP / "calamity_boss_qa.png"
    qa.save(qa_path)
    print(f"完成 v2！验收图：{qa_path}")


if __name__ == "__main__":
    main()
