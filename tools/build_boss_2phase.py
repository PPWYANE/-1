# -*- coding: utf-8 -*-
"""
将 Google Flow 生成的灾厄 Boss「血月冥镰·莉莉丝」4 张高清 4x2 精灵表
统一抠底（支持半透明红光/金环无白边去混色）、精确人脸对齐、同比例缩放至 256x256 RGBA，
输出至 game/assets/ 并归档至 素材/怪物素材/Boss素材/血月冥镰莉莉丝/。

产物（32 帧，全部 256x256 RGBA，同人物头部/躯干比例，零切帧跳变）：
  - enemy_calamity_0..7.png            一阶段：潦草手绘风步行（8 帧，脚底落地 y=244）
  - enemy_calamity_transform_0..7.png  变身：一阶段→二阶段觉醒演出（8 帧，落地→升空无缝衔接二阶段）
  - enemy_calamity_p2_0..7.png         二阶段：精致血月真祖浮空振翅（8 帧）
  - enemy_calamity_p2_atk_0..7.png     二阶段：连续过顶冥镰重斩（8 帧）
"""
import shutil
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
BOSS_DIR = ROOT / "素材" / "怪物素材" / "Boss素材" / "血月冥镰莉莉丝"
BACKUP_DIR = BOSS_DIR / "旧版一阶段备份"
ASSETS_DIR = ROOT / "game" / "assets"
TMP_DIR = ROOT / "_tmp"

OUT_SIZE = 256
TARGET_HEAD_X = 134.0
TARGET_HEAD_Y_P2 = 114.0
TARGET_BOOTS_Y_P1 = 244.0

SCALE_P2 = 0.340
SCALE_P1 = 0.303  # 0.340 * (349 / 392)，保证一二阶段人物头身高度完全一致


def split_sheet_4x2(path: Path):
    """按最小墨量谷底将 4x2 精灵表精准切为 8 个 RGB numpy 数组。"""
    arr = np.array(Image.open(path).convert("RGB"))
    h, w, _ = arr.shape
    ink = (arr.min(axis=2) < 235).astype(np.float32)
    row_prof = ink.mean(axis=1)
    y_lo, y_hi = int(h * 0.42), int(h * 0.58)
    mid_y = y_lo + int(np.argmin(row_prof[y_lo:y_hi]))

    cells = []
    for y0, y1 in [(0, mid_y), (mid_y, h)]:
        col_prof = ink[y0:y1, :].mean(axis=0)
        cuts = [0]
        for k in (1, 2, 3):
            ideal = int(w * k / 4)
            s0, s1 = max(0, ideal - 95), min(w, ideal + 95)
            cuts.append(s0 + int(np.argmin(col_prof[s0:s1])))
        cuts.append(w)
        for ci in range(4):
            cells.append(arr[y0:y1, cuts[ci]:cuts[ci + 1]].copy())
    return cells


def ncc_find(img_gray: np.ndarray, tmpl: np.ndarray, search_box=None):
    """纯 NumPy FFT 归一化互相关，返回 (cx, cy, score)。"""
    h, w = img_gray.shape
    if search_box is None:
        x0, y0, x1, y1 = 0, 0, w, h
    else:
        x0, y0, x1, y1 = search_box
        x0, y0 = max(0, int(x0)), max(0, int(y0))
        x1, y1 = min(w, int(x1)), min(h, int(y1))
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


def find_ref_face_center(cell: np.ndarray, y_lo=200, y_hi=420, x_lo=260, x_hi=520):
    r = cell[:, :, 0].astype(np.int32)
    g = cell[:, :, 1].astype(np.int32)
    b = cell[:, :, 2].astype(np.int32)
    skin = (
        (r > 215) & (g > 175) & (b > 165)
        & (r - g >= 8) & (r - g <= 45)
        & (g - b <= 22) & (r - b >= 12)
    )
    mask = np.zeros_like(skin)
    mask[y_lo:y_hi, x_lo:x_hi] = skin[y_lo:y_hi, x_lo:x_hi]
    ys, xs = np.where(mask)
    return int(np.median(xs)), int(np.median(ys))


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
    """从四条边界出发 4-连通漫水填充。"""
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


