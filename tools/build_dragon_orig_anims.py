# -*- coding: utf-8 -*-
"""直接在原版红/蓝龙娘像素图上构建「自然微跨步 + 全身联动呼吸 + 流畅8帧扇翅 + 弧线摆尾 + 自然眨眼」待机
以及 4 帧闭眼张嘴喷火/吐冰息攻击动画（100% 保持原画风、零白底、告别立正僵硬感）。
"""
import math
import os
import sys
from collections import deque
from PIL import Image, ImageDraw, ImageFilter

ROOT = r"E:\workbuddy"
ASSETS = os.path.join(ROOT, "game", "assets")
PREV_OUT = os.path.join(ROOT, "素材", "宠物素材", "_双龙草地验收.png")
W = H = 128
FILL = (0, 0, 0, 0)

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def clean_strict_white(img, foot_y_min=104, wing_x_max=56, wing_y_min=72):
    out = img.copy().convert("RGBA")
    w, h = out.size
    px = out.load()

    def is_pure(r, g, b):
        mx, mn = max(r, g, b), min(r, g, b)
        return mn >= 234 and (mx - mn) <= 8

    def allowed(x, y):
        return (y >= foot_y_min) or (wing_x_max > 0 and x < wing_x_max and y >= wing_y_min)

    seen = bytearray(w * h)
    for y in range(min(foot_y_min, wing_y_min), h):
        for x in range(w):
            if seen[y * w + x] or not allowed(x, y):
                continue
            r, g, b, a = px[x, y]
            if a == 0 or not is_pure(r, g, b):
                continue
            comp = []
            dq = deque([(x, y)])
            seen[y * w + x] = 1
            while dq:
                cx, cy = dq.popleft()
                comp.append((cx, cy))
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = cx + dx, cy + dy
                    if 0 <= nx < w and 0 <= ny < h and not seen[ny * w + nx] and allowed(nx, ny):
                        rn, gn, bn, an = px[nx, ny]
                        if an > 0 and is_pure(rn, gn, bn):
                            seen[ny * w + nx] = 1
                            dq.append((nx, ny))
            if 3 <= len(comp) <= 220:
                for cx, cy in comp:
                    px[cx, cy] = FILL
    return out


def load_dragon(color_key, idx):
    return Image.open(os.path.join(ASSETS, f"enemy_dragon_{color_key}_{idx}.png")).convert("RGBA")


def rotate_around_pivot(layer, angle_deg, pivot, dx=0, dy=0):
    """围绕指定关节枢轴点 (px, py) 柔和旋转图层并平移 (dx, dy)。"""
    if abs(angle_deg) < 0.05 and dx == 0 and dy == 0:
        return layer
    rot = layer.rotate(angle_deg, resample=Image.BICUBIC, center=pivot)
    if dx != 0 or dy != 0:
        out = Image.new("RGBA", (W, H), FILL)
        out.alpha_composite(rot, (int(round(dx)), int(round(dy))))
        return out
    return rot


