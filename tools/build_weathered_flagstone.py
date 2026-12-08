# -*- coding: utf-8 -*-
"""生成真正有残破感、风化裂纹、缺角与暗泥苔藓缝隙的 256x256 无缝哥特古石板贴图 bm_flagstone.png。"""
import math
import random
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "game" / "assets"
TMP = ROOT / "_tmp"


def build_weathered_flagstone():
    rnd = random.Random(20261210)
    W, H = 256, 256

    # 1) 底层：墓园暗紫泥土底（直接与 bm_grass_0 的暗紫灰自然衔接）
    base_soil = Image.open(ASSETS / "bm_grass_0.png").convert("RGB")
    soil_tile = Image.new("RGB", (W, H))
    for ty in range(0, H, 128):
        for tx in range(0, W, 128):
            soil_tile.paste(base_soil, (tx, ty))
    # 压暗一点作为石缝里的深泥土
    sp = soil_tile.load()
    for y in range(H):
        for x in range(W):
            r, g, b = sp[x, y]
            sp[x, y] = (int(r * 0.72), int(g * 0.68), int(b * 0.74))

    # 在 3x3 环面画布上绘制不规则破损石板，最后裁出正中 256x256，保证 100% 无缝！
    big = Image.new("RGBA", (W * 3, H * 3), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)

    # 4 行不规则错缝古石板，含自然缺失/塌陷与歪斜
    rows = [
        (0, 62,   [(0, 86), (86, 174), (174, 256)]),
        (62, 128, [(38, 122), (122, 206), (206, 294)]),
        (128, 192,[(12, 92), (92, 166), (166, 268)]),
        (192, 256,[(48, 134), (134, 214), (214, 304)]),
    ]

    def make_chipped_poly(x0, y0, x1, y1, r_gen):
        """把矩形石块做成带缺角、不规则微抖边的风化古石板多边形。"""
        gap = r_gen.randint(4, 7)
        ax0, ay0 = x0 + gap, y0 + gap
        ax1, ay1 = x1 - gap, y1 - gap
        if ax1 - ax0 < 20 or ay1 - ay0 < 20:
            return []
        # 四个角各自随机切掉不同大小的残缺倒角（制造明显残破感）
        c_tl = (r_gen.randint(4, 14), r_gen.randint(4, 12))
        c_tr = (r_gen.randint(4, 15), r_gen.randint(4, 12))
        c_br = (r_gen.randint(4, 14), r_gen.randint(4, 13))
        c_bl = (r_gen.randint(4, 15), r_gen.randint(4, 12))
        mx_t = (ax0 + ax1) // 2 + r_gen.randint(-10, 10)
        mx_b = (ax0 + ax1) // 2 + r_gen.randint(-10, 10)
        my_l = (ay0 + ay1) // 2 + r_gen.randint(-6, 6)
        my_r = (ay0 + ay1) // 2 + r_gen.randint(-6, 6)
        pts = [
            (ax0 + c_tl[0], ay0 + r_gen.randint(-2, 2)),
            (mx_t, ay0 + r_gen.randint(-3, 3)),
            (ax1 - c_tr[0], ay0 + r_gen.randint(-2, 2)),
            (ax1 + r_gen.randint(-2, 2), ay0 + c_tr[1]),
            (ax1 + r_gen.randint(-3, 2), my_r),
            (ax1 + r_gen.randint(-2, 2), ay1 - c_br[1]),
            (ax1 - c_br[0], ay1 + r_gen.randint(-2, 2)),
            (mx_b, ay1 + r_gen.randint(-2, 3)),
            (ax0 + c_bl[0], ay1 + r_gen.randint(-2, 2)),
            (ax0 + r_gen.randint(-2, 2), ay1 - c_bl[1]),
            (ax0 + r_gen.randint(-2, 3), my_l),
            (ax0 + r_gen.randint(-2, 2), ay0 + c_tl[1]),
        ]
        return pts

    slabs = []
    for r_idx, (y0, y1, spans) in enumerate(rows):
        for s_idx, (x0, x1) in enumerate(spans):
            # 偶尔有一块严重破损碎裂成两半或留出一小块暗泥空缺
            tone = rnd.randint(-10, 10)
            # 柔和低饱和墓园古石色（与草坪融合，不抢眼）
            col = (68 + tone, 61 + int(tone * 0.9), 79 + int(tone * 1.05), 255)
            hi = (min(255, col[0] + 14), min(255, col[1] + 13), min(255, col[2] + 16), 255)
            lo = (max(0, col[0] - 18), max(0, col[1] - 17), max(0, col[2] - 20), 255)
            pts = make_chipped_poly(x0, y0, x1, y1, rnd)
            if not pts:
                continue
            # 裂纹（不规则锯齿折线，更像自然风化石裂）
            cracks = []
            cx = (x0 + x1) // 2 + rnd.randint(-14, 14)
            cy = (y0 + y1) // 2 + rnd.randint(-8, 8)
            if rnd.random() < 0.72:
                ang = rnd.uniform(0, math.tau)
                pts_c = [(cx, cy)]
                px_c, py_c = cx, cy
                for _ in range(3):
                    ang += rnd.uniform(-0.45, 0.45)
                    step = rnd.randint(5, 9)
                    px_c += math.cos(ang) * step
                    py_c += math.sin(ang) * step
                    pts_c.append((px_c, py_c))
                cracks.append(pts_c)
                if rnd.random() < 0.45:
                    ang2 = ang + rnd.uniform(0.9, 2.0)
                    cracks.append([(cx, cy), (cx + math.cos(ang2) * 8, cy + math.sin(ang2) * 8),
                                   (cx + math.cos(ang2 + 0.4) * 14, cy + math.sin(ang2 + 0.4) * 14)])
            # 石缝斑驳暗苔（多个小像素团簇，而非光滑椭圆）
            moss = []
            if rnd.random() < 0.45:
                mx = x0 + rnd.randint(10, max(11, x1 - x0 - 10))
                my = y0 + rnd.choice([5, max(6, y1 - y0 - 5)])
                for _ in range(4):
                    moss.append((mx + rnd.randint(-5, 5), my + rnd.randint(-3, 3), rnd.randint(2, 4), rnd.randint(2, 3)))
            slabs.append((pts, col, hi, lo, cracks, moss))

    # 在 3x3 环面平铺绘制
    for ty in range(3):
        for tx in range(3):
            ox, oy = tx * W, ty * H
            for pts, col, hi, lo, cracks, moss in slabs:
                spts = [(x + ox, y + oy) for x, y in pts]
                # 右下投影凹缝
                sh_pts = [(x + 2, y + 3) for x, y in spts]
                d.polygon(sh_pts, fill=(22, 16, 30, 220))
                # 石板本体 + 深墨描边
                d.polygon(spts, fill=col, outline=(26, 20, 34, 255))
                # 左上受光微高光边
                d.line(spts[0:3], fill=hi, width=2)
                d.line([spts[10], spts[11], spts[0]], fill=hi, width=2)
                # 右下暗面边
                d.line(spts[4:8], fill=lo, width=2)
                # 裂纹
                for cr in cracks:
                    scr = [(x + ox, y + oy) for x, y in cr]
                    d.line(scr, fill=(30, 24, 38, 230), width=2)
                    d.line([(x - 1, y - 1) for x, y in scr], fill=(86, 78, 98, 130), width=1)
                # 石缝暗血苔
                for mx, my, rx, ry in moss:
                    d.ellipse((mx + ox - rx, my + oy - ry, mx + ox + rx, my + oy + ry), fill=(86, 34, 52, 165))

    center = big.crop((W, H, W * 2, H * 2))
    out = soil_tile.convert("RGBA")
    out.alpha_composite(center)
    out = out.convert("RGB")

    # 叠一层细腻 2x2 颗粒融入地表
    px = out.load()
    for y in range(0, H, 2):
        for x in range(0, W, 2):
            g = rnd.randint(-5, 5)
            for dy in range(2):
                for dx in range(2):
                    rr, gg, bb = px[x + dx, y + dy]
                    px[x + dx, y + dy] = (
                        max(0, min(255, rr + g)),
                        max(0, min(255, gg + g)),
                        max(0, min(255, bb + g)),
                    )

    dst = ASSETS / "bm_flagstone.png"
    out.save(dst, optimize=True)
    # 顺便铺 2x2 预览看无缝与残破感
    prev = Image.new("RGB", (512, 512))
    for ty in range(2):
        for tx in range(2):
            prev.paste(out, (tx * 256, ty * 256))
    prev.save(TMP / "bm_flagstone_v2_preview.png")
    print(f"OK: {dst} ({dst.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    build_weathered_flagstone()
