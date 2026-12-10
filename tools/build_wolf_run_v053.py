# -*- coding: utf-8 -*-
"""
将双臂自然交替摆动的 4x2 高清精灵表 `素材/宠物素材/御三家/苍翠狼娘/奔跑_双臂交替修正.jpg`
精准切分、修正 F4 右侧多出的半只灰爪残影、白底抠图（保留银白发色/白毛手套/眼白高光）、
按 NCC 人脸中心对齐并精确匹配 `pet_wolf_idle_0.png` 的头身比例与脚底基线（y=120），
输出 8 帧 128x128 RGBA 至 `game/assets/enemy_wolf_0..7.png`。
"""
import shutil
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
WOLF_DIR = ROOT / "素材" / "宠物素材" / "御三家" / "苍翠狼娘"
SRC_SHEET = WOLF_DIR / "奔跑_双臂交替修正.jpg"
BACKUP_DIR = WOLF_DIR / "旧版16帧奔跑备份"
OUT_ARCH = WOLF_DIR / "新版8帧奔跑成品"
ASSETS_DIR = ROOT / "game" / "assets"
TMP_DIR = ROOT / "_tmp"

OUT_SIZE = 128
# 基准 2720 宽对应的缩放为 0.156；脚本会按原图实际宽度自动折算，保证与 pet_wolf_idle_0.png（高 111px）严丝合缝
BASE_REF_W = 2720.0
BASE_SCALE = 0.156
TARGET_FACE_X = 71.0
TARGET_BOOTS_Y = 120.0
# 跑步 4 相位自然腾空起伏（F0/4 落地=0, F1/5 压低过步=+1.0, F2/6 蹬离高抬膝=-1.5, F3/7 腾空伸展=-3.0）
PHASE_BOUNCE_Y = [0.0, 1.0, -1.5, -3.0, 0.0, 1.0, -1.5, -3.0]


def split_sheet_4x2(path: Path):
    arr = np.array(Image.open(path).convert("RGB"))
    h, w, _ = arr.shape
    ink = (arr.min(axis=2) < 235).astype(np.float32)
    row_prof = ink.mean(axis=1)
    y_lo, y_hi = int(h * 0.42), int(h * 0.58)
    mid_y = y_lo + int(np.argmin(row_prof[y_lo:y_hi]))

    search_r = max(35, int(w * 0.035))
    cells = []
    for y0, y1 in [(0, mid_y), (mid_y, h)]:
        col_prof = ink[y0:y1, :].mean(axis=0)
        cuts = [0]
        for k in (1, 2, 3):
            ideal = int(w * k / 4)
            s0, s1 = max(0, ideal - search_r), min(w, ideal + search_r)
            cuts.append(s0 + int(np.argmin(col_prof[s0:s1])))
        cuts.append(w)
        for ci in range(4):
            cells.append(arr[y0:y1, cuts[ci]:cuts[ci + 1]].copy())
    return cells, w


def clean_f4_extra_paw(cell: np.ndarray) -> np.ndarray:
    """精准擦除 F4 白色近手前拳右侧多余的半只灰爪（严格沿白拳黑描边外缘切割，零损白拳轮廓）。"""
    h, w, _ = cell.shape
    if w != 290 or h < 350:
        # 若尺寸不同，按比例缩放坐标
        sx, sy = w / 290.0, h / 382.0
    else:
        sx, sy = 1.0, 1.0
    # 白拳黑描边最外缘曲线（已通过 4x 像素网格逐像素核对）
    poly_pts = [
        (241, 180), (244, 196), (250, 206), (251, 217),
        (249, 226), (244, 234), (240, 240), (240, 250),
        (289, 250), (289, 180),
    ]
    scaled = [(int(round(px * sx)), int(round(py * sy))) for px, py in poly_pts]
    mask_img = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask_img).polygon(scaled, fill=255)
    m = np.array(mask_img) > 128
    out = cell.copy()
    out[m] = (255, 255, 255)
    return out


