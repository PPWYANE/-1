# -*- coding: utf-8 -*-
"""切分 4 套 4×2（上排4帧待机 + 下排4帧攻击）白底精灵表为 128×128 透明 PNG：
- 水蓝史莱姆（pet_slime）
- 翠绿/原色猫娘（pet_cat）
- 暗焰小恶魔（pet_devil）
- 织网蜘蛛娘（pet_spider）
并在深绿草地底色上输出验收总览图，确保零白底残留、零误伤白色服饰。
"""
import os
import sys
from collections import deque
from PIL import Image

ROOT = r"E:\workbuddy"
SRC_DIR = os.path.join(ROOT, "素材", "宠物素材")
OUT_DIR = os.path.join(ROOT, "game", "assets")
OUT_SIZE = 128
CONTENT_RATIO = 0.92
FILL = (0, 0, 0, 0)

PETS = [
    dict(key="slime",  file="史莱姆_待机攻击.jpg", prefix="pet_slime",  head_ratio=0.52, enclosed="lower",        y_cut=0.46),
    dict(key="cat",    file="猫娘_待机攻击.jpg",   prefix="pet_cat",    head_ratio=0.52, enclosed="outline_only", y_cut=0.40),
    dict(key="devil",  file="小恶魔_待机攻击.jpg", prefix="pet_devil",  head_ratio=0.46, enclosed="lower",        y_cut=0.42),
    dict(key="spider", file="蜘蛛娘_待机攻击.jpg", prefix="pet_spider", head_ratio=0.46, enclosed="spider_legs",  y_cut=0.62),
]

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def find_cuts(sheet_rgb, n_parts, axis="x"):
    w, h = sheet_rgb.size
    px = sheet_rgb.load()
    length = w if axis == "x" else h
    counts = []
    if axis == "x":
        for x in range(w):
            c = 0
            for y in range(0, h, 2):
                r, g, b = px[x, y]
                if min(r, g, b) < 238 or (max(r, g, b) - min(r, g, b)) > 14:
                    c += 1
            counts.append(c)
    else:
        for y in range(h):
            c = 0
            for x in range(0, w, 2):
                r, g, b = px[x, y]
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


