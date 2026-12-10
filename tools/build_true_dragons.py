# -*- coding: utf-8 -*-
"""
将 `素材/怪物素材/稀有怪原图/Blue_ice_dragon_sprite_sheet_10f7ca70.jpg`（4x2 蓝冰真龙）
精准切分、白底抠图（保留冰白腹鳞、爪尖与高亮冰瞳，仅抠除纯白底与翅/角/尾/腿间纯白空洞）、
按龙首 NCC 精确对齐至 224x224 RGBA，并基于连续色相映射精制对应的「赤焰红龙」真龙形态。

产物（共 16 帧，224x224 RGBA，头身严丝合缝零抖动，配合实机振翅同步浮空）：
  - game/assets/enemy_true_dragon_blue_0..7.png   冰霜真龙（8 帧振翅）
  - game/assets/enemy_true_dragon_red_0..7.png    赤焰真龙（8 帧振翅）
同步归档至 `素材/怪物素材/稀有怪原图/真龙形态成品帧/`。
"""
import shutil
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
RARE_DIR = ROOT / "素材" / "怪物素材" / "稀有怪原图"
SRC_SHEET = RARE_DIR / "Blue_ice_dragon_sprite_sheet_10f7ca70.jpg"
ARCH_DIR = RARE_DIR / "真龙形态成品帧"
ASSETS_DIR = ROOT / "game" / "assets"
TMP_DIR = ROOT / "_tmp"

OUT_SIZE = 224
SCALE = 0.324
# 龙首朝右，翅膀向左上/左下方大幅展开，因此将龙首锚定在画布偏右位置
TARGET_HEAD_X = 172.0
TARGET_HEAD_Y = 104.0


def split_sheet_4x2(path: Path):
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


def key_dragon_cell(rgb: np.ndarray) -> np.ndarray:
    """
    精准白底抠图：
    - 外部纯白漫水；
    - 仅抠除翼骨/龙角/龙尾/四肢间真正纯白空洞（蓝冰龙腹甲偏冰灰蓝 min_c<230，完全受保护！）；
    - 贴着轮廓外 2px 做中性抗锯齿去白边，确保暗墓地/草地无白框毛刺。
    """
    h, w, _ = rgb.shape
    rf = rgb[:, :, 0].astype(np.float32)
    gf = rgb[:, :, 1].astype(np.float32)
    bf = rgb[:, :, 2].astype(np.float32)
    min_c = np.minimum(np.minimum(rf, gf), bf)
    max_c = np.maximum(np.maximum(rf, gf), bf)
    chroma = max_c - min_c

    near_white = (min_c >= 238.0) & (chroma <= 15.0)
    bg = flood_exterior(near_white)

    # 封闭纯白背景空洞（如翅尖与龙角之间、前肢与后肢之间、盘角内孔）
    strict_white = (min_c >= 244.0) & (chroma <= 10.0) & (~bg)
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
        if len(comp) >= 45:
            ys_c = np.fromiter((p[0] for p in comp), dtype=np.int32)
            xs_c = np.fromiter((p[1] for p in comp), dtype=np.int32)
            if float(min_c[ys_c, xs_c].mean()) >= 247.0 and float(chroma[ys_c, xs_c].mean()) <= 7.5:
                pockets[ys_c, xs_c] = True

    bg_all = bg | pockets

    # 轮廓外 2px 抗锯齿去白边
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