def ncc_find(img_gray: np.ndarray, tmpl: np.ndarray, search_box=None):
    h, w = img_gray.shape
    if search_box is None:
        x0, y0, x1, y1 = 0, 0, w, h
    else:
        x0 = max(0, int(search_box[0]))
        y0 = max(0, int(search_box[1]))
        x1 = min(w, int(search_box[2]))
        y1 = min(h, int(search_box[3]))
    sub = img_gray[y0:y1, x0:x1].astype(np.float64)
    th, tw = tmpl.shape
    sh, sw = sub.shape
    t = tmpl.astype(np.float64) - tmpl.mean()
    t_norm = np.sqrt((t * t).sum()) + 1e-6
    fh = 1 << (sh + th - 1).bit_length()
    fw = 1 << (sw + tw - 1).bit_length()
    F_sub = np.fft.rfft2(sub, (fh, fw))
    F_sub2 = np.fft.rfft2(sub * sub, (fh, fw))
    F_t = np.fft.rfft2(t[::-1, ::-1], (fh, fw))
    F_1 = np.fft.rfft2(np.ones((th, tw), dtype=np.float64), (fh, fw))
    num = np.fft.irfft2(F_sub * F_t, (fh, fw))[th - 1:sh, tw - 1:sw]
    s1 = np.fft.irfft2(F_sub * F_1, (fh, fw))[th - 1:sh, tw - 1:sw]
    s2 = np.fft.irfft2(F_sub2 * F_1, (fh, fw))[th - 1:sh, tw - 1:sw]
    var = np.maximum(s2 - (s1 * s1) / (th * tw), 1e-6)
    ncc = num / (np.sqrt(var) * t_norm)
    idx = np.unravel_index(np.argmax(ncc), ncc.shape)
    return x0 + idx[1] + tw / 2.0, y0 + idx[0] + th / 2.0, float(ncc[idx])


def dilate4(mask: np.ndarray, iters: int = 1) -> np.ndarray:
    m = mask.copy()
    for _ in range(iters):
        n = m.copy()
        n[1:, :] |= m[:-1, :]
        n[:-1, :] |= m[1:, :]
        n[:, 1:] |= m[:, :-1]
        n[:, :-1] |= m[:, 1:]
        m = n
    return m


def flood_exterior(passable: np.ndarray) -> np.ndarray:
    h, w = passable.shape
    visited = np.zeros((h, w), dtype=bool)
    q = deque()
    for x in range(w):
        if passable[0, x] and not visited[0, x]:
            visited[0, x] = True
            q.append((0, x))
        if passable[h - 1, x] and not visited[h - 1, x]:
            visited[h - 1, x] = True
            q.append((h - 1, x))
    for y in range(1, h - 1):
        if passable[y, 0] and not visited[y, 0]:
            visited[y, 0] = True
            q.append((y, 0))
        if passable[y, w - 1] and not visited[y, w - 1]:
            visited[y, w - 1] = True
            q.append((y, w - 1))
    while q:
        y, x = q.popleft()
        if y > 0 and passable[y - 1, x] and not visited[y - 1, x]:
            visited[y - 1, x] = True
            q.append((y - 1, x))
        if y + 1 < h and passable[y + 1, x] and not visited[y + 1, x]:
            visited[y + 1, x] = True
            q.append((y + 1, x))
        if x > 0 and passable[y, x - 1] and not visited[y, x - 1]:
            visited[y, x - 1] = True
            q.append((y, x - 1))
        if x + 1 < w and passable[y, x + 1] and not visited[y, x + 1]:
            visited[y, x + 1] = True
            q.append((y, x + 1))
    return visited