def cutout_white_cell(cell_rgba, enclosed_mode="lower", y_cut=0.46):
    """外围泛洪去白底 + 按角色特征精准清理封闭纯白背景洞 + 2遍外轮廓反预乘去白边。"""
    cell = cell_rgba.copy()
    cw, ch = cell.size
    px = cell.load()
    seen = bytearray(cw * ch)
    q = deque()

    def is_white_bg(r, g, b, tol_min=228, tol_ch=18):
        mx, mn = max(r, g, b), min(r, g, b)
        return mn >= tol_min and (mx - mn) <= tol_ch

    for x in range(cw):
        for y in (0, ch - 1):
            r, g, b, _ = px[x, y]
            if is_white_bg(r, g, b) and not seen[y * cw + x]:
                seen[y * cw + x] = 1
                q.append((x, y))
    for y in range(ch):
        for x in (0, cw - 1):
            r, g, b, _ = px[x, y]
            if is_white_bg(r, g, b) and not seen[y * cw + x]:
                seen[y * cw + x] = 1
                q.append((x, y))
    while q:
        cx, cy = q.popleft()
        px[cx, cy] = FILL
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = cx + dx, cy + dy
            if 0 <= nx < cw and 0 <= ny < ch and not seen[ny * cw + nx]:
                rn, gn, bn, _ = px[nx, ny]
                if is_white_bg(rn, gn, bn):
                    seen[ny * cw + nx] = 1
                    q.append((nx, ny))

    # 精准清理封闭纯白背景洞
    ab = cell.getchannel("A").getbbox()
    if ab and enclosed_mode:
        y_min = ab[1] + int((ab[3] - ab[1]) * y_cut)
        seen_e = bytearray(cw * ch)
        for y in range(y_min, ab[3]):
            for x in range(ab[0], ab[2]):
                if seen_e[y * cw + x]:
                    continue
                r, g, b, a = px[x, y]
                if a == 0 or not is_white_bg(r, g, b, tol_min=222, tol_ch=18):
                    continue
                comp = []
                border_dark = 0
                border_total = 0
                strict_white = 0
                dq = deque([(x, y)])
                seen_e[y * cw + x] = 1
                while dq:
                    cx, cy = dq.popleft()
                    comp.append((cx, cy))
                    cr, cg, cb, _ = px[cx, cy]
                    if min(cr, cg, cb) >= 242 and (max(cr, cg, cb) - min(cr, cg, cb)) <= 10:
                        strict_white += 1
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        nx, ny = cx + dx, cy + dy
                        if 0 <= nx < cw and 0 <= ny < ch:
                            rn, gn, bn, an = px[nx, ny]
                            if an == 0:
                                continue
                            if not seen_e[ny * cw + nx] and is_white_bg(rn, gn, bn, tol_min=222, tol_ch=18):
                                seen_e[ny * cw + nx] = 1
                                dq.append((nx, ny))
                            elif not is_white_bg(rn, gn, bn, tol_min=222, tol_ch=18):
                                border_total += 1
                                if max(rn, gn, bn) < 115:
                                    border_dark += 1
                if len(comp) < 8:
                    continue
                should_clear = False
                if enclosed_mode == "lower":
                    # 史莱姆滴发间 / 小恶魔翅尾间：纯白占比高即清
                    if strict_white >= len(comp) * 0.35:
                        should_clear = True
                elif enclosed_mode == "spider_legs":
                    # 蜘蛛娘：仅清蛛腿区 y >= 62% 且纯白占比高，绝不伤白色上衣
                    if min(p[1] for p in comp) >= y_min and strict_white >= len(comp) * 0.45:
                        should_clear = True
                elif enclosed_mode == "outline_only":
                    # 猫娘：只清四边几乎全被深黑描边包围的纯白背景洞（如腋下/尾缝），绝不碰白肚皮/白爪子
                    if border_total > 0 and (border_dark / border_total) >= 0.72 and strict_white >= len(comp) * 0.50:
                        should_clear = True
                if should_clear:
                    for cx, cy in comp:
                        px[cx, cy] = FILL

    # 2 遍外轮廓反预乘去白边（仅处理无彩度亮灰白像素，不伤蓝水/紫焰/蛛网特效）
    for _ in range(2):
        orig = cell.copy()
        opx = orig.load()
        for y in range(ch):
            for x in range(cw):
                r, g, b, a = opx[x, y]
                if a == 0:
                    continue
                touch = False
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        nx, ny = x + dx, y + dy
                        if not (0 <= nx < cw and 0 <= ny < ch) or opx[nx, ny][3] == 0:
                            touch = True
                            break
                    if touch:
                        break
                if not touch:
                    continue
                mx, mn = max(r, g, b), min(r, g, b)
                if mn > 96 and (mx - mn) <= 28:
                    cov = max(0.0, min(1.0, (250.0 - mn) / (250.0 - 38.0)))
                    if cov < 0.08:
                        px[x, y] = FILL
                    else:
                        nr = int(max(24, min(255, (r - (1.0 - cov) * 255.0) / cov)))
                        ng = int(max(20, min(255, (g - (1.0 - cov) * 255.0) / cov)))
                        nb = int(max(24, min(255, (b - (1.0 - cov) * 255.0) / cov)))
                        px[x, y] = (nr, ng, nb, int(round(a * cov)))

    # 去极小孤立噪点
    seen2 = bytearray(cw * ch)
    for y in range(ch):
        for x in range(cw):
            if seen2[y * cw + x] or px[x, y][3] == 0:
                continue
            comp = []
            dq = deque([(x, y)])
            seen2[y * cw + x] = 1
            while dq:
                cx, cy = dq.popleft()
                comp.append((cx, cy))
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = cx + dx, cy + dy
                    if 0 <= nx < cw and 0 <= ny < ch and not seen2[ny * cw + nx] and px[nx, ny][3] > 0:
                        seen2[ny * cw + nx] = 1
                        dq.append((nx, ny))
            if len(comp) < 4:
                for cx, cy in comp:
                    px[cx, cy] = FILL
    return cell


def crop_pad(img, box):
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    canvas = Image.new("RGBA", (max(1, x1 - x0), max(1, y1 - y0)), FILL)
    W, H = img.size
    sx0, sy0, sx1, sy1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if sx1 > sx0 and sy1 > sy0:
        canvas.paste(img.crop((sx0, sy0, sx1, sy1)), (sx0 - x0, sy0 - y0))
    return canvas


