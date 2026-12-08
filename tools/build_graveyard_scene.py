# -*- coding: utf-8 -*-
"""
血月墓园（Blood Moon Gothic Cemetery）专属场景素材构建脚本 v2。

1) 从 AI 手绘哥特墓园原画（素材/场景/血月墓园原图/）精准切分 12 个独立高精 RGBA 精灵：
   - cemetery_arch_sheet.jpg (2x3):
       bm_mausoleum   古墓陵寝
       bm_tree_dead_0 无叶枯萎古树
       bm_fountain    血月仪式石泉
       bm_sarcophagus 哥特石棺
       bm_fence       锻铁石柱墓园栅栏
       bm_arch_gate   锻铁灯笼墓园拱门
   - cemetery_tombs_sheet.jpg (2x3):
       bm_tomb_0      哥特拱顶墓碑
       bm_tomb_1      歪斜断碑组合
       bm_tomb_2      凯尔特十字碑
       bm_tree_dead_1 枯萎歪脖暗柏
       bm_lantern_r/l 锻铁哥特墓灯（灯柱水平居中）
       bm_brazier     猩红幽焰石火盆
2) 复用 build_fantasy_scene.py 的四边泛洪 + 封闭白洞清理 + 反预乘去白边算法，确保铁栅栏、拱门、
   枯树枝杈缝隙在暗紫草地上 0 白边；
3) 生成 256x256 100% 无缝哥特暗石板砖贴图 bm_flagstone.png（供中央祭坛广场、十字石板主墓道、
   环园步道使用），并保留无缝暮紫草坪 bm_grass_0..1、血月密林围墙砖 bm_gr_tree_0..5 及岩石/荆棘/彼岸花。
"""
import colorsys
import random
from collections import deque
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "素材" / "场景" / "血月墓园原图"
ASSETS = ROOT / "game" / "assets"
TMP = ROOT / "_tmp"


def find_split_valleys(im, n_parts, axis="x"):
    rgb = im.convert("RGB")
    w, h = rgb.size
    px = rgb.load()
    length = w if axis == "x" else h
    other = h if axis == "x" else w
    counts = []
    for i in range(length):
        c = 0
        if axis == "x":
            for j in range(0, other, 2):
                r, g, b = px[i, j]
                if min(r, g, b) < 238 or (max(r, g, b) - min(r, g, b)) > 14:
                    c += 1
        else:
            for j in range(0, other, 2):
                r, g, b = px[j, i]
                if min(r, g, b) < 238 or (max(r, g, b) - min(r, g, b)) > 14:
                    c += 1
        counts.append(c)
    cuts = [0]
    for k in range(1, n_parts):
        guess = int(length * k / n_parts)
        win = int(length * 0.10)
        lo, hi = max(1, guess - win), min(length - 2, guess + win)
        best = min(range(lo, hi + 1), key=lambda idx: (counts[idx], abs(idx - guess)))
        cuts.append(best)
    cuts.append(length)
    return cuts