def extract_red_parts():
    """把原版红龙娘拆成独立可动部件，构筑「自然放松微跨步站姿」：
    - back_leg（后腿微后撤 6° 落地）、front_leg（前腿微前踏 -5° 落地）→ 彻底告别立正并腿
    - tail（独立尾巴，可围绕尾根做弧线摆尾）
    - torso（躯干与手臂）
    - head（独立头部，可随呼吸轻点头倾侧）
    """
    f12 = load_dragon("red", 12)
    f6 = load_dragon("red", 6)
    f6px = f6.load()
    f12px = f12.load()

    # 1) 后暗腿（来自 f6，自然微后撤并轻轻外倾，双脚自然分开约半步）
    back_leg_raw = Image.new("RGBA", (W, H), FILL)
    blpx = back_leg_raw.load()
    for y in range(94, H):
        for x in range(54, 67):
            r, g, b, a = f6px[x, y]
            if a > 0 and r < 110 and g < 60:
                nx = x + 13
                if 0 <= nx < W:
                    blpx[nx, y] = (r, g, b, a)
    back_leg = rotate_around_pivot(back_leg_raw, -6.5, pivot=(71, 96), dx=1, dy=0)

    # 2) 前红腿（来自 f12，自然微前倾，脚掌稳稳平踩地面）
    front_leg_raw = Image.new("RGBA", (W, H), FILL)
    flpx = front_leg_raw.load()
    for y in range(94, H):
        for x in range(59, 77):
            r, g, b, a = f12px[x, y]
            if a == 0:
                continue
            if x >= 72 and y < 120 and r < 95:
                continue
            if x <= 61 and y >= 108 and r < 95:
                continue
            flpx[x, y] = (r, g, b, a)
    front_leg = rotate_around_pivot(front_leg_raw, 5.5, pivot=(66, 95), dx=-1, dy=0)

    # 3) 独立尾巴（仅取干净尾巴区，避开低翅尖与后脚尖）
    tail = Image.new("RGBA", (W, H), FILL)
    tpx = tail.load()
    for y in range(86, H):
        for x in range(0, 56):
            if x < 38 and y < 92:
                continue
            if x >= 49 and y >= 108 and f12px[x, y][0] < 95:
                continue
            if f12px[x, y][3] > 0:
                tpx[x, y] = f12px[x, y]

    # 4) 躯干（y = 54..97, x >= 53）
    torso = Image.new("RGBA", (W, H), FILL)
    trpx = torso.load()
    for y in range(54, 98):
        for x in range(53, W):
            if f12px[x, y][3] > 0:
                trpx[x, y] = f12px[x, y]

    # 5) 头部（y < 59，保留完整红发刘海与龙角，微微叠压颈部确保旋转不断裂）
    head = Image.new("RGBA", (W, H), FILL)
    hpx = head.load()
    for y in range(0, 59):
        for x in range(24, W):
            if f12px[x, y][3] > 0:
                hpx[x, y] = f12px[x, y]

    return dict(
        back_leg=back_leg, front_leg=front_leg, tail=tail, torso=torso, head=head,
        tail_pivot=(54, 94), torso_pivot=(67, 94), head_pivot=(69, 55),
    )


def extract_blue_parts():
    """把原版蓝龙娘拆成独立可动部件，构筑「自然放松微跨步站姿」。"""
    f9 = load_dragon("blue", 9)
    f10 = load_dragon("blue", 10)
    f9px = f9.load()
    f10px = f10.load()

    # 1) 后暗腿（自然微后撤外倾）
    back_leg_raw = Image.new("RGBA", (W, H), FILL)
    blpx = back_leg_raw.load()
    for y in range(96, H):
        for x in range(60, 77):
            r, g, b, a = f10px[x, y]
            if a > 0 and max(r, g, b) < 75:
                nx = x + 5
                if 0 <= nx < W:
                    blpx[nx, y] = (r, g, b, a)
    back_leg = rotate_around_pivot(back_leg_raw, -6.0, pivot=(71, 98), dx=1, dy=0)

    # 2) 前蓝腿（自然微前踏）
    front_leg_raw = Image.new("RGBA", (W, H), FILL)
    flpx = front_leg_raw.load()
    for y in range(94, H):
        for x in range(56, 75):
            r, g, b, a = f9px[x, y]
            if a == 0:
                continue
            if x <= 60 and y >= 106 and max(r, g, b) < 75:
                continue
            flpx[x, y] = (r, g, b, a)
    front_leg = rotate_around_pivot(front_leg_raw, 5.0, pivot=(64, 96), dx=-1, dy=0)

    # 3) 独立尾巴
    tail = Image.new("RGBA", (W, H), FILL)
    tpx = tail.load()
    for y in range(86, H):
        for x in range(0, 55):
            if x < 38 and y < 92:
                continue
            if x >= 48 and y >= 106 and max(f9px[x, y][:3]) < 75:
                continue
            if f9px[x, y][3] > 0:
                tpx[x, y] = f9px[x, y]

    # 4) 躯干（蓝龙娘头颈位置比红龙娘低约 6px）
    torso = Image.new("RGBA", (W, H), FILL)
    trpx = torso.load()
    for y in range(60, 98):
        for x in range(52, W):
            if f9px[x, y][3] > 0:
                trpx[x, y] = f9px[x, y]

    # 5) 头部
    head = Image.new("RGBA", (W, H), FILL)
    hpx = head.load()
    for y in range(0, 65):
        for x in range(24, W):
            if f9px[x, y][3] > 0:
                hpx[x, y] = f9px[x, y]

    return dict(
        back_leg=back_leg, front_leg=front_leg, tail=tail, torso=torso, head=head,
        tail_pivot=(53, 94), torso_pivot=(65, 95), head_pivot=(67, 61),
    )