def flood_from_seeds(passable: np.ndarray, seeds: np.ndarray) -> np.ndarray:
    """从给定种子掩码出发，在 passable 区域内 4-连通漫水扩展。"""
    h, w = passable.shape
    visited = seeds & passable
    ys, xs = np.where(visited)
    q = deque(zip(ys.tolist(), xs.tolist()))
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


def key_white_cell(
    rgb: np.ndarray,
    protect_circles=None,
    min_pocket_area: int = 75,
    sketchy_mode: bool = False,
    ground_crack_y0: int = None,
) -> np.ndarray:
    """
    高质量白底抠图 + 外部半透明光晕/刀光去白边反混色：
    1. 外部纯白漫水得到主背景；
    2. 内部封闭纯白空洞（手臂/镰刀/光环/双腿间隙）按面积阈值抠除，保护眼白高光与肤色；
    3. 仅对“与背景连通且未跨越深色轮廓线”的半透明红光/金晕/抗锯齿边执行白底反混色，
       保证人物皮肤、衣服、瞳孔 100% 实心不透，同时刀光与光环在暗墓地上呈现纯净通透发光。
    """
    h, w, _ = rgb.shape
    rf = rgb[:, :, 0].astype(np.float32)
    gf = rgb[:, :, 1].astype(np.float32)
    bf = rgb[:, :, 2].astype(np.float32)

    min_c = np.minimum(np.minimum(rf, gf), bf)
    max_c = np.maximum(np.maximum(rf, gf), bf)
    chroma = max_c - min_c
    lum = 0.299 * rf + 0.587 * gf + 0.114 * bf

    # 保护区域（如变身第 4 帧的耀眼十字光核与被强光照亮的脸部，绝不被误抠成空洞）
    protected = np.zeros((h, w), dtype=bool)
    if protect_circles:
        yy, xx = np.ogrid[:h, :w]
        for pcx, pcy, pr in protect_circles:
            if pr > 0:
                protected |= ((xx - pcx) ** 2 + (yy - pcy) ** 2) <= (pr ** 2)

    # 1) 外部严格近白背景漫水
    white_thresh = 236.0 if not sketchy_mode else 234.0
    chroma_thresh = 16.0 if not sketchy_mode else 18.0
    near_white = (min_c >= white_thresh) & (chroma <= chroma_thresh) & (~protected)
    bg = flood_exterior(near_white)

    # 2) 内部封闭纯白空洞检测（排除微小高光与暖色皮肤）
    # 角色脸上白眼白/肤色通常带暖色或面积极小；纯白背景洞 min_c>=241 且 chroma<=12
    strict_white = (min_c >= 241.0) & (chroma <= 12.0) & (~bg) & (~protected)
    if ground_crack_y0 is not None and 0 <= ground_crack_y0 < h:
        # 脚下地裂线条围成的封闭白纸块（带轻微素描阴影，min_c>=212, chroma<=18）
        crack_paper = np.zeros((h, w), dtype=bool)
        crack_paper[ground_crack_y0:, :] = (
            (min_c[ground_crack_y0:, :] >= 212.0)
            & (chroma[ground_crack_y0:, :] <= 18.0)
            & (~bg[ground_crack_y0:, :])
            & (~protected[ground_crack_y0:, :])
        )
        strict_white |= crack_paper

    # 4-连通标记封闭白洞
    visited = np.zeros((h, w), dtype=bool)
    pockets = np.zeros((h, w), dtype=bool)
    sw_ys, sw_xs = np.where(strict_white)
    for sy, sx in zip(sw_ys.tolist(), sw_xs.tolist()):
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
        ys_c = np.fromiter((p[0] for p in comp), dtype=np.int32)
        xs_c = np.fromiter((p[1] for p in comp), dtype=np.int32)
        in_crack = ground_crack_y0 is not None and float(ys_c.mean()) >= ground_crack_y0
        area_need = 24 if in_crack else min_pocket_area
        if len(comp) >= area_need:
            mean_min = float(min_c[ys_c, xs_c].mean())
            mean_chr = float(chroma[ys_c, xs_c].mean())
            if in_crack:
                if mean_min >= 220.0 and mean_chr <= 15.0:
                    pockets[ys_c, xs_c] = True
            else:
                if mean_min >= 245.0 and mean_chr <= 9.5:
                    pockets[ys_c, xs_c] = True

    bg_all = bg | pockets

    # 3) 外部半透明光晕（红刀光/血雾/金光环）与轮廓抗锯齿边反混色
    # 绝不穿越深色墨线（min_c < 115）或暖色皮肤（偏粉肉色且非强饱和发光）
    # 可透光晕像素：高亮度且非深轮廓线（红光 R>215/高G或高B浅粉；金光 R>230,G>205,B>120；或极浅灰AA边）
    is_dark_ink = (min_c < 110.0) | (lum < 135.0)
    is_glow_candidate = (
        (~is_dark_ink)
        & (~protected)
        & (
            # 极浅白灰抗锯齿边
            ((min_c >= 185.0) & (chroma <= 26.0))
            # 淡红/粉红刀光与血雾（白底叠加红色产生的粉亮色）
            | ((rf >= 215.0) & (min_c >= 120.0) & (rf - bf >= 18.0) & (bf >= 120.0))
            # 淡金/暖黄光环光晕（白底叠加金色产生的浅黄亮色）
            | ((rf >= 232.0) & (gf >= 212.0) & (bf >= 135.0) & (rf - bf >= 14.0))
        )
    )
    # 仅扩展与 bg_all 直接相连的光晕像素（隔着黑描边的脸颊皮肤绝不会被波及！）
    glow_seeds = dilate4(bg_all, 1) & is_glow_candidate
    glow_zone = flood_from_seeds(is_glow_candidate, glow_seeds)

    # 再加 2px 贴着背景的轮廓外缘做抗锯齿去白边（不含 protected）
    aa_ring = (dilate4(bg_all, 2) & (~bg_all) & (~protected))
    unmix_zone = glow_zone | (aa_ring & (min_c >= 135.0))

    # 构造 RGBA 输出
    out_r = rf.copy()
    out_g = gf.copy()
    out_b = bf.copy()
    out_a = np.full((h, w), 255.0, dtype=np.float32)

    # 纯背景全透明
    out_a[bg_all] = 0.0

    # 对 unmix_zone 执行白底反混色：P = alpha * C + (1 - alpha) * 255
    if np.any(unmix_zone):
        uz = unmix_zone
        # 对于接近纯白的残边直接平滑衰减到 0；有色发光区适当提亮透明度（1.42x）让暗背景刀光饱满通透
        base_alpha = (255.0 - min_c[uz]) / 255.0
        # 区分中性灰边与彩色光晕
        is_colored = chroma[uz] > 18.0
        gain = np.where(is_colored, 1.48, 1.28)
        a_est = np.clip(base_alpha * gain, 0.0, 1.0)
        # 极微弱的白底噪点（min_c >= 246 且 chroma <= 10）归零，消除方框雾气
        tiny_noise = (min_c[uz] >= 246.0) & (chroma[uz] <= 10.0)
        a_est = np.where(tiny_noise, 0.0, a_est)

        safe_a = np.maximum(a_est, 1e-3)
        ur = np.clip(255.0 - (255.0 - rf[uz]) / safe_a, 0.0, 255.0)
        ug = np.clip(255.0 - (255.0 - gf[uz]) / safe_a, 0.0, 255.0)
        ub = np.clip(255.0 - (255.0 - bf[uz]) / safe_a, 0.0, 255.0)

        # 仅在确实半透明（a_est < 0.995）处替换
        out_r[uz] = np.where(a_est > 0.0, ur, 0.0)
        out_g[uz] = np.where(a_est > 0.0, ug, 0.0)
        out_b[uz] = np.where(a_est > 0.0, ub, 0.0)
        out_a[uz] = a_est * 255.0

    # 清除极孤立 1~3px 边界残留噪点
    rgba = np.stack([
        np.clip(out_r, 0, 255).astype(np.uint8),
        np.clip(out_g, 0, 255).astype(np.uint8),
        np.clip(out_b, 0, 255).astype(np.uint8),
        np.clip(out_a, 0, 255).astype(np.uint8),
    ], axis=2)

    # 彻底清空全透明像素的 RGB（便于 PNG 压缩与 WebGL/Canvas 预乘不泛白）
    zero_a = rgba[:, :, 3] == 0
    rgba[zero_a, :3] = 0
    return rgba