def strip_white_clean(cell_img, aggressive_holes=True):
    """四边泛洪去白底 + 封闭白洞清理（针对铁栏杆/拱门/树枝镂空）+ 2层反预乘去白边。"""
    im = cell_img.convert("RGBA")
    w, h = im.size
    px = im.load()

    def is_outer_white(r, g, b):
        return min(r, g, b) >= 232 and (max(r, g, b) - min(r, g, b)) <= 20

    seen = bytearray(w * h)
    q = deque()
    for x in range(w):
        for y in (0, h - 1):
            r, g, b, _ = px[x, y]
            if is_outer_white(r, g, b) and not seen[y * w + x]:
                seen[y * w + x] = 1
                q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            r, g, b, _ = px[x, y]
            if is_outer_white(r, g, b) and not seen[y * w + x]:
                seen[y * w + x] = 1
                q.append((x, y))

    while q:
        cx, cy = q.popleft()
        px[cx, cy] = (0, 0, 0, 0)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = cx + dx, cy + dy
            if 0 <= nx < w and 0 <= ny < h and not seen[ny * w + nx]:
                r, g, b, a = px[nx, ny]
                if a > 0 and is_outer_white(r, g, b):
                    seen[ny * w + nx] = 1
                    q.append((nx, ny))

    # 2) 封闭纯白背景空洞（铁栏杆缝隙、拱门卷草镂空、枯树枝杈交错空隙）
    seen2 = bytearray(w * h)
    seed_min = 222 if aggressive_holes else 242
    seed_ch = 18 if aggressive_holes else 10
    walk_min = 206 if aggressive_holes else 238
    walk_ch = 22 if aggressive_holes else 12
    for sy in range(h):
        for sx in range(w):
            if seen2[sy * w + sx]:
                continue
            r, g, b, a = px[sx, sy]
            if a == 0 or min(r, g, b) < seed_min or (max(r, g, b) - min(r, g, b)) > seed_ch:
                continue
            dq = deque([(sx, sy)])
            seen2[sy * w + sx] = 1
            comp = []
            strict_cnt = 0
            while dq:
                cx, cy = dq.popleft()
                comp.append((cx, cy))
                rc, gc, bc, _ = px[cx, cy]
                if min(rc, gc, bc) >= 242 and (max(rc, gc, bc) - min(rc, gc, bc)) <= 12:
                    strict_cnt += 1
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = cx + dx, cy + dy
                    if 0 <= nx < w and 0 <= ny < h and not seen2[ny * w + nx]:
                        rn, gn, bn, an = px[nx, ny]
                        if an > 0 and min(rn, gn, bn) >= walk_min and (max(rn, gn, bn) - min(rn, gn, bn)) <= walk_ch:
                            seen2[ny * w + nx] = 1
                            dq.append((nx, ny))
            if len(comp) >= 4 and strict_cnt >= len(comp) * 0.25:
                for cx, cy in comp:
                    px[cx, cy] = (0, 0, 0, 0)

    # 3) 轮廓边界 2 层反预乘去白边（保护亮红/橙发光灯笼与火焰）
    for _pass in range(2):
        orig = im.copy()
        opx = orig.load()
        for y in range(h):
            for x in range(w):
                r, g, b, a = opx[x, y]
                if a == 0:
                    continue
                touches_zero = False
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        nx, ny = x + dx, y + dy
                        if not (0 <= nx < w and 0 <= ny < h) or opx[nx, ny][3] == 0:
                            touches_zero = True
                            break
                    if touches_zero:
                        break
                if not touches_zero:
                    continue
                mx, mn = max(r, g, b), min(r, g, b)
                if mn > 96 and (mx - mn) <= 34:
                    cov = max(0.0, min(1.0, (250.0 - mn) / (250.0 - 40.0)))
                    if cov < 0.10:
                        px[x, y] = (0, 0, 0, 0)
                    else:
                        nr = int(max(20, min(255, (r - (1.0 - cov) * 255.0) / cov)))
                        ng = int(max(18, min(255, (g - (1.0 - cov) * 255.0) / cov)))
                        nb = int(max(26, min(255, (b - (1.0 - cov) * 255.0) / cov)))
                        na = int(round(a * cov))
                        px[x, y] = (nr, ng, nb, na)

    # 4) 清理极小孤立噪点
    seen3 = bytearray(w * h)
    for y in range(h):
        for x in range(w):
            if seen3[y * w + x] or px[x, y][3] == 0:
                continue
            dq = deque([(x, y)])
            seen3[y * w + x] = 1
            comp = []
            while dq:
                cx, cy = dq.popleft()
                comp.append((cx, cy))
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = cx + dx, cy + dy
                    if 0 <= nx < w and 0 <= ny < h and not seen3[ny * w + nx] and px[nx, ny][3] > 0:
                        seen3[ny * w + nx] = 1
                        dq.append((nx, ny))
            if len(comp) < 14:
                for cx, cy in comp:
                    px[cx, cy] = (0, 0, 0, 0)

    bb = im.getchannel("A").getbbox()
    return im.crop(bb) if bb else im


def resize_fit(im, target_w=None, target_h=None, pad=2):
    w, h = im.size
    if target_h is not None and target_w is not None:
        s = min(target_w / w, target_h / h)
    elif target_h is not None:
        s = target_h / h
    else:
        s = target_w / w
    nw = max(1, int(round(w * s)))
    nh = max(1, int(round(h * s)))
    resized = im.resize((nw, nh), Image.LANCZOS)
    canvas = Image.new("RGBA", (nw + pad * 2, nh + pad * 2), (0, 0, 0, 0))
    canvas.paste(resized, (pad, pad), resized)
    return canvas