def key_wolf_cell(rgb: np.ndarray, head_cx: float, head_cy: float, res_ratio: float) -> np.ndarray:
    h, w, _ = rgb.shape
    rf = rgb[:, :, 0].astype(np.float32)
    gf = rgb[:, :, 1].astype(np.float32)
    bf = rgb[:, :, 2].astype(np.float32)
    min_c = np.minimum(np.minimum(rf, gf), bf)
    max_c = np.maximum(np.maximum(rf, gf), bf)
    chroma = max_c - min_c

    # 保护头部与双白毛袖口，避免误抠高光
    yy, xx = np.ogrid[:h, :w]
    rx = 145.0 * res_ratio
    ry = 155.0 * res_ratio
    head_protect = (((xx - head_cx) / rx) ** 2 + ((yy - (head_cy - 30.0 * res_ratio)) / ry) ** 2) <= 1.0

    near_white = (min_c >= 238.0) & (chroma <= 15.0)
    bg = flood_exterior(near_white)

    # 封闭纯白背景空洞（围巾与发尾、手臂与躯干、双腿间隙）
    min_area = max(18, int(round(90 * res_ratio * res_ratio)))
    strict_white = (min_c >= 245.0) & (chroma <= 9.0) & (~bg) & (~head_protect)
    visited = np.zeros((h, w), dtype=bool)
    pockets = np.zeros((h, w), dtype=bool)
    ys, xs = np.where(strict_white)
    for sy, sx in zip(ys.tolist(), xs.tolist()):
        if visited[sy, sx]:
            continue
        comp = []
        q = deque([(sy, sx)])
        visited[sy, sx] = True
        while q:
            cy, cx = q.popleft()
            comp.append((cy, cx))
            if cy > 0 and strict_white[cy - 1, cx] and not visited[cy - 1, cx]:
                visited[cy - 1, cx] = True
                q.append((cy - 1, cx))
            if cy + 1 < h and strict_white[cy + 1, cx] and not visited[cy + 1, cx]:
                visited[cy + 1, cx] = True
                q.append((cy + 1, cx))
            if cx > 0 and strict_white[cy, cx - 1] and not visited[cy, cx - 1]:
                visited[cy, cx - 1] = True
                q.append((cy, cx - 1))
            if cx + 1 < w and strict_white[cy, cx + 1] and not visited[cy, cx + 1]:
                visited[cy, cx + 1] = True
                q.append((cy, cx + 1))
        if len(comp) >= min_area:
            ys_c = np.fromiter((p[0] for p in comp), dtype=np.int32)
            xs_c = np.fromiter((p[1] for p in comp), dtype=np.int32)
            if float(min_c[ys_c, xs_c].mean()) >= 248.0 and float(chroma[ys_c, xs_c].mean()) <= 7.0:
                pockets[ys_c, xs_c] = True

    bg_all = bg | pockets

    aa_ring = dilate4(bg_all, 2) & (~bg_all)
    unmix = aa_ring & (min_c >= 145.0) & (chroma <= 24.0)

    out_r = rf.copy()
    out_g = gf.copy()
    out_b = bf.copy()
    out_a = np.full((h, w), 255.0, dtype=np.float32)
    out_a[bg_all] = 0.0

    if np.any(unmix):
        a_est = np.clip(((255.0 - min_c[unmix]) / 255.0) * 1.25, 0.0, 1.0)
        a_est = np.where((min_c[unmix] >= 246.0) & (chroma[unmix] <= 10.0), 0.0, a_est)
        safe_a = np.maximum(a_est, 1e-3)
        out_r[unmix] = np.where(a_est > 0, np.clip(255.0 - (255.0 - rf[unmix]) / safe_a, 0, 255), 0)
        out_g[unmix] = np.where(a_est > 0, np.clip(255.0 - (255.0 - gf[unmix]) / safe_a, 0, 255), 0)
        out_b[unmix] = np.where(a_est > 0, np.clip(255.0 - (255.0 - bf[unmix]) / safe_a, 0, 255), 0)
        out_a[unmix] = a_est * 255.0

    rgba = np.stack([
        np.clip(out_r, 0, 255).astype(np.uint8),
        np.clip(out_g, 0, 255).astype(np.uint8),
        np.clip(out_b, 0, 255).astype(np.uint8),
        np.clip(out_a, 0, 255).astype(np.uint8),
    ], axis=2)
    rgba[rgba[:, :, 3] == 0, :3] = 0
    return rgba