def recolor_blue_to_red_dragon(rgba: np.ndarray) -> np.ndarray:
    """
    将冰霜蓝龙连续色相重映射到高阶「赤焰红龙」配色（与红龙娘色板高度统一）：
      - 亮青色翼膜 & 冰瞳（H 170..197°）-> 炽热橙金/烈焰翼膜（H 28° -> 10°）
      - 湛蓝龙鳞 & 盘角（H 197..232°）  -> 绯红/猩红龙鳞（H 4° -> 352°，暗部转酒红）
      - 暗黑蓝描边与炭角                -> 暖曜石深红黑描边（零发紫、零泛灰）
      - 冰白腹甲与利爪                  -> 暖象牙金白腹甲（保留全部明暗立体感）
    """
    out = rgba.copy()
    alpha = out[:, :, 3]
    vis = alpha > 0
    if not np.any(vis):
        return out

    rgb = out[:, :, :3].astype(np.float32) / 255.0
    r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]

    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    df = mx - mn
    v = mx
    s = np.where(mx > 1e-5, df / np.maximum(mx, 1e-5), 0.0)

    h = np.zeros_like(mx)
    nz = df > 1e-5
    mr = nz & (mx == r)
    mg = nz & (mx == g) & (~mr)
    mb = nz & (~mr) & (~mg)
    h[mr] = (60.0 * ((g[mr] - b[mr]) / np.maximum(df[mr], 1e-5))) % 360.0
    h[mg] = (60.0 * ((b[mg] - r[mg]) / np.maximum(df[mg], 1e-5)) + 120.0) % 360.0
    h[mb] = (60.0 * ((r[mb] - g[mb]) / np.maximum(df[mb], 1e-5)) + 240.0) % 360.0

    # 仅对冷色系像素（蓝/青/冷灰，H ∈ [155, 265]）做连续重映射，保留耳内原本的暖粉红
    is_cool = vis & (h >= 150.0) & (h <= 270.0)

    # 连续目标色相曲线（用分段线性插值，零断层！）
    #   H=172 (最亮冰青翼膜/眼) -> 34° (炽金橙)
    #   H=188 (青蓝翼膜主体)     -> 16° (烈焰橙红)
    #   H=200 (亮天蓝鳞高光)     -> 2°  (鲜红)
    #   H=212 (主钴蓝龙鳞)       -> 354° (猩绯红，贴合 enemy_dragon_red)
    #   H=228 (深蓝暗部/角)      -> 346° (暗酒红/赤曜石)
    #   H=250 (冷深紫灰)         -> 340° (暗赤褐)
    src_knots = np.array([150.0, 172.0, 188.0, 200.0, 212.0, 228.0, 250.0, 270.0], dtype=np.float32)
    # 用展开角（>360 代表过零点：394=34°, 376=16°, 362=2°, 354=354°, 346=346°）保证连续平滑
    dst_knots = np.array([400.0, 394.0, 376.0, 362.0, 354.0, 346.0, 342.0, 340.0], dtype=np.float32)
    h_new = np.interp(h, src_knots, dst_knots) % 360.0

    # 饱和度与明度精调：
    # 1. 翼膜区（H 170..195, 高亮）略提饱和、保持明快烈焰橙金
    # 2. 主鳞片区（H 195..228, S>=0.22）保持饱满赤红并微提亮度（红光视觉亮度略低于蓝青）
    # 3. 浅冰白腹甲（S < 0.22, V > 0.50）微转暖象牙米白（H ~ 36°, S ~ 0.14）
    # 4. 暗轮廓线（V < 0.28）降低饱和度转暖深黑褐红，绝不发红紫边
    is_belly = is_cool & (s < 0.22) & (v >= 0.45)
    is_wing_glow = is_cool & (h >= 170.0) & (h < 197.0) & (s >= 0.20) & (v >= 0.35)
    is_scale = is_cool & (h >= 197.0) & (h <= 235.0) & (s >= 0.22) & (v >= 0.25)
    is_dark = is_cool & (v < 0.28)

    s_new = s.copy()
    v_new = v.copy()

    # 翼膜橙金光感
    s_new = np.where(is_wing_glow, np.clip(s * 1.18 + 0.08, 0.0, 0.96), s_new)
    v_new = np.where(is_wing_glow, np.clip(v * 1.03, 0.0, 1.0), v_new)

    # 龙鳞饱满绯红
    s_new = np.where(is_scale, np.clip(s * 1.14 + 0.04, 0.0, 0.94), s_new)
    v_new = np.where(is_scale, np.clip(v * 1.06, 0.0, 0.96), v_new)

    # 暖象牙腹鳞与利爪（平滑过渡，不突兀）
    h_new = np.where(is_belly, 34.0, h_new)
    s_new = np.where(is_belly, np.clip(s * 0.95 + 0.03, 0.0, 0.22), s_new)
    v_new = np.where(is_belly, np.clip(v * 1.04, 0.0, 0.98), v_new)

    # 深墨线与炭黑盘角尖端
    s_new = np.where(is_dark, s * 0.55, s_new)

    # HSV -> RGB 矢量化还原
    c_val = v_new * s_new
    hp = h_new / 60.0
    x_val = c_val * (1.0 - np.abs(hp % 2.0 - 1.0))
    m_val = v_new - c_val

    r1 = np.zeros_like(v_new)
    g1 = np.zeros_like(v_new)
    b1 = np.zeros_like(v_new)

    k0 = (hp >= 0) & (hp < 1)
    k1 = (hp >= 1) & (hp < 2)
    k2 = (hp >= 2) & (hp < 3)
    k3 = (hp >= 3) & (hp < 4)
    k4 = (hp >= 4) & (hp < 5)
    k5 = (hp >= 5) & (hp <= 6)

    r1 = np.where(k0, c_val, np.where(k1, x_val, np.where(k4, x_val, np.where(k5, c_val, 0.0))))
    g1 = np.where(k0, x_val, np.where(k1, c_val, np.where(k2, c_val, np.where(k3, x_val, 0.0))))
    b1 = np.where(k2, x_val, np.where(k3, c_val, np.where(k4, c_val, np.where(k5, x_val, 0.0))))

    nr = np.clip((r1 + m_val) * 255.0, 0, 255)
    ng = np.clip((g1 + m_val) * 255.0, 0, 255)
    nb = np.clip((b1 + m_val) * 255.0, 0, 255)

    out[:, :, 0] = np.where(is_cool, nr, out[:, :, 0]).astype(np.uint8)
    out[:, :, 1] = np.where(is_cool, ng, out[:, :, 1]).astype(np.uint8)
    out[:, :, 2] = np.where(is_cool, nb, out[:, :, 2]).astype(np.uint8)
    out[alpha == 0, :3] = 0
    return out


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

    # 边界安全检查
    res_a = np.array(res_img)[:, :, 3] > 20
    ys, xs = np.where(res_a)
    if len(xs):
        x0, x1 = ox + int(xs.min()), ox + int(xs.max())
        y0, y1 = oy + int(ys.min()), oy + int(ys.max())
        if x0 < 0 or y0 < 0 or x1 >= OUT_SIZE or y1 >= OUT_SIZE:
            print(f"    [WARN] Edge touch: ({x0},{y0})..({x1},{y1})")
    return canvas