def center_post_horiz(im):
    w, h = im.size
    px = im.load()
    y0 = int(h * 0.84)
    xs = [x for y in range(y0, h) for x in range(w) if px[x, y][3] > 80]
    if not xs:
        return im
    post_cx = (min(xs) + max(xs)) / 2.0
    left_need = max(post_cx, w - post_cx)
    nw = int(round(left_need * 2)) + 4
    ox = int(round(nw / 2.0 - post_cx))
    canvas = Image.new("RGBA", (max(nw, w), h), (0, 0, 0, 0))
    canvas.paste(im, (max(0, ox), 0), im)
    return canvas


def build_flagstone_tile():
    """生成 256x256 100% 无缝哥特暗石板砖贴图 bm_flagstone.png（错缝石板 + 深缝 + 微高光 + 极淡血苔）。"""
    rnd = random.Random(20261209)
    W, H = 256, 256
    # 深紫灰砂浆底
    im = Image.new("RGB", (W, H), (36, 31, 46))
    d = ImageDraw.Draw(im)

    rows = 4
    rh = H // rows  # 64px 高一排大石板（绝不显碎/不密恐）
    cols_pattern = [
        [0, 88, 168, 256],
        [44, 128, 212, 256],
        [0, 76, 172, 256],
        [32, 118, 200, 256],
    ]

    for r in range(rows):
        y0 = r * rh
        y1 = y0 + rh
        cuts = cols_pattern[r]
        # 处理跨右边界无缝衔接的石块
        segs = []
        if cuts[0] > 0:
            # 左残块与右残块同色
            wrap_tone = rnd.randint(-8, 8)
            segs.append((0, cuts[0], wrap_tone, True, False))
            segs.append((cuts[-2], 256, wrap_tone, False, True))
            for i in range(len(cuts) - 2):
                segs.append((cuts[i], cuts[i + 1], rnd.randint(-9, 9), False, False))
        else:
            for i in range(len(cuts) - 1):
                segs.append((cuts[i], cuts[i + 1], rnd.randint(-9, 9), False, False))

        for x0, x1, tone, wrap_l, wrap_r in segs:
            gap = 3
            bx0 = x0 if wrap_l else x0 + gap
            bx1 = x1 if wrap_r else x1 - gap
            by0 = y0 + gap
            by1 = y1 - gap
            base = (76 + tone, 69 + int(tone * 0.9), 89 + int(tone * 1.1))
            hi = (min(255, base[0] + 15), min(255, base[1] + 14), min(255, base[2] + 18))
            lo = (max(0, base[0] - 14), max(0, base[1] - 13), max(0, base[2] - 15))
            d.rounded_rectangle((bx0, by0, bx1, by1), radius=5, fill=base)
            # 左上受光倒角高光 + 右下暗边
            d.line([(bx0 + 4, by0 + 2), (bx1 - 4, by0 + 2)], fill=hi, width=2)
            if not wrap_l:
                d.line([(bx0 + 2, by0 + 4), (bx0 + 2, by1 - 4)], fill=hi, width=2)
            d.line([(bx0 + 4, by1 - 2), (bx1 - 4, by1 - 2)], fill=lo, width=2)
            if not wrap_r:
                d.line([(bx1 - 2, by0 + 4), (bx1 - 2, by1 - 4)], fill=lo, width=2)
            # 偶尔一条极细风化裂纹
            if rnd.random() < 0.35 and (bx1 - bx0) > 40:
                cx = rnd.randint(bx0 + 14, bx1 - 14)
                cy = rnd.randint(by0 + 12, by1 - 12)
                d.line([(cx, cy), (cx + rnd.randint(-12, 12), cy + rnd.randint(-8, 10))], fill=(48, 42, 60), width=1)

    # 极轻微石面颗粒，与草地保持一致质感
    px = im.load()
    for y in range(0, H, 2):
        for x in range(0, W, 2):
            g = rnd.randint(-4, 4)
            for dy in range(2):
                for dx in range(2):
                    rr, gg, bb = px[x + dx, y + dy]
                    px[x + dx, y + dy] = (
                        max(0, min(255, rr + g)),
                        max(0, min(255, gg + g)),
                        max(0, min(255, bb + g)),
                    )

    out = ASSETS / "bm_flagstone.png"
    im.save(out, optimize=True)
    return out