def place_aligned(rgba: np.ndarray, src_x: float, src_y: float,
                  scale: float, dst_x: float, dst_y: float) -> Image.Image:
    h, w, _ = rgba.shape
    nw = max(1, int(round(w * scale)))
    nh = max(1, int(round(h * scale)))

    arr = rgba.astype(np.float32)
    a = arr[:, :, 3:4] / 255.0
    pm = np.concatenate([arr[:, :, :3] * a, arr[:, :, 3:4]], axis=2)
    pm_res = np.array(
        Image.fromarray(np.clip(pm, 0, 255).astype(np.uint8), "RGBA").resize((nw, nh), Image.Resampling.LANCZOS)
    ).astype(np.float32)

    ra = pm_res[:, :, 3:4]
    valid = ra > 1.5
    rgb_unpm = np.zeros_like(pm_res[:, :, :3])
    np.divide(pm_res[:, :, :3] * 255.0, np.maximum(ra, 1.0), out=rgb_unpm, where=valid)
    res_img = Image.fromarray(
        np.concatenate([np.clip(rgb_unpm, 0, 255), np.where(valid, np.clip(ra, 0, 255), 0.0)], axis=2).astype(np.uint8),
        "RGBA",
    )

    ox = int(round(dst_x - src_x * scale))
    oy = int(round(dst_y - src_y * scale))
    canvas = Image.new("RGBA", (OUT_SIZE, OUT_SIZE), (0, 0, 0, 0))
    canvas.paste(res_img, (ox, oy), res_img)
    return canvas