def extract_clean_wing(wing_src_img, wing_x_cut=54, wing_y0=38, wing_y1=86):
    wing_layer = Image.new("RGBA", (W, H), FILL)
    wpx = wing_src_img.load()
    lpx = wing_layer.load()
    for y in range(wing_y0, wing_y1):
        for x in range(0, wing_x_cut):
            r, g, b, a = wpx[x, y]
            if a == 0:
                continue
            if min(r, g, b) >= 188 and (max(r, g, b) - min(r, g, b)) <= 36:
                continue
            lpx[x, y] = (r, g, b, a)
    return wing_layer


def paint_eye_expression(img, is_blue=False, dx=0, dy=0, mode="closed", mouth_open=0):
    """在原版红/蓝龙娘脸上精修表情：
    mode:
      'half'   = 自然眨眼半闭眼
      'closed' = 温柔闭眼（眨眼完全闭眼 / 喷火蓄力）
      'squint' = 喷火用力闭眼 '>'
    """
    out = img.copy()
    px = out.load()

    ex0 = (70 if is_blue else 73) + dx
    ey0 = (50 if is_blue else 38) + dy
    skin_light = (247, 235, 224, 255)
    skin_mid   = (240, 223, 210, 255)
    blush      = (236, 200, 194, 255)
    line_dark  = (26, 22, 34, 255) if is_blue else (42, 14, 18, 255)
    line_soft  = (72, 68, 86, 255) if is_blue else (96, 44, 48, 255)

    d = ImageDraw.Draw(out)
    if mode == "half":
        # 半闭眼：只用肤色盖住上半眼睑，向下画一条轻柔眼睫线
        for y in range(ey0, ey0 + 5):
            for x in range(ex0, ex0 + 9):
                if not (0 <= x < W and 0 <= y < H):
                    continue
                r, g, b, a = px[x, y]
                if a == 0:
                    continue
                is_hair = (b > 95 and b - r > 35) if is_blue else (r > 105 and r - g > 55 and b < 85)
                if is_hair and (x <= ex0 or y <= ey0 or x >= ex0 + 8):
                    continue
                px[x, y] = skin_light
        d.line([(ex0, ey0 + 4), (ex0 + 4, ey0 + 5), (ex0 + 8, ey0 + 4)], fill=line_dark, width=2)
    else:
        for y in range(ey0, ey0 + 9):
            for x in range(ex0, ex0 + 9):
                if not (0 <= x < W and 0 <= y < H):
                    continue
                r, g, b, a = px[x, y]
                if a == 0:
                    continue
                is_hair = (b > 95 and b - r > 35) if is_blue else (r > 105 and r - g > 55 and b < 85)
                if is_hair and (x <= ex0 or y <= ey0 or x >= ex0 + 8):
                    continue
                if y >= ey0 + 7:
                    px[x, y] = blush if x <= ex0 + 3 else skin_mid
                elif y <= ey0 + 1:
                    px[x, y] = skin_mid
                else:
                    px[x, y] = skin_light

        if mode == "squint":
            d.line([(ex0, ey0 + 2), (ex0 + 4, ey0 + 4), (ex0 + 8, ey0 + 4)], fill=line_dark, width=2)
            d.line([(ex0 + 1, ey0 + 6), (ex0 + 5, ey0 + 5)], fill=line_dark, width=1)
            px[ex0, ey0 + 3] = line_soft
            px[ex0 + 8, ey0 + 3] = line_soft
        else:
            d.line([(ex0, ey0 + 4), (ex0 + 3, ey0 + 5), (ex0 + 6, ey0 + 5), (ex0 + 8, ey0 + 4)], fill=line_dark, width=2)
            px[ex0, ey0 + 3] = line_soft
            px[ex0 + 8, ey0 + 3] = line_soft

    mx0 = (77 if is_blue else 80) + dx
    my0 = (61 if is_blue else 49) + dy
    if mouth_open == 1:
        d.ellipse([mx0 + 1, my0 + 1, mx0 + 4, my0 + 4], fill=(212, 86, 98, 255), outline=line_dark)
        px[mx0 + 2, my0 + 2] = (170, 238, 255, 255) if is_blue else (248, 166, 152, 255)
    elif mouth_open >= 2:
        d.ellipse([mx0, my0, mx0 + 5, my0 + 5], fill=(175, 68, 92, 255), outline=line_dark)
        inner_glow = (125, 232, 255, 255) if is_blue else (255, 198, 102, 255)
        inner_core = (240, 253, 255, 255) if is_blue else (255, 245, 200, 255)
        d.rectangle([mx0 + 2, my0 + 1, mx0 + 4, my0 + 3], fill=inner_glow)
        px[mx0 + 3, my0 + 2] = inner_core
    return out