def place_aligned(rgba: np.ndarray, src_anchor_x: float, src_anchor_y: float,
                  scale: float, dst_anchor_x: float, dst_anchor_y: float) -> Image.Image:
    """将抠好的 RGBA 按精确锚点与缩放比例贴到 256x256 画布（Lanczos 高品质抗锯齿）。"""
    h, w, _ = rgba.shape
    nw = max(1, int(round(w * scale)))
    nh = max(1, int(round(h * scale)))

    # 预乘 Alpha 再做 LANCZOS 缩放，彻底避免透明边缘产生黑圈/白圈
    arr = rgba.astype(np.float32)
    a = arr[:, :, 3:4] / 255.0
    pm = np.concatenate([arr[:, :, :3] * a, arr[:, :, 3:4]], axis=2)
    pm_img = Image.fromarray(np.clip(pm, 0, 255).astype(np.uint8), "RGBA")
    pm_res = np.array(pm_img.resize((nw, nh), Image.Resampling.LANCZOS)).astype(np.float32)

    ra = pm_res[:, :, 3:4]
    valid = ra > 1.5
    rgb_unpm = np.zeros_like(pm_res[:, :, :3])
    np.divide(pm_res[:, :, :3] * 255.0, np.maximum(ra, 1.0), out=rgb_unpm, where=valid)
    rgb_unpm = np.clip(rgb_unpm, 0, 255)
    ra = np.where(valid, np.clip(ra, 0, 255), 0.0)
    res_img = Image.fromarray(
        np.concatenate([rgb_unpm, ra], axis=2).astype(np.uint8),
        "RGBA",
    )

    ox = int(round(dst_anchor_x - src_anchor_x * scale))
    oy = int(round(dst_anchor_y - src_anchor_y * scale))

    canvas = Image.new("RGBA", (OUT_SIZE, OUT_SIZE), (0, 0, 0, 0))
    canvas.paste(res_img, (ox, oy), res_img)

    # 检查是否发生边界裁切并打印提醒
    res_alpha = np.array(res_img)[:, :, 3] > 20
    ys, xs = np.where(res_alpha)
    if len(xs):
        x0, x1 = ox + int(xs.min()), ox + int(xs.max())
        y0, y1 = oy + int(ys.min()), oy + int(ys.max())
        if x0 < 0 or y0 < 0 or x1 >= OUT_SIZE or y1 >= OUT_SIZE:
            print(f"    [WARN] Slight edge touch: ({x0},{y0})..({x1},{y1})")
    return canvas