def main():
    TMP.mkdir(parents=True, exist_ok=True)
    arch_im = Image.open(RAW_DIR / "cemetery_arch_sheet.jpg")
    tomb_im = Image.open(RAW_DIR / "cemetery_tombs_sheet.jpg")

    ax = find_split_valleys(arch_im, 3, "x")
    ay = find_split_valleys(arch_im, 2, "y")
    arch_cells = []
    for r in range(2):
        for c in range(3):
            arch_cells.append(strip_white_clean(arch_im.crop((ax[c], ay[r], ax[c + 1], ay[r + 1])), aggressive_holes=True))

    tx = find_split_valleys(tomb_im, 3, "x")
    ty = find_split_valleys(tomb_im, 2, "y")
    tomb_cells = []
    for r in range(2):
        for c in range(3):
            tomb_cells.append(strip_white_clean(tomb_im.crop((tx[c], ty[r], tx[c + 1], ty[r + 1])), aggressive_holes=True))

    lantern_r = center_post_horiz(resize_fit(tomb_cells[4], target_h=94))
    lantern_l = center_post_horiz(resize_fit(tomb_cells[4].transpose(Image.FLIP_LEFT_RIGHT), target_h=94))

    outputs = {
        "bm_mausoleum":   resize_fit(arch_cells[0], target_h=196),
        "bm_tree_dead_0": resize_fit(arch_cells[1], target_h=172),
        "bm_fountain":    resize_fit(arch_cells[2], target_w=186),
        "bm_sarcophagus": resize_fit(arch_cells[3], target_w=104),
        "bm_fence":       resize_fit(arch_cells[4], target_w=112),
        "bm_arch_gate":   resize_fit(arch_cells[5], target_h=144),
        "bm_tomb_0":      resize_fit(tomb_cells[0], target_h=78),
        "bm_tomb_1":      resize_fit(tomb_cells[1], target_h=72),
        "bm_tomb_2":      resize_fit(tomb_cells[2], target_h=88),
        "bm_tree_dead_1": resize_fit(tomb_cells[3], target_h=178),
        "bm_lantern_r":   lantern_r,
        "bm_lantern_l":   lantern_l,
        "bm_brazier":     resize_fit(tomb_cells[5], target_h=74),
    }

    for name, img in outputs.items():
        p = ASSETS / f"{name}.png"
        img.save(p, optimize=True)
        print(f"  {name:16s} -> {img.size[0]:3d}x{img.size[1]:3d} ({p.stat().st_size // 1024} KB)")

    fs = build_flagstone_tile()
    print(f"  bm_flagstone     -> 256x256 无缝哥特石板砖 ({fs.stat().st_size // 1024} KB)")

    # 总览图验证（铺墓地草坪 + 石板砖双背景）
    ov = Image.new("RGBA", (1024, 520), (48, 38, 62, 255))
    turf = Image.open(ASSETS / "bm_grass_0.png").convert("RGBA")
    flag = Image.open(ASSETS / "bm_flagstone.png").convert("RGBA")
    for ty0 in range(0, 520, 128):
        for tx0 in range(0, 1024, 128):
            ov.paste(turf, (tx0, ty0))
    # 底部 200px 铺哥特石板砖检验无白边
    for tx0 in range(0, 1024, 256):
        ov.paste(flag.crop((0, 0, 256, 200)), (tx0, 320))

    order = [
        "bm_mausoleum", "bm_tree_dead_0", "bm_tree_dead_1", "bm_fountain", "bm_arch_gate",
        "bm_sarcophagus", "bm_fence", "bm_tomb_0", "bm_tomb_1", "bm_tomb_2", "bm_lantern_r", "bm_brazier",
    ]
    x, y, rh = 20, 18, 0
    for name in order:
        im = Image.open(ASSETS / f"{name}.png").convert("RGBA")
        if x + im.width + 20 > 1024:
            x = 20
            y += rh + 22
            rh = 0
        ov.alpha_composite(im, (x, y))
        x += im.width + 18
        rh = max(rh, im.height)

    ov_path = TMP / "bm_cemetery_v2_overview.png"
    ov.save(ov_path)
    print(f"完成！总览图：{ov_path}")


if __name__ == "__main__":
    main()