def draw_cel_breath(img, phase, mouth_x, mouth_y, is_blue=False):
    fx = Image.new("RGBA", (W, H), FILL)
    d = ImageDraw.Draw(fx)

    if is_blue:
        c_outline = (16, 62, 118, 245)
        c_outer   = (24, 148, 232, 240)
        c_mid     = (92, 210, 255, 245)
        c_inner   = (196, 244, 255, 250)
        c_core    = (246, 254, 255, 255)
        c_glow    = (56, 189, 248, 130)
    else:
        c_outline = (118, 22, 18, 245)
        c_outer   = (238, 62, 34, 240)
        c_mid     = (255, 146, 36, 245)
        c_inner   = (255, 226, 92, 250)
        c_core    = (255, 252, 222, 255)
        c_glow    = (255, 114, 26, 130)

    if phase == 0:
        cx, cy = mouth_x + 5, mouth_y
        d.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=c_glow)
        d.ellipse([cx - 3, cy - 3, cx + 3, cy + 3], fill=c_mid, outline=c_outline)
        d.ellipse([cx - 1, cy - 1, cx + 1, cy + 1], fill=c_core)
        for sx, sy in ((cx + 8, cy - 5), (cx + 10, cy + 2), (cx + 6, cy + 6)):
            d.ellipse([sx - 1, sy - 1, sx + 1, sy + 1], fill=c_inner)
    elif phase == 1:
        outer = [
            (mouth_x, mouth_y - 2), (mouth_x + 8, mouth_y - 6), (mouth_x + 19, mouth_y - 9),
            (mouth_x + 28, mouth_y - 4), (mouth_x + 33, mouth_y), (mouth_x + 26, mouth_y + 6),
            (mouth_x + 17, mouth_y + 9), (mouth_x + 7, mouth_y + 5), (mouth_x, mouth_y + 2),
        ]
        mid = [
            (mouth_x + 1, mouth_y - 1), (mouth_x + 9, mouth_y - 4), (mouth_x + 18, mouth_y - 6),
            (mouth_x + 27, mouth_y), (mouth_x + 18, mouth_y + 6), (mouth_x + 9, mouth_y + 4),
            (mouth_x + 1, mouth_y + 1),
        ]
        inner = [
            (mouth_x + 2, mouth_y - 1), (mouth_x + 11, mouth_y - 3), (mouth_x + 20, mouth_y),
            (mouth_x + 11, mouth_y + 3), (mouth_x + 2, mouth_y + 1),
        ]
        glow = Image.new("RGBA", (W, H), FILL)
        ImageDraw.Draw(glow).polygon(outer, fill=c_glow)
        glow = glow.filter(ImageFilter.GaussianBlur(radius=2.2))
        fx.alpha_composite(glow)
        d.polygon(outer, fill=c_outer, outline=c_outline)
        d.polygon(mid, fill=c_mid)
        d.polygon(inner, fill=c_inner)
        d.ellipse([mouth_x + 2, mouth_y - 2, mouth_x + 10, mouth_y + 2], fill=c_core)
        for sx, sy in ((mouth_x + 25, mouth_y - 9), (mouth_x + 32, mouth_y - 5), (mouth_x + 30, mouth_y + 7)):
            d.ellipse([sx - 1, sy - 1, sx + 1, sy + 1], fill=c_inner, outline=c_outer)
    elif phase == 2:
        outer = [
            (mouth_x, mouth_y - 2), (mouth_x + 9, mouth_y - 7), (mouth_x + 20, mouth_y - 11),
            (mouth_x + 31, mouth_y - 8), (mouth_x + 39, mouth_y - 11), (mouth_x + 36, mouth_y - 3),
            (mouth_x + 41, mouth_y + 1), (mouth_x + 34, mouth_y + 6), (mouth_x + 38, mouth_y + 10),
            (mouth_x + 26, mouth_y + 9), (mouth_x + 16, mouth_y + 11), (mouth_x + 7, mouth_y + 6),
            (mouth_x, mouth_y + 2),
        ]
        mid = [
            (mouth_x + 1, mouth_y - 1), (mouth_x + 10, mouth_y - 5), (mouth_x + 21, mouth_y - 7),
            (mouth_x + 34, mouth_y - 2), (mouth_x + 32, mouth_y + 4), (mouth_x + 20, mouth_y + 7),
            (mouth_x + 9, mouth_y + 4), (mouth_x + 1, mouth_y + 1),
        ]
        inner = [
            (mouth_x + 2, mouth_y - 1), (mouth_x + 13, mouth_y - 3), (mouth_x + 26, mouth_y),
            (mouth_x + 13, mouth_y + 3), (mouth_x + 2, mouth_y + 1),
        ]
        glow = Image.new("RGBA", (W, H), FILL)
        ImageDraw.Draw(glow).polygon(outer, fill=c_glow)
        glow = glow.filter(ImageFilter.GaussianBlur(radius=2.5))
        fx.alpha_composite(glow)
        d.polygon(outer, fill=c_outer, outline=c_outline)
        d.polygon(mid, fill=c_mid)
        d.polygon(inner, fill=c_inner)
        d.ellipse([mouth_x + 2, mouth_y - 2, mouth_x + 14, mouth_y + 2], fill=c_core)
        for sx, sy in ((mouth_x + 24, mouth_y - 13), (mouth_x + 35, mouth_y - 13),
                       (mouth_x + 30, mouth_y + 13), (mouth_x + 18, mouth_y + 13)):
            if 0 <= sx < W - 2 and 0 <= sy < H - 2:
                d.ellipse([sx - 1, sy - 1, sx + 1, sy + 1], fill=c_inner, outline=c_outer)
    else:
        for bx, by, r, col in (
            (mouth_x + 12, mouth_y - 2, 4, (c_mid[0], c_mid[1], c_mid[2], 200)),
            (mouth_x + 22, mouth_y - 5, 3, (c_outer[0], c_outer[1], c_outer[2], 175)),
            (mouth_x + 26, mouth_y + 3, 3, (c_mid[0], c_mid[1], c_mid[2], 170)),
            (mouth_x + 33, mouth_y - 1, 2, (c_inner[0], c_inner[1], c_inner[2], 165)),
            (mouth_x + 17, mouth_y + 6, 2, (c_mid[0], c_mid[1], c_mid[2], 150)),
        ):
            d.ellipse([bx - r, by - r, bx + r, by + r], fill=col, outline=(c_outline[0], c_outline[1], c_outline[2], 150))
            if r >= 3:
                d.ellipse([bx - 1, by - 1, bx + 1, by + 1], fill=(c_core[0], c_core[1], c_core[2], 210))

    res = img.copy()
    res.alpha_composite(fx)
    return res