def head_center_x(cell, box, y0, win_h, head_ratio):
    y_end = min(cell.height, y0 + int(win_h * head_ratio))
    sub = cell.getchannel("A").crop((box[0], y0, box[2], max(y0 + 1, y_end)))
    apx = sub.load()
    uw, uh = sub.size
    wsum = xsum = 0
    for yy in range(uh):
        for xx in range(uw):
            al = apx[xx, yy]
            if al > 60:
                wsum += al
                xsum += (box[0] + xx) * al
    return (xsum / wsum) if wsum > 0 else (box[0] + box[2]) * 0.5


def build_pet(cfg):
    path = os.path.join(SRC_DIR, cfg["file"])
    sheet = Image.open(path).convert("RGB")
    row_cuts = find_cuts(sheet, 2, axis="y")

    all_cells = []
    for r_idx, kind in enumerate(("idle", "atk")):
        strip = sheet.crop((0, row_cuts[r_idx], sheet.width, row_cuts[r_idx + 1]))
        col_cuts = find_cuts(strip, 4, axis="x")
        for c_idx in range(4):
            raw = strip.crop((col_cuts[c_idx], 0, col_cuts[c_idx + 1], strip.height)).convert("RGBA")
            cell = cutout_white_cell(raw, enclosed_mode=cfg["enclosed"], y_cut=cfg["y_cut"])
            bb = cell.getchannel("A").getbbox()
            if not bb:
                raise RuntimeError(f"Empty cell {cfg['key']} {kind} {c_idx}")
            all_cells.append((kind, c_idx, cell, bb))

    idle_heights = [bb[3] - bb[1] for kind, _, _, bb in all_cells if kind == "idle"]
    ref_h = max(idle_heights)
    scale = (OUT_SIZE * CONTENT_RATIO) / ref_h

    max_w_needed = 0
    centers = []
    for kind, c_idx, cell, bb in all_cells:
        y0_c, y1_c = bb[1], bb[3]
        cx = head_center_x(cell, bb, y0_c, y1_c - y0_c, cfg["head_ratio"])
        centers.append(cx)
        half_w = max(abs(bb[0] - cx), abs(bb[2] - cx))
        max_w_needed = max(max_w_needed, half_w * 2 + 8)
    if max_w_needed * scale > OUT_SIZE * 0.98:
        scale = (OUT_SIZE * 0.96) / max_w_needed

    out_imgs = {"idle": [], "atk": []}
    for (kind, c_idx, cell, bb), cx in zip(all_cells, centers):
        crop_w = int(round(OUT_SIZE / scale))
        crop_h = int(round(OUT_SIZE / scale))
        x0 = cx - crop_w / 2
        y1 = bb[3] + 2
        y0 = y1 - crop_h
        cropped = crop_pad(cell, (x0, y0, x0 + crop_w, y1))
        final = cropped.resize((OUT_SIZE, OUT_SIZE), Image.LANCZOS)
        out_path = os.path.join(OUT_DIR, f"{cfg['prefix']}_{kind}_{c_idx}.png")
        final.save(out_path)
        out_imgs[kind].append(final)
    print(f"  {cfg['key']}: idle 4帧 + atk 4帧 -> {cfg['prefix']}_*.png (scale={scale:.4f})")
    return out_imgs


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    cell_sz = 128
    pad = 6
    rows = len(PETS) * 2
    cols = 4
    prev = Image.new("RGBA", (cols * (cell_sz + pad) + pad, rows * (cell_sz + pad) + pad), (36, 92, 58, 255))
    for p_i, cfg in enumerate(PETS):
        imgs = build_pet(cfg)
        for k_i, kind in enumerate(("idle", "atk")):
            row = p_i * 2 + k_i
            for c_i, im in enumerate(imgs[kind]):
                prev.alpha_composite(im, (pad + c_i * (cell_sz + pad), pad + row * (cell_sz + pad)))
    prev_path = os.path.join(SRC_DIR, "_四宠草地白底验收.png")
    prev.save(prev_path)
    print(f"草地底色验收图已保存：{prev_path}")


if __name__ == "__main__":
    main()