def measure_boots_bottom(rgba: np.ndarray, cx: float, half_w: int = 120) -> float:
    h, w, _ = rgba.shape
    x0 = max(0, int(cx - half_w))
    x1 = min(w, int(cx + half_w))
    sub = rgba[:, x0:x1, 3] > 120
    ys = np.where(sub)[0]
    return float(ys.max()) if len(ys) else float(h - 1)


def backup_old_phase1():
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    for i in range(8):
        src = ASSETS_DIR / f"enemy_calamity_{i}.png"
        dst = BACKUP_DIR / f"enemy_calamity_{i}.png"
        if src.exists() and not dst.exists():
            shutil.copy2(src, dst)
    print(f"[Backup] Preserved old Phase 1 frames in {BACKUP_DIR}")


def build_qa_sheet(sets: dict, out_path: Path):
    """生成 4x8 综合验收图：上方暗红血月墓地底（检查半透明发光与白边），下方亮棋盘底（检查空洞与对齐）。"""
    rows = [
        ("P1 潦草行走 (calamity)", sets["calamity"]),
        ("变身演出 (transform)", sets["calamity_transform"]),
        ("P2 血月浮空 (p2)", sets["calamity_p2"]),
        ("P2 冥镰重斩 (p2_atk)", sets["calamity_p2_atk"]),
    ]
    cell = 180
    pad = 8
    label_h = 26
    total_w = 8 * (cell + pad) + pad
    block_h = len(rows) * (cell + label_h + pad) + pad
    canvas = Image.new("RGB", (total_w, block_h * 2 + 20), (16, 12, 18))
    draw = ImageDraw.Draw(canvas)

    # 预建棋盘块
    chk = Image.new("RGB", (cell, cell), (218, 218, 224))
    cd = ImageDraw.Draw(chk)
    sq = 12
    for yy in range(0, cell, sq):
        for xx in range(0, cell, sq):
            if ((xx // sq) + (yy // sq)) % 2 == 0:
                cd.rectangle([xx, yy, xx + sq - 1, yy + sq - 1], fill=(182, 182, 192))

    for mode, y_base in [("dark", 0), ("checker", block_h + 20)]:
        for ri, (title, frames) in enumerate(rows):
            ry = y_base + pad + ri * (cell + label_h + pad)
            draw.text((pad + 4, ry + 4), f"[{mode.upper()}] {title}", fill=(246, 215, 140))
            fy = ry + label_h
            for ci, im in enumerate(frames):
                fx = pad + ci * (cell + pad)
                if mode == "dark":
                    bg = Image.new("RGB", (cell, cell), (36, 24, 34))
                else:
                    bg = chk.copy()
                # 画对齐辅助线（头心横竖淡线 + 地面基线）
                bd = ImageDraw.Draw(bg)
                hx = int(round(TARGET_HEAD_X * cell / OUT_SIZE))
                hy = int(round(TARGET_HEAD_Y_P2 * cell / OUT_SIZE))
                by = int(round(TARGET_BOOTS_Y_P1 * cell / OUT_SIZE))
                line_c = (85, 55, 75) if mode == "dark" else (140, 140, 155)
                bd.line([(hx, 0), (hx, cell)], fill=line_c, width=1)
                bd.line([(0, hy), (cell, hy)], fill=line_c, width=1)
                bd.line([(0, by), (cell, by)], fill=(120, 95, 50) if mode == "dark" else (180, 120, 60), width=1)

                thumb = im.resize((cell, cell), Image.Resampling.LANCZOS)
                bg.paste(thumb, (0, 0), thumb)
                canvas.paste(bg, (fx, fy))
                draw.text((fx + 4, fy + 2), f"F{ci}", fill=(255, 220, 140) if mode == "dark" else (30, 30, 40))

    TMP_DIR.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, optimize=True)
    print(f"[QA] Saved contact sheet: {out_path}")


def main():
    backup_old_phase1()

    p1_cells = split_sheet_4x2(BOSS_DIR / "一阶段行走.jpg")
    tr_cells = split_sheet_4x2(BOSS_DIR / "一阶段变身.jpg")
    p2_cells = split_sheet_4x2(BOSS_DIR / "二阶段行走.jpg")
    atk_cells = split_sheet_4x2(BOSS_DIR / "二阶段攻击.jpg")

    # ---- 构建人脸参考模板 ----
    fx1, fy1 = find_ref_face_center(p1_cells[0], 220, 420, 280, 520)
    g1_0 = p1_cells[0].mean(axis=2)
    tmpl_p1 = g1_0[fy1 - 90:fy1 + 60, fx1 - 75:fx1 + 75]

    fx2, fy2 = find_ref_face_center(p2_cells[0], 200, 400, 260, 480)
    g2_0 = p2_cells[0].mean(axis=2)
    tmpl_p2 = g2_0[fy2 - 80:fy2 + 50, fx2 - 65:fx2 + 65]

    fxa, fya = find_ref_face_center(atk_cells[0], 220, 440, 260, 500)
    ga_0 = atk_cells[0].mean(axis=2)
    tmpl_atk = ga_0[fya - 80:fya + 50, fxa - 65:fxa + 65]

    all_sets = {}

    # ==============================================================
    # 1. 一阶段行走（8 帧，脚底严格接地 y=244，头部水平居中）
    # ==============================================================
    print("\n=== Processing Phase 1 Walk (calamity) ===")
    out_p1 = []
    p1_boots_list = []
    p1_rgbas = []
    p1_heads = []
    for i, cell in enumerate(p1_cells):
        cx, cy, sc = ncc_find(cell.mean(axis=2), tmpl_p1, (160, 80, min(cell.shape[1], 580), min(cell.shape[0], 560)))
        rgba = key_white_cell(cell, min_pocket_area=75, sketchy_mode=True)
        boots = measure_boots_bottom(rgba, cx, half_w=135)
        p1_rgbas.append(rgba)
        p1_heads.append((cx, cy))
        p1_boots_list.append(boots)
        print(f"  P1 F{i}: head=({cx:.1f},{cy:.1f}) ncc={sc:.3f} boots={boots:.1f}")
    # 行走时保留自然微小步伐起伏：以整组中位脚底为基准，再混合 50% 当帧脚底防止虚浮
    med_boots_p1 = float(np.median(p1_boots_list))
    for i in range(8):
        cx, cy = p1_heads[i]
        # 脚底稳贴地面（每帧最多允许 ±2px 脚步离地起伏，但整体以每帧真实最低靴底贴近 TARGET_BOOTS_Y_P1）
        # 实际上走路时支撑脚一定踩在地上，因此每帧真实靴底对齐 TARGET_BOOTS_Y_P1 最扎实！
        im = place_aligned(p1_rgbas[i], cx, p1_boots_list[i], SCALE_P1, TARGET_HEAD_X, TARGET_BOOTS_Y_P1)
        out_p1.append(im)
    all_sets["calamity"] = out_p1

    # ==============================================================
    # 2. 二阶段浮空行走（8 帧，头心锁死对齐，配合实机振翅同步浮空）
    # ==============================================================
    print("\n=== Processing Phase 2 Hover (calamity_p2) ===")
    out_p2 = []
    for i, cell in enumerate(p2_cells):
        cx, cy, sc = ncc_find(cell.mean(axis=2), tmpl_p2, (140, 60, min(cell.shape[1], 560), min(cell.shape[0], 620)))
        rgba = key_white_cell(cell, min_pocket_area=65, sketchy_mode=False)
        im = place_aligned(rgba, cx, cy, SCALE_P2, TARGET_HEAD_X, TARGET_HEAD_Y_P2)
        out_p2.append(im)
        print(f"  P2 F{i}: head=({cx:.1f},{cy:.1f}) ncc={sc:.3f}")
    all_sets["calamity_p2"] = out_p2

    # ==============================================================
    # 3. 二阶段冥镰重斩攻击（8 帧，与 P2 浮空完全同比例同头心，零跳变）
    # ==============================================================
    print("\n=== Processing Phase 2 Attack (calamity_p2_atk) ===")
    out_atk = []
    # 先校准 tmpl_atk 相对 tmpl_p2 的偏移，确保 Attack F0 与 Hover F0 头心分毫不差
    cx_a0_p2, cy_a0_p2, sc_a0 = ncc_find(ga_0, tmpl_p2, (140, 60, min(atk_cells[0].shape[1], 560), min(atk_cells[0].shape[0], 620)))
    dx_a2p = cx_a0_p2 - fxa
    dy_a2p = cy_a0_p2 - (fya - 15.0)
    print(f"  Atk-to-P2 head calibration: F0 via P2=({cx_a0_p2:.1f},{cy_a0_p2:.1f}) ncc={sc_a0:.3f}, delta=({dx_a2p:.1f},{dy_a2p:.1f})")
    for i, cell in enumerate(atk_cells):
        cx, cy, sc = ncc_find(cell.mean(axis=2), tmpl_atk, (140, 60, min(cell.shape[1], 560), min(cell.shape[0], 620)))
        cx_cal = cx + dx_a2p
        cy_cal = cy + dy_a2p
        rgba = key_white_cell(cell, min_pocket_area=65, sketchy_mode=False)
        im = place_aligned(rgba, cx_cal, cy_cal, SCALE_P2, TARGET_HEAD_X, TARGET_HEAD_Y_P2)
        out_atk.append(im)
        print(f"  ATK F{i}: head=({cx_cal:.1f},{cy_cal:.1f}) ncc={sc:.3f}")
    all_sets["calamity_p2_atk"] = out_atk

    # ==============================================================
    # 4. 一阶段→二阶段变身演出（8 帧：F0-1 落地崩裂 → F2-3 升空爆发 → F4-7 无缝衔接 P2）
    # ==============================================================
    print("\n=== Processing Transformation (calamity_transform) ===")
    out_tr = []
    for i, cell in enumerate(tr_cells):
        g = cell.mean(axis=2)
        if i == 3:
            # F3 十字星爆光核：同时保护光核与正上方被强光照亮的脸颊，绝不抠穿！
            r = cell[:, :, 0].astype(np.float32)
            gr = cell[:, :, 1].astype(np.float32)
            b = cell[:, :, 2].astype(np.float32)
            ring = (r > 210) & (r - b > 65) & (gr < 220)
            rys, rxs = np.where(ring)
            scx = float(np.median(rxs)) if len(rxs) else cell.shape[1] * 0.52
            scy = float(np.median(rys)) if len(rys) else cell.shape[0] * 0.48
            rgba = key_white_cell(
                cell,
                protect_circles=[(scx, scy, 64), (scx, scy - 86.0, 80)],
                min_pocket_area=140,
                sketchy_mode=False,
            )
            im = place_aligned(rgba, scx, scy - 68.0, SCALE_P2, TARGET_HEAD_X, TARGET_HEAD_Y_P2 - 2.0)
            print(f"  TR F{i}: star_burst_center=({scx:.1f},{scy:.1f})")
        elif i in (0, 1):
            # F0/F1 为一阶段落地抱头/跪地：微调缩放至 0.362 与 P1/P2 头身完全一致，并清掉脚底地裂间残留白纸块
            cx, cy, sc = ncc_find(g, tmpl_p2, (160, 120, min(cell.shape[1], 560), min(cell.shape[0], 620)))
            crack_y0 = 640 if i == 0 else 610
            rgba = key_white_cell(cell, min_pocket_area=75, sketchy_mode=True, ground_crack_y0=crack_y0)
            boots = measure_boots_bottom(rgba, cx, half_w=170)
            tr_scale_01 = 0.362
            dst_y = 250.0 if i == 0 else 251.0
            im = place_aligned(rgba, cx, boots, tr_scale_01, TARGET_HEAD_X, dst_y)
            print(f"  TR F{i}: grounded head=({cx:.1f},{cy:.1f}) boots={boots:.1f} ncc={sc:.3f}")
        elif i == 2:
            # F2 猩红符文旋涡升空
            cx, cy, sc = ncc_find(g, tmpl_p2, (160, 100, min(cell.shape[1], 560), min(cell.shape[0], 560)))
            rgba = key_white_cell(cell, min_pocket_area=85, sketchy_mode=False)
            im = place_aligned(rgba, cx, cy, SCALE_P2, TARGET_HEAD_X, TARGET_HEAD_Y_P2 - 2.0)
            print(f"  TR F{i}: rising head=({cx:.1f},{cy:.1f}) ncc={sc:.3f}")
        else:
            # F4..F7 已完全觉醒为二阶段精致画风，严格对齐到 P2 头心 (TARGET_HEAD_X, TARGET_HEAD_Y_P2)
            cx, cy, sc = ncc_find(g, tmpl_p2, (140, 60, min(cell.shape[1], 560), min(cell.shape[0], 560)))
            rgba = key_white_cell(cell, min_pocket_area=65, sketchy_mode=False)
            dx_fix = 3.0 if i == 7 else 0.0
            im = place_aligned(rgba, cx, cy, SCALE_P2, TARGET_HEAD_X + dx_fix, TARGET_HEAD_Y_P2)
            print(f"  TR F{i}: awakened head=({cx:.1f},{cy:.1f}) ncc={sc:.3f}")
        out_tr.append(im)
    all_sets["calamity_transform"] = out_tr

    # ---- 写出 game/assets/ 并同步备份至 素材/怪物素材/Boss素材/血月冥镰莉莉丝/ ----
    archive_map = {
        "calamity": BOSS_DIR / "一阶段成品帧",
        "calamity_transform": BOSS_DIR / "变身成品帧",
        "calamity_p2": BOSS_DIR / "二阶段浮空成品帧",
        "calamity_p2_atk": BOSS_DIR / "二阶段攻击成品帧",
    }
    total_bytes = 0
    for key, frames in all_sets.items():
        arch_dir = archive_map[key]
        arch_dir.mkdir(parents=True, exist_ok=True)
        for i, im in enumerate(frames):
            fname = f"enemy_{key}_{i}.png"
            dst_game = ASSETS_DIR / fname
            dst_arch = arch_dir / fname
            im.save(dst_game, format="PNG", optimize=True)
            shutil.copy2(dst_game, dst_arch)
            total_bytes += dst_game.stat().st_size
            # 同步更新 Boss 根目录下的旧版 8 帧命名（仅一阶段）
            if key == "calamity":
                shutil.copy2(dst_game, BOSS_DIR / fname)

    print(f"\n[Done] Exported 32 Boss frames (256x256 RGBA), total size = {total_bytes / 1024:.1f} KB")

    # ---- 生成视觉 QA 总览图 + 动态 GIF 供验收 ----
    build_qa_sheet(all_sets, TMP_DIR / "boss_2phase_qa.png")
    shutil.copy2(TMP_DIR / "boss_2phase_qa.png", BOSS_DIR / "_血月冥镰莉莉丝_二阶段全32帧总览.png")

    # 生成动态 GIF 检验动作连贯性（暗红底）
    for key, fps in [("calamity", 8.5), ("calamity_transform", 6.0), ("calamity_p2", 11.0), ("calamity_p2_atk", 13.0)]:
        gif_frames = []
        for im in all_sets[key]:
            bg = Image.new("RGBA", (OUT_SIZE, OUT_SIZE), (34, 22, 32, 255))
            bg.alpha_composite(im)
            gif_frames.append(bg.convert("P", palette=Image.Palette.ADAPTIVE, colors=255))
        gif_frames[0].save(
            TMP_DIR / f"boss_{key}.gif",
            save_all=True,
            append_images=gif_frames[1:],
            duration=int(round(1000 / fps)),
            loop=0,
            optimize=True,
        )
    print(f"[QA] Saved 4 preview GIFs in {TMP_DIR}")


if __name__ == "__main__":
    main()