def assemble_pose(parts, wing_img, body_dx=0, body_dy=0, torso_ang=0.0, head_ang=0.0, tail_ang=0.0):
    """把各独立部件按呼吸/摆尾/点头参数拼成生动的一帧，双脚始终稳稳贴地。"""
    canvas = Image.new("RGBA", (W, H), FILL)
    # 1) 扇动翅膀（随躯干微动）
    wing = rotate_around_pivot(wing_img, torso_ang * 0.6, pivot=parts["torso_pivot"], dx=body_dx, dy=body_dy)
    canvas.alpha_composite(wing)
    # 2) 弧线摆动的尾巴（围绕尾根自然摇摆）
    tail = rotate_around_pivot(parts["tail"], tail_ang, pivot=parts["tail_pivot"], dx=0, dy=body_dy * 0.4)
    canvas.alpha_composite(tail)
    # 3) 放松微跨步的后腿 & 前腿（稳稳平踩地面）
    canvas.alpha_composite(parts["back_leg"])
    canvas.alpha_composite(parts["front_leg"])
    # 4) 轻盈起伏的躯干
    torso = rotate_around_pivot(parts["torso"], torso_ang, pivot=parts["torso_pivot"], dx=body_dx, dy=body_dy)
    canvas.alpha_composite(torso)
    # 5) 柔和倾侧点头的头部
    head = rotate_around_pivot(parts["head"], head_ang, pivot=parts["head_pivot"], dx=body_dx, dy=body_dy)
    canvas.alpha_composite(head)
    return canvas


