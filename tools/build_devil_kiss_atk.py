"""Edit pet_devil_atk_0..3.png into a playful blowing-a-kiss (飞吻) 4-frame animation
and render a grass-background QA sheet comparing Blue Dragon frost breath + Imp kiss attack.
"""
import math
import os
import shutil
from PIL import Image, ImageDraw, ImageFilter

ASSETS = r"E:\workbuddy\game\assets"
TMP = r"E:\workbuddy\_tmp"
BAK = os.path.join(TMP, "bak_devil_atk")
os.makedirs(BAK, exist_ok=True)


def draw_cel_heart(canvas: Image.Image, cx: float, cy: float, size: float,
                   angle_deg: float = 0.0, alpha_scale: float = 1.0):
    """Render a crisp hand-painted cel-shaded magenta-pink heart onto canvas."""
    w, h = canvas.size
    # Soft outer pink glow
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px_g = glow.load()
    # Core heart layer
    core = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px_c = core.load()

    rad = math.radians(-angle_deg)
    ca, sa = math.cos(rad), math.sin(rad)

    x0 = max(0, int(cx - size * 2.0))
    x1 = min(w - 1, int(cx + size * 2.0))
    y0 = max(0, int(cy - size * 2.0))
    y1 = min(h - 1, int(cy + size * 2.0))

    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            dx = (x - cx) / size
            dy = -(y - cy) / size  # +y is up in heart equation
            # Rotate
            rx = dx * ca - dy * sa
            ry = dx * sa + dy * ca
            # Shift slightly so visual center matches (cx, cy)
            ry += 0.12
            # Classic implicit heart: (x^2 + y^2 - 1)^3 - x^2 * y^3 <= 0
            u = rx * rx + ry * ry - 1.0
            f = u * u * u - rx * rx * ry * ry * ry

            if f <= 0.45:
                # Soft aura
                if f > 0.0:
                    ga = int(max(0.0, (0.45 - f) / 0.45) * 115 * alpha_scale)
                    px_g[x, y] = (244, 114, 182, ga)
                else:
                    # Inside heart: outline vs fill vs highlight
                    if f > -0.22:
                        # Deep plum-magenta cel outline (#701a75)
                        px_c[x, y] = (112, 26, 117, int(255 * alpha_scale))
                    else:
                        # Gradient fill: bright pink top-left, rich magenta bottom-right
                        if rx < -0.10 and ry > 0.10:
                            r, g, b = 251, 182, 218
                        elif ry < -0.25 or rx > 0.35:
                            r, g, b = 219, 39, 119
                        else:
                            r, g, b = 244, 92, 165
                        px_c[x, y] = (r, g, b, int(255 * alpha_scale))

    # Specular highlight dot on upper-left lobe
    draw = ImageDraw.Draw(core)
    hx = cx - size * 0.42
    hy = cy - size * 0.32
    hr = max(1.0, size * 0.18)
    draw.ellipse((hx - hr, hy - hr, hx + hr, hy + hr),
                 fill=(255, 245, 252, int(245 * alpha_scale)))

    glow = glow.filter(ImageFilter.GaussianBlur(radius=1.8))
    canvas.alpha_composite(glow)
    canvas.alpha_composite(core)


def draw_sparkle(canvas: Image.Image, cx: float, cy: float, r: float,
                 color=(255, 235, 248, 245)):
    """4-point cel sparkle star."""
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    pts = [
        (cx, cy - r), (cx + r * 0.28, cy - r * 0.28),
        (cx + r, cy), (cx + r * 0.28, cy + r * 0.28),
        (cx, cy + r), (cx - r * 0.28, cy + r * 0.28),
        (cx - r, cy), (cx - r * 0.28, cy - r * 0.28),
    ]
    d.polygon(pts, fill=color)
    canvas.alpha_composite(layer)


def add_blush(canvas: Image.Image, x: float, y: float, rx: float = 3.2, ry: float = 1.6, alpha: int = 135):
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse((x - rx, y - ry, x + rx, y + ry), fill=(255, 115, 165, alpha))
    layer = layer.filter(ImageFilter.GaussianBlur(radius=0.8))
    canvas.alpha_composite(layer)