def main():
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    cells, sheet_w = split_sheet_4x2(SRC_SHEET)
    res_ratio = sheet_w / BASE_REF_W
    scale = BASE_SCALE / res_ratio
    print(f"[Src] {SRC_SHEET.name}: width={sheet_w}, res_ratio={res_ratio:.4f}, scale={scale:.4f}")

    # 精准清理 F4 右侧多出的半只灰爪
    cells[4] = clean_f4_extra_paw(cells[4])

    # 在 F0 上定位脸部中心与模板
    c0 = cells[0]
    r0, g0, b0 = c0[:, :, 0].astype(int), c0[:, :, 1].astype(int), c0[:, :, 2].astype(int)
    s0 = (r0 > 210) & (g0 > 170) & (b0 > 150) & (r0 - b0 > 14) & (r0 - g0 < 48)
    s0[int(c0.shape[0] * 0.56):, :] = False
    y0, x0 = np.where(s0)
    fx0, fy0 = int(np.median(x0)), int(np.median(y0))
    gray0 = c0.mean(axis=2)
    ty0 = max(0, int(fy0 - 110 * res_ratio))
    ty1 = min(c0.shape[0], int(fy0 + 70 * res_ratio))
    tx0 = max(0, int(fx0 - 95 * res_ratio))
    tx1 = min(c0.shape[1], int(fx0 + 95 * res_ratio))
    tmpl = gray0[ty0:ty1, tx0:tx1]

    heads, rgbas, boots_list = [], [], []
    for i, cell in enumerate(cells):
        ch, cw = cell.shape[:2]
        cx, cy, sc = ncc_find(
            cell.mean(axis=2), tmpl,
            (int(cw * 0.22), int(ch * 0.06), int(cw * 0.96), int(ch * 0.72)),
        )
        rgba = key_wolf_cell(cell, cx, cy, res_ratio)
        a_ys = np.where(rgba[:, :, 3] > 120)[0]
        boots = float(a_ys.max())
        heads.append((cx, cy))
        rgbas.append(rgba)
        boots_list.append(boots)
        print(f"  Wolf Run F{i}: head=({cx:.1f},{cy:.1f}) ncc={sc:.3f} boots={boots:.1f} h2b={boots-cy:.1f}")

    base_h2b = 0.5 * ((boots_list[0] - heads[0][1]) + (boots_list[4] - heads[4][1]))
    base_head_y = TARGET_BOOTS_Y - base_h2b * scale
    print(f"  Base head_y={base_head_y:.2f} (idle head_y=56.0)")

    OUT_ARCH.mkdir(parents=True, exist_ok=True)
    frames = []
    for i in range(8):
        cx, cy = heads[i]
        dst_y = base_head_y + PHASE_BOUNCE_Y[i]
        im = place_aligned(rgbas[i], cx, cy, scale, TARGET_FACE_X, dst_y)
        frames.append(im)
        fname = f"enemy_wolf_{i}.png"
        im.save(ASSETS_DIR / fname, format="PNG", optimize=True)
        shutil.copy2(ASSETS_DIR / fname, OUT_ARCH / fname)

    for i in range(8, 16):
        stale = ASSETS_DIR / f"enemy_wolf_{i}.png"
        if stale.exists():
            stale.unlink()

    # 生成 QA 对照验收图（左起：现役 IDLE + 修复后 8 帧奔跑）
    idle0 = Image.open(ASSETS_DIR / "pet_wolf_idle_0.png").convert("RGBA")
    all_imgs = [("IDLE", idle0)] + [(f"RUN F{i}", f) for i, f in enumerate(frames)]
    cell_sz = 144
    pad = 8
    w_qa = len(all_imgs) * (cell_sz + pad) + pad
    h_qa = 2 * (cell_sz + 26 + pad) + pad
    qa = Image.new("RGB", (w_qa, h_qa), (22, 26, 24))
    dr = ImageDraw.Draw(qa)

    chk = Image.new("RGB", (cell_sz, cell_sz), (222, 222, 226))
    cd = ImageDraw.Draw(chk)
    for yy in range(0, cell_sz, 12):
        for xx in range(0, cell_sz, 12):
            if ((xx // 12) + (yy // 12)) % 2 == 0:
                cd.rectangle([xx, yy, xx + 11, yy + 11], fill=(188, 188, 196))

    for ri, mode in enumerate(["grass", "checker"]):
        ry = pad + ri * (cell_sz + 26 + pad)
        for ci, (lbl, im) in enumerate(all_imgs):
            fx = pad + ci * (cell_sz + pad)
            dr.text((fx + 4, ry + 4), lbl, fill=(220, 245, 220))
            bg = Image.new("RGB", (cell_sz, cell_sz), (48, 92, 62)) if mode == "grass" else chk.copy()
            bd = ImageDraw.Draw(bg)
            by = int(round(TARGET_BOOTS_Y * cell_sz / OUT_SIZE))
            hy = int(round(56.0 * cell_sz / OUT_SIZE))
            bd.line([(0, by), (cell_sz, by)], fill=(255, 210, 90), width=1)
            bd.line([(0, hy), (cell_sz, hy)], fill=(120, 220, 160), width=1)
            th = im.resize((cell_sz, cell_sz), Image.Resampling.NEAREST)
            bg.paste(th, (0, 0), th)
            qa.paste(bg, (fx, ry + 22))

    TMP_DIR.mkdir(parents=True, exist_ok=True)
    qa_path = TMP_DIR / "wolf_run_fixed_qa.png"
    qa.save(qa_path, optimize=True)
    shutil.copy2(qa_path, WOLF_DIR / "_苍翠狼娘_新版8帧奔跑验收.png")
    print(f"[QA] Saved {qa_path}")


if __name__ == "__main__":
    main()