def make_breath_overlay(is_blue=False, phase=0):
    """生成 128x128 透明叠加层（仅含闭眼+张嘴脸部小块 + 嘴部喷火/吐冰息特效）。
    因为行走帧与待机帧全部做了头部重心锁定，此叠加层可直接叠在任意行走帧或待机帧上，实现真正的「边走边喷火」！
    """
    ov = Image.new("RGBA", (W, H), FILL)
    d = ImageDraw.Draw(ov)

    ex0 = 70 if is_blue else 73
    ey0 = 50 if is_blue else 38
    skin_light = (247, 235, 224, 255)
    skin_mid   = (240, 223, 210, 255)
    blush      = (236, 200, 194, 255)
    line_dark  = (26, 22, 34, 255) if is_blue else (42, 14, 18, 255)

    # 1) 精准覆盖眼区（仅 7x7 小块，不盖刘海）+ 绘闭眼线
    d.rectangle([ex0 + 1, ey0 + 1, ex0 + 7, ey0 + 6], fill=skin_light)
    d.line([(ex0 + 1, ey0 + 7), (ex0 + 6, ey0 + 7)], fill=blush)
    if phase in (1, 2):
        # 喷息用力闭眼 '>'
        d.line([(ex0, ey0 + 2), (ex0 + 4, ey0 + 4), (ex0 + 7, ey0 + 4)], fill=line_dark, width=2)
        d.line([(ex0 + 1, ey0 + 6), (ex0 + 5, ey0 + 5)], fill=line_dark, width=1)
    else:
        # 蓄力/收尾温柔闭眼
        d.line([(ex0, ey0 + 4), (ex0 + 3, ey0 + 5), (ex0 + 6, ey0 + 5), (ex0 + 7, ey0 + 4)], fill=line_dark, width=2)

    # 2) 张嘴
    mx0 = 77 if is_blue else 80
    my0 = 61 if is_blue else 49
    if phase in (0, 3):
        d.ellipse([mx0 + 1, my0 + 1, mx0 + 4, my0 + 4], fill=(212, 86, 98, 255), outline=line_dark)
    else:
        d.ellipse([mx0, my0, mx0 + 5, my0 + 5], fill=(175, 68, 92, 255), outline=line_dark)
        inner_glow = (125, 232, 255, 255) if is_blue else (255, 198, 102, 255)
        d.rectangle([mx0 + 2, my0 + 1, mx0 + 4, my0 + 3], fill=inner_glow)

    # 3) 嘴部喷火/吐冰息
    mouth_x = 82 if is_blue else 85
    mouth_y = 63 if is_blue else 51
    ov = draw_cel_breath(ov, phase, mouth_x=mouth_x, mouth_y=mouth_y, is_blue=is_blue)
    return ov