def sample_skin_color(img: Image.Image):
    """Sample cheek skin tone near (71, 60)."""
    px = img.load()
    rs, gs, bs, cnt = 0, 0, 0, 0
    for y in range(58, 63):
        for x in range(66, 73):
            r, g, b, a = px[x, y]
            if a > 220 and r > 200 and g > 160:
                rs += r; gs += g; bs += b; cnt += 1
    if cnt:
        return (rs // cnt, gs // cnt, bs // cnt, 255)
    return (248, 214, 198, 255)


def paint_wink_right_eye(img: Image.Image, skin):
    """Replace the open right eye around (77..83, 54..60) with a cute winking '>' lash."""
    d = ImageDraw.Draw(img)
    # Paint skin over open eye area (keeping hair fringe crisp)
    d.ellipse((77, 54, 83, 60), fill=skin)
    # Cute dark-plum winking curve '>'
    lash = (58, 30, 56, 255)
    d.line([(78, 55), (82, 57), (78, 59)], fill=lash, width=1)
    d.point((81, 57), fill=lash)


def paint_kiss_mouth(img: Image.Image, cx: int, cy: int):
    """Draw a dainty, cute puckered rose-pink kiss mouth."""
    d = ImageDraw.Draw(img)
    skin = sample_skin_color(img)
    d.ellipse((cx - 2, cy - 1, cx + 2, cy + 2), fill=skin)
    # Dainty rose-pink '3'/pout dot
    d.rectangle((cx, cy, cx + 1, cy + 1), fill=(219, 78, 138, 255))
    d.point((cx, cy), fill=(252, 165, 200, 255))


def is_purple_fire_pixel(r, g, b, a):
    if a == 0:
        return False
    # Bright violet/magenta/lavender/white fireball glow
    if b > 175 and r > 120 and (b - g > 14 or (r > 215 and g > 185 and b > 215)):
        return True
    if r > 155 and b > 145 and g < 135:
        return True
    return False


def process_frames():
    # Ensure pristine backups
    for i in range(4):
        src = os.path.join(ASSETS, f"pet_devil_atk_{i}.png")
        bak = os.path.join(BAK, f"pet_devil_atk_{i}.png")
        if not os.path.exists(bak):
            shutil.copy2(src, bak)

    # Frame 0: wind-up — remove purple fireball on right, add blush + forming tiny heart near lips/hands
    f0 = Image.open(os.path.join(BAK, "pet_devil_atk_0.png")).convert("RGBA")
    px0 = f0.load()
    for y in range(56, 96):
        for x in range(70, 128):
            r, g, b, a = px0[x, y]
            if x >= 82 or (x >= 76 and y >= 73) or is_purple_fire_pixel(r, g, b, a):
                px0[x, y] = (0, 0, 0, 0)
    add_blush(f0, 79, 61, 3.0, 1.5, 130)
    add_blush(f0, 58, 61, 3.0, 1.5, 110)
    paint_kiss_mouth(f0, 76, 64)
    draw_cel_heart(f0, 86, 66, 5.5, angle_deg=-12, alpha_scale=0.95)
    draw_sparkle(f0, 93, 60, 3.0)
    f0.save(os.path.join(ASSETS, "pet_devil_atk_0.png"))

    # Frame 1: peak blowing-a-kiss — clear fireball at x>=91, add wink + blush + kiss lips + crisp flying heart
    f1 = Image.open(os.path.join(BAK, "pet_devil_atk_1.png")).convert("RGBA")
    px1 = f1.load()
    for y in range(48, 96):
        for x in range(88, 128):
            r, g, b, a = px1[x, y]
            if x >= 92 or is_purple_fire_pixel(r, g, b, a):
                px1[x, y] = (0, 0, 0, 0)
    skin1 = sample_skin_color(f1)
    paint_wink_right_eye(f1, skin1)
    add_blush(f1, 79, 61, 3.4, 1.6, 150)
    add_blush(f1, 58, 61, 3.0, 1.5, 120)
    paint_kiss_mouth(f1, 77, 64)
    draw_cel_heart(f1, 106, 66, 10.5, angle_deg=10, alpha_scale=1.0)
    draw_cel_heart(f1, 93, 62, 4.0, angle_deg=-15, alpha_scale=0.9)
    draw_sparkle(f1, 117, 56, 4.2)
    draw_sparkle(f1, 97, 76, 3.4, (255, 180, 225, 240))
    draw_sparkle(f1, 116, 76, 2.8)
    f1.save(os.path.join(ASSETS, "pet_devil_atk_1.png"))

    # Frame 2: follow-through — clear purple sparks, drifting heart & sparkles further right
    f2 = Image.open(os.path.join(BAK, "pet_devil_atk_2.png")).convert("RGBA")
    px2 = f2.load()
    for y in range(48, 96):
        for x in range(90, 128):
            r, g, b, a = px2[x, y]
            if x >= 93 or is_purple_fire_pixel(r, g, b, a):
                px2[x, y] = (0, 0, 0, 0)
    skin2 = sample_skin_color(f2)
    paint_wink_right_eye(f2, skin2)
    add_blush(f2, 79, 61, 3.2, 1.5, 135)
    add_blush(f2, 58, 61, 2.8, 1.4, 105)
    draw_cel_heart(f2, 112, 60, 8.2, angle_deg=16, alpha_scale=0.92)
    draw_cel_heart(f2, 99, 71, 4.5, angle_deg=-10, alpha_scale=0.80)
    draw_sparkle(f2, 104, 53, 3.6)
    draw_sparkle(f2, 119, 69, 3.2, (255, 180, 225, 230))
    f2.save(os.path.join(ASSETS, "pet_devil_atk_2.png"))

    # Frame 3: recovery — clean white sliver behind left ear/wing, gentle fading sparkle
    f3 = Image.open(os.path.join(BAK, "pet_devil_atk_3.png")).convert("RGBA")
    px3 = f3.load()
    for y in range(52, 68):
        for x in range(43, 53):
            r, g, b, a = px3[x, y]
            if a > 0 and r > 210 and g > 210 and b > 210:
                px3[x, y] = (0, 0, 0, 0)
    add_blush(f3, 79, 61, 2.6, 1.3, 95)
    draw_sparkle(f3, 95, 62, 3.0, (255, 210, 238, 190))
    f3.save(os.path.join(ASSETS, "pet_devil_atk_3.png"))
    print("Updated pet_devil_atk_0..3.png successfully.")


def build_qa_sheet():
    """Render dark-green grass QA sheet of Blue Dragon frost breath + Imp blowing-a-kiss."""
    rows = [
        ("Blue Dragon Frost Breath (atk_0..3)", [f"pet_dragon_blue_atk_{i}.png" for i in range(4)]),
        ("Blue Dragon Breath Overlay (breath_0..3)", [f"pet_dragon_blue_breath_{i}.png" for i in range(4)]),
        ("Imp Girl Blowing a Kiss (devil_atk_0..3)", [f"pet_devil_atk_{i}.png" for i in range(4)]),
    ]
    cell = 160
    pad = 16
    label_h = 26
    W = pad + 4 * (cell + pad)
    H = pad + len(rows) * (cell + label_h + pad)
    canvas = Image.new("RGBA", (W, H), (44, 88, 52, 255))
    d = ImageDraw.Draw(canvas)

    # Subtle checkerboard grass
    for gy in range(0, H, 16):
        for gx in range(0, W, 16):
            if ((gx // 16) + (gy // 16)) % 2 == 0:
                d.rectangle((gx, gy, gx + 15, gy + 15), fill=(52, 98, 58, 255))

    for ri, (title, files) in enumerate(rows):
        y0 = pad + ri * (cell + label_h + pad)
        d.text((pad, y0 + 4), title, fill=(240, 250, 240, 255))
        for ci, fn in enumerate(files):
            x0 = pad + ci * (cell + pad)
            y_box = y0 + label_h
            d.rectangle((x0, y_box, x0 + cell - 1, y_box + cell - 1), outline=(90, 145, 95, 200))
            im = Image.open(os.path.join(ASSETS, fn)).convert("RGBA")
            im_up = im.resize((cell, cell), Image.NEAREST)
            canvas.alpha_composite(im_up, (x0, y_box))

    out = os.path.join(TMP, "v036_anim_qa.png")
    canvas.save(out)
    print(f"Saved QA preview -> {out}")


if __name__ == "__main__":
    process_frames()
    build_qa_sheet()