def main():
    cells = split_sheet_4x2(SRC_SHEET)

    # 在 F0 上定位龙首+盘角模板（位于右半区 x in [380..625], y in [220..440]）
    g0 = cells[0].mean(axis=2)
    # 精确裁剪 F0 龙首与吻部/盘角区域作为 NCC 刚体模板（高辨识度，不受翅膀摆动干扰）
    tx0, ty0, tx1, ty1 = 435, 255, 615, 425
    tmpl = g0[ty0:ty1, tx0:tx1]
    ref_cx = (tx0 + tx1) / 2.0
    ref_cy = (ty0 + ty1) / 2.0
    print(f"[Ref] Dragon head template center=({ref_cx:.1f},{ref_cy:.1f}) size={tx1-tx0}x{ty1-ty0}")

    blue_frames = []
    red_frames = []
    ARCH_DIR.mkdir(parents=True, exist_ok=True)

    total_bytes = 0
    for i, cell in enumerate(cells):
        cx, cy, sc = ncc_find(cell.mean(axis=2), tmpl, (310, 140, cell.shape[1], min(cell.shape[0], 620)))
        rgba_blue = key_dragon_cell(cell)
        rgba_red = recolor_blue_to_red_dragon(rgba_blue)

        im_b = place_aligned(rgba_blue, cx, cy, SCALE, TARGET_HEAD_X, TARGET_HEAD_Y)
        im_r = place_aligned(rgba_red, cx, cy, SCALE, TARGET_HEAD_X, TARGET_HEAD_Y)
        blue_frames.append(im_b)
        red_frames.append(im_r)

        fb = f"enemy_true_dragon_blue_{i}.png"
        fr = f"enemy_true_dragon_red_{i}.png"
        im_b.save(ASSETS_DIR / fb, format="PNG", optimize=True)
        im_r.save(ASSETS_DIR / fr, format="PNG", optimize=True)
        shutil.copy2(ASSETS_DIR / fb, ARCH_DIR / fb)
        shutil.copy2(ASSETS_DIR / fr, ARCH_DIR / fr)
        total_bytes += (ASSETS_DIR / fb).stat().st_size + (ASSETS_DIR / fr).stat().st_size
        print(f"  Dragon F{i}: head=({cx:.1f},{cy:.1f}) ncc={sc:.3f}")

    print(f"[Done] Exported 16 True Dragon frames (224x224 RGBA), total = {total_bytes / 1024:.1f} KB")

    # 生成 QA 总览图（暗墓地底 + 亮棋盘底，上下对比蓝冰真龙与赤焰红龙）
    cell_sz = 180
    pad = 8
    lh = 24
    w_qa = 8 * (cell_sz + pad) + pad
    h_qa = 4 * (cell_sz + lh + pad) + pad
    qa = Image.new("RGB", (w_qa, h_qa), (18, 16, 22))
    dr = ImageDraw.Draw(qa)

    chk = Image.new("RGB", (cell_sz, cell_sz), (220, 220, 225))
    cd = ImageDraw.Draw(chk)
    for yy in range(0, cell_sz, 12):
        for xx in range(0, cell_sz, 12):
            if ((xx // 12) + (yy // 12)) % 2 == 0:
                cd.rectangle([xx, yy, xx + 11, yy + 11], fill=(186, 186, 194))

    rows = [
        ("BLUE ICE DRAGON (DARK)", blue_frames, "dark"),
        ("RED FIRE DRAGON (DARK)", red_frames, "dark"),
        ("BLUE ICE DRAGON (CHECKER)", blue_frames, "checker"),
        ("RED FIRE DRAGON (CHECKER)", red_frames, "checker"),
    ]
    for ri, (title, frms, mode) in enumerate(rows):
        ry = pad + ri * (cell_sz + lh + pad)
        dr.text((pad + 4, ry + 4), title, fill=(246, 215, 140))
        for ci, im in enumerate(frms):
            fx = pad + ci * (cell_sz + pad)
            bg = Image.new("RGB", (cell_sz, cell_sz), (34, 24, 34)) if mode == "dark" else chk.copy()
            bd = ImageDraw.Draw(bg)
            hx = int(round(TARGET_HEAD_X * cell_sz / OUT_SIZE))
            hy = int(round(TARGET_HEAD_Y * cell_sz / OUT_SIZE))
            lc = (80, 56, 76) if mode == "dark" else (140, 140, 155)
            bd.line([(hx, 0), (hx, cell_sz)], fill=lc, width=1)
            bd.line([(0, hy), (cell_sz, hy)], fill=lc, width=1)
            th = im.resize((cell_sz, cell_sz), Image.Resampling.LANCZOS)
            bg.paste(th, (0, 0), th)
            qa.paste(bg, (fx, ry + lh))
            dr.text((fx + 4, ry + lh + 2), f"F{ci}", fill=(255, 225, 150) if mode == "dark" else (30, 30, 40))

    TMP_DIR.mkdir(parents=True, exist_ok=True)
    qa_path = TMP_DIR / "true_dragons_qa.png"
    qa.save(qa_path, optimize=True)
    shutil.copy2(qa_path, RARE_DIR / "_真龙形态_冰红双龙16帧验收.png")
    print(f"[QA] Saved {qa_path}")


if __name__ == "__main__":
    main()