def build_pair(color_key, prefix, parts, idle_wing_indices, atk_wing_indices, is_blue=False):
    # 8 帧从容呼吸待机（全部睁眼，由运行时独立 3.5~4.8s 眨眼计时器触发，避免每轮扇翅都高频眨眼）
    idle_imgs = []
    for i, w_idx in enumerate(idle_wing_indices):
        phase = i / 8.0 * math.pi * 2
        body_dy = round(-math.sin(phase) * 1.5)
        torso_ang = math.sin(phase) * 1.8
        head_ang = math.sin(phase - 0.5) * 2.8
        tail_ang = math.sin(phase + 0.6) * 7.5
        wing = extract_clean_wing(load_dragon(color_key, w_idx))
        im = assemble_pose(parts, wing, body_dx=0, body_dy=body_dy,
                           torso_ang=torso_ang, head_ang=head_ang, tail_ang=tail_ang)
        im = clean_strict_white(im, foot_y_min=104, wing_x_max=54, wing_y_min=72)
        im.save(os.path.join(ASSETS, f"{prefix}_idle_{i}.png"))
        idle_imgs.append(im)

    # 独立眨眼单帧（基于 idle_0 轻闭眼，每 3.5~4.8 秒自然眨一次）
    blink_im = paint_eye_expression(idle_imgs[0], is_blue=is_blue, dx=0, dy=0, mode="closed", mouth_open=0)
    blink_im.save(os.path.join(ASSETS, f"{prefix}_idle_blink.png"))

    # 4 帧透明「闭眼张嘴喷息」独立叠加层（可叠加在任意行走帧或待机帧上，实现边走边喷火！）
    breath_imgs = []
    for ph in range(4):
        ov = make_breath_overlay(is_blue=is_blue, phase=ph)
        ov.save(os.path.join(ASSETS, f"{prefix}_breath_{ph}.png"))
        breath_imgs.append(ov)

    # 同步保留站立喷息 4 帧（供预览或回退）
    mouth_base_x = 81 if is_blue else 84
    mouth_base_y = 63 if is_blue else 51
    atk_specs = [
        (atk_wing_indices[0], -1, -1,  3.0,  5.0, -7.0, "closed", 1, 0),
        (atk_wing_indices[1],  2,  0, -3.5, -2.5,  6.0, "squint", 2, 1),
        (atk_wing_indices[2],  3,  0, -4.5, -3.5,  9.0, "squint", 2, 2),
        (atk_wing_indices[3],  1,  0, -1.5, -1.0,  2.0, "closed", 1, 3),
    ]
    atk_imgs = []
    for i, (w_idx, dx, dy, t_ang, h_ang, tl_ang, emode, m_open, f_phase) in enumerate(atk_specs):
        wing = extract_clean_wing(load_dragon(color_key, w_idx))
        im = assemble_pose(parts, wing, body_dx=dx, body_dy=dy,
                           torso_ang=t_ang, head_ang=h_ang, tail_ang=tl_ang)
        im = paint_eye_expression(im, is_blue=is_blue, dx=dx, dy=dy, mode=emode, mouth_open=m_open)
        im = draw_cel_breath(im, f_phase, mouth_x=mouth_base_x + dx, mouth_y=mouth_base_y + dy, is_blue=is_blue)
        im = clean_strict_white(im, foot_y_min=104, wing_x_max=54, wing_y_min=72)
        im.save(os.path.join(ASSETS, f"{prefix}_atk_{i}.png"))
        atk_imgs.append(im)
    print(f"  {prefix}: 8 帧从容待机 + 1 帧独立眨眼 + 4 帧边走边喷叠加层 完成")
    return idle_imgs, atk_imgs


def main():
    red_idle, red_atk = build_pair(
        "red", "pet_dragon", extract_red_parts(),
        idle_wing_indices=[0, 2, 4, 6, 8, 10, 12, 14],
        atk_wing_indices=[1, 6, 12, 2],
        is_blue=False,
    )
    blue_idle, blue_atk = build_pair(
        "blue", "pet_dragon_blue", extract_blue_parts(),
        idle_wing_indices=[0, 3, 5, 8, 11, 13, 16, 19],
        atk_wing_indices=[3, 11, 16, 5],
        is_blue=True,
    )

    cell = 128
    pad = 6
    prev = Image.new("RGBA", (8 * (cell + pad) + pad, 4 * (cell + pad) + pad), (36, 92, 58, 255))
    for r_i, imgs in enumerate((red_idle, red_atk, blue_idle, blue_atk)):
        for c_i, im in enumerate(imgs):
            prev.alpha_composite(im, (pad + c_i * (cell + pad), pad + r_i * (cell + pad)))
    prev.save(PREV_OUT)
    print(f"双龙草地验收图已保存：{PREV_OUT}")


if __name__ == "__main__":
    main()
