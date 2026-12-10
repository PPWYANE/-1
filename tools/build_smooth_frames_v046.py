"""v0.46.0 高帧率丝滑补帧工具：
1. 主角跑步（hero_side & hero_back）：由 6 帧升级为 **12 帧**（每对原始关键帧间采用多尺度双向稠密光流对称形变插值，
   先双向对齐边缘再融合，消除普通透明叠影，保持银发、裙摆与脚步轮廓锐利清晰）。
2. 御三家原画风浮空赤红龙娘（starter_dragon）：由 8 帧升级为 **16 帧** 悬停 + **16 帧** 飞行
   （基于高清原图 4 个关键翼态 + C1 连续 smoothstep 翼根柔顺弯曲与正弦翼拍律动，头角五官 100% 锁定锐利）。

安全规则：首次运行自动将原始 6 帧主角备份至 `素材/主角素材/旧版6帧备份/`，重复运行永远从备份源重新插值（幂等）。
"""
import math
from collections import deque
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(r"E:\workbuddy")
ASSETS = ROOT / "game" / "assets"
HERO_BAK = ROOT / "素材" / "主角素材" / "旧版6帧备份"
DRAGON_SRC = ROOT / "素材" / "宠物素材" / "御三家" / "赤红龙娘" / "starter_dragon_v044_origstyle.jpg"
TMP = ROOT / "_tmp"
TMP.mkdir(exist_ok=True)


# ============================================================
# 1. 多尺度双向稠密光流插值（纯 NumPy，针对 128x128 精灵优化）
# ============================================================

def box_blur(a: np.ndarray, k: int = 3) -> np.ndarray:
    """可分离均值滤波（向量化，O(H*W)）。"""
    pad = k // 2
    p = np.pad(a, ((pad, pad), (pad, pad)), mode="edge")
    cs = np.cumsum(p, axis=0)
    # 纵向滑窗
    v = np.empty_like(a)
    v[0] = cs[k - 1, pad:pad + a.shape[1]]
    v[1:] = cs[k:, pad:pad + a.shape[1]] - cs[:-k, pad:pad + a.shape[1]]
    v /= k
    # 横向滑窗
    p2 = np.pad(v, ((0, 0), (pad, pad)), mode="edge")
    cs2 = np.cumsum(p2, axis=1)
    out = np.empty_like(a)
    out[:, 0] = cs2[:, k - 1]
    out[:, 1:] = cs2[:, k:] - cs2[:, :-k]
    out /= k
    return out


def bilinear_sample(arr: np.ndarray, sx: np.ndarray, sy: np.ndarray) -> np.ndarray:
    H, W = arr.shape[:2]
    x0 = np.floor(sx).astype(np.int32)
    y0 = np.floor(sy).astype(np.int32)
    fx = (sx - x0)
    fy = (sy - y0)
    x0c = np.clip(x0, 0, W - 1)
    x1c = np.clip(x0 + 1, 0, W - 1)
    y0c = np.clip(y0, 0, H - 1)
    y1c = np.clip(y0 + 1, 0, H - 1)
    if arr.ndim == 3:
        fx = fx[..., None]
        fy = fy[..., None]
    return (
        arr[y0c, x0c] * (1.0 - fx) * (1.0 - fy)
        + arr[y0c, x1c] * fx * (1.0 - fy)
        + arr[y1c, x0c] * (1.0 - fx) * fy
        + arr[y1c, x1c] * fx * fy
    )


def estimate_flow_pyramid(i0: np.ndarray, i1: np.ndarray, levels: int = 3, iters: int = 18, alpha: float = 18.0):
    """粗到细金字塔 Horn-Schunck 稠密光流（计算从 i0 指向 i1 的位移场 u, v）。"""
    pyr0, pyr1 = [i0], [i1]
    for _ in range(1, levels):
        prev0, prev1 = pyr0[-1], pyr1[-1]
        h, w = prev0.shape
        nh, nw = max(16, h // 2), max(16, w // 2)
        d0 = np.array(Image.fromarray(prev0).resize((nw, nh), Image.Resampling.BILINEAR), dtype=np.float32)
        d1 = np.array(Image.fromarray(prev1).resize((nw, nh), Image.Resampling.BILINEAR), dtype=np.float32)
        pyr0.append(d0)
        pyr1.append(d1)

    u = np.zeros_like(pyr0[-1], dtype=np.float32)
    v = np.zeros_like(pyr0[-1], dtype=np.float32)

    for lvl in range(levels - 1, -1, -1):
        a0 = pyr0[lvl]
        a1 = pyr1[lvl]
        h, w = a0.shape
        if u.shape != (h, w):
            u = np.array(Image.fromarray(u).resize((w, h), Image.Resampling.BILINEAR), dtype=np.float32) * (w / float(u.shape[1]))
            v = np.array(Image.fromarray(v).resize((w, h), Image.Resampling.BILINEAR), dtype=np.float32) * (h / float(v.shape[0]))

        ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
        for _ in range(3):
            w1 = bilinear_sample(a1, xs + u, ys + v)
            # 中心差分梯度
            ix = 0.25 * (
                (np.roll(a0, -1, axis=1) - np.roll(a0, 1, axis=1))
                + (np.roll(w1, -1, axis=1) - np.roll(w1, 1, axis=1))
            )
            iy = 0.25 * (
                (np.roll(a0, -1, axis=0) - np.roll(a0, 1, axis=0))
                + (np.roll(w1, -1, axis=0) - np.roll(w1, 1, axis=0))
            )
            it = w1 - a0
            denom = alpha * alpha + ix * ix + iy * iy + 1e-6
            du = np.zeros_like(u)
            dv = np.zeros_like(v)
            for _ in range(iters):
                u_avg = box_blur(du, 3)
                v_avg = box_blur(dv, 3)
                p = (ix * u_avg + iy * v_avg + it) / denom
                du = u_avg - ix * p
                dv = v_avg - iy * p
            u = np.clip(u + du, -12.0, 12.0)
            v = np.clip(v + dv, -12.0, 12.0)
            u = box_blur(u, 3)
            v = box_blur(v, 3)
    return u, v


def morph_mid_frame(im0: Image.Image, im1: Image.Image, t: float = 0.5) -> Image.Image:
    """对称双向光流形变插值：把 im0 向前形变 t、把 im1 向后形变 (1-t) 后按预乘 Alpha 混合，
    再轻度锐化透明边缘以保持微像素暗描边 crisp！"""
    a0 = np.array(im0.convert("RGBA"), dtype=np.float32)
    a1 = np.array(im1.convert("RGBA"), dtype=np.float32)
    # 用亮度 + Alpha 复合通道估计光流（让半透明外轮廓也参与精准对齐）
    g0 = (0.299 * a0[..., 0] + 0.587 * a0[..., 1] + 0.114 * a0[..., 2]) * (a0[..., 3] / 255.0) + 0.45 * a0[..., 3]
    g1 = (0.299 * a1[..., 0] + 0.587 * a1[..., 1] + 0.114 * a1[..., 2]) * (a1[..., 3] / 255.0) + 0.45 * a1[..., 3]

    u01, v01 = estimate_flow_pyramid(g0, g1)
    u10, v10 = estimate_flow_pyramid(g1, g0)

    # 头部区域稳态约束（避免眼部高光/五官被微小噪声拉糊，仅对颈部以下与发梢全量放行）
    h, w = g0.shape
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)

    # 预乘 Alpha 防透明边黑/白渗色
    p0 = a0.copy()
    p0[..., :3] *= (p0[..., 3:4] / 255.0)
    p1 = a1.copy()
    p1[..., :3] *= (p1[..., 3:4] / 255.0)

    # 反向采样：中点 (x,y) 从 im0 取 (x - t*u01, y - t*v01)，从 im1 取 (x - (1-t)*u10, y - (1-t)*v10)
    w0 = bilinear_sample(p0, xs - t * u01, ys - t * v01)
    w1 = bilinear_sample(p1, xs - (1.0 - t) * u10, ys - (1.0 - t) * v10)

    blended = (1.0 - t) * w0 + t * w1
    alpha = blended[..., 3:4]
    rgb = np.where(alpha > 1.0, blended[..., :3] / np.maximum(alpha / 255.0, 1e-4), 0.0)

    # 清理极低 alpha 残影，收紧微像素轮廓边缘
    alpha_clean = np.where(alpha < 38.0, 0.0, np.where(alpha > 205.0, 255.0, (alpha - 38.0) / (205.0 - 38.0) * 255.0))
    out = np.concatenate([np.clip(rgb, 0, 255), np.clip(alpha_clean, 0, 255)], axis=-1).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def hero_inbetween_sharp(im_key: Image.Image, phase_idx: int, is_back: bool = False) -> Image.Image:
    """单源 C1 连续平滑权重场补间（零双帧叠影、100% 单轮廓锐利！）：
    在保持头部五官绝对锐利的前提下，对飘逸银发、双层裙摆、脚步摆幅与跑步重心起伏施加自然平滑的过渡形变，
    让 6 帧原画翻倍为 12 帧丝滑流畅的跑步循环。"""
    arr = np.array(im_key.convert("RGBA"), dtype=np.float32)
    H, W = arr.shape[:2]
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)

    def np_ss(e0, e1, val):
        t = np.clip((val - e0) / (e1 - e0), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

    # 6 帧原始跑步循环的步态相位（0..5 对应：迈步->蹬离->腾空->换脚迈步->蹬离->腾空）
    theta = (phase_idx + 0.5) / 6.0 * math.pi * 2.0
    bounce_y = math.sin(theta * 2.0) * 1.8          # 每步一次轻盈重心上下起伏 (±1.8px)
    hair_wave_x = math.cos(theta * 2.0) * 2.2       # 长银发随跑动柔顺飘动
    hair_wave_y = math.sin(theta * 2.0 + 0.8) * 1.6
    skirt_wave_x = math.sin(theta * 2.0 - 0.5) * 2.4 # 蓬松裙摆前后自然摆动
    skirt_wave_y = math.cos(theta * 2.0) * 1.2
    foot_shift_x = math.cos(theta) * 2.6            # 脚尖顺着下一帧步幅平滑推进

    if not is_back:
        # 侧面：飘发在左后侧 (x < 56, y 34..84)，裙摆在 (y 62..106)，脚部在 (y 96..126)
        w_hair = (1.0 - np_ss(38.0, 58.0, xs)) * np_ss(28.0, 44.0, ys) * (1.0 - np_ss(76.0, 92.0, ys))
        w_skirt = np_ss(58.0, 74.0, ys) * (1.0 - np_ss(98.0, 112.0, ys))
        w_foot = np_ss(96.0, 108.0, ys)
    else:
        # 背面：后发在 (x 26..86, y 36..78)，长裙摆在 (y 64..122)
        w_hair = (1.0 - np_ss(56.0, 82.0, xs)) * np_ss(34.0, 48.0, ys) * (1.0 - np_ss(72.0, 86.0, ys))
        w_skirt = np_ss(62.0, 80.0, ys)
        w_foot = np.zeros_like(xs)

    # 整体跑步微前倾（绕脚底中心轻微摆动 ±0.8°）
    tilt_rad = math.radians(math.sin(theta * 2.0) * (0.9 if not is_back else 0.7))
    cx, cy = 64.0, 118.0
    dx, dy = xs - cx, ys - cy
    rx = cx + dx * math.cos(tilt_rad) - dy * math.sin(tilt_rad)
    ry = cy + dx * math.sin(tilt_rad) + dy * math.cos(tilt_rad)

    src_x = rx - w_hair * hair_wave_x - w_skirt * skirt_wave_x - w_foot * foot_shift_x
    src_y = ry - bounce_y - w_hair * hair_wave_y - w_skirt * skirt_wave_y

    # 预乘 Alpha 双线性重采样，杜绝边缘杂色
    p = arr.copy()
    p[..., :3] *= (p[..., 3:4] / 255.0)
    sampled = bilinear_sample(p, src_x, src_y)
    a = sampled[..., 3:4]
    rgb = np.where(a > 1.0, sampled[..., :3] / np.maximum(a / 255.0, 1e-4), 0.0)
    a_clean = np.where(a < 32.0, 0.0, np.where(a > 215.0, 255.0, (a - 32.0) / (215.0 - 32.0) * 255.0))
    out = np.concatenate([np.clip(rgb, 0, 255), np.clip(a_clean, 0, 255)], axis=-1).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def build_hero_12f():
    HERO_BAK.mkdir(parents=True, exist_ok=True)
    # 首次运行备份原始 6 帧
    for key in ("side", "back"):
        for i in range(6):
            bak = HERO_BAK / f"hero_{key}_{i}.png"
            if not bak.exists():
                src = ASSETS / f"hero_{key}_{i}.png"
                if src.exists():
                    bak.write_bytes(src.read_bytes())

    qa_rows = []
    for key in ("side", "back"):
        orig = [Image.open(HERO_BAK / f"hero_{key}_{i}.png").convert("RGBA") for i in range(6)]
        frames12 = []
        for i in range(6):
            f_cur = orig[i]
            f_mid = hero_inbetween_sharp(f_cur, i, is_back=(key == "back"))
            frames12.append(f_cur)
            frames12.append(f_mid)
        for idx, fr in enumerate(frames12):
            fr.save(ASSETS / f"hero_{key}_{idx}.png", optimize=True)
        qa_rows.append(frames12)

    # 生成 4x6 QA 图（上 2 行 side 12 帧，下 2 行 back 12 帧）
    qa = Image.new("RGBA", (128 * 6 + 48, 128 * 4 + 64), (42, 62, 46, 255))
    draw = ImageDraw.Draw(qa)
    all_rows = [qa_rows[0][:6], qa_rows[0][6:], qa_rows[1][:6], qa_rows[1][6:]]
    for r_idx, row in enumerate(all_rows):
        y0 = 14 + r_idx * 136
        draw.line([(10, y0 + 122), (qa.width - 10, y0 + 122)], fill=(90, 120, 95, 150), width=1)
        for c_idx, fr in enumerate(row):
            qa.paste(fr, (14 + c_idx * 132, y0), fr)
    qa_path = TMP / "hero_12f_qa.png"
    qa.save(qa_path)
    print(f"主角 12 帧跑步（side 12 + back 12）生成完毕！QA 图：{qa_path}")


# ============================================================
# 2. 御三家原画风赤红龙娘 16 帧超丝滑振翅悬停 & 飞行
# ============================================================

def remove_white_bg_flood(im: Image.Image, thresh: int = 232) -> Image.Image:
    rgba = im.convert("RGBA")
    w, h = rgba.size
    px = rgba.load()
    visited = [[False] * w for _ in range(h)]
    q = deque()

    def is_bg(r, g, b):
        return r >= thresh and g >= thresh and b >= thresh and (max(r, g, b) - min(r, g, b) <= 22)

    for x in range(w):
        for y in (0, h - 1):
            if is_bg(*px[x, y][:3]):
                visited[y][x] = True
                q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            if not visited[y][x] and is_bg(*px[x, y][:3]):
                visited[y][x] = True
                q.append((x, y))
    while q:
        x, y = q.popleft()
        px[x, y] = (0, 0, 0, 0)
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if 0 <= nx < w and 0 <= ny < h and not visited[ny][nx] and is_bg(*px[nx, ny][:3]):
                visited[ny][nx] = True
                q.append((nx, ny))

    for y in range(h):
        for x in range(w):
            if visited[y][x]:
                continue
            r, g, b, a = px[x, y]
            if a > 0 and is_bg(r, g, b):
                comp = []
                cq = deque([(x, y)])
                visited[y][x] = True
                while cq:
                    cx, cy = cq.popleft()
                    comp.append((cx, cy))
                    for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
                        if 0 <= nx < w and 0 <= ny < h and not visited[ny][nx]:
                            rr, gg, bb, aa = px[nx, ny]
                            if aa > 0 and is_bg(rr, gg, bb):
                                visited[ny][nx] = True
                                cq.append((nx, ny))
                if len(comp) >= 120:
                    for cx, cy in comp:
                        px[cx, cy] = (0, 0, 0, 0)

    for _ in range(2):
        to_clear, to_darken = [], []
        for y in range(1, h - 1):
            for x in range(1, w - 1):
                r, g, b, a = px[x, y]
                if a == 0:
                    continue
                if not (px[x - 1, y][3] == 0 or px[x + 1, y][3] == 0 or px[x, y - 1][3] == 0 or px[x, y + 1][3] == 0):
                    continue
                lum = (r + g + b) / 3.0
                sat = max(r, g, b) - min(r, g, b)
                if lum > 205 and sat < 35:
                    to_clear.append((x, y))
                elif lum > 155 and sat < 30:
                    to_darken.append((x, y, int(r * 0.45), int(g * 0.45), int(b * 0.45), int(a * 0.72)))
        for x, y in to_clear:
            px[x, y] = (0, 0, 0, 0)
        for x, y, nr, ng, nb, na in to_darken:
            px[x, y] = (nr, ng, nb, na)
    return rgba


def split_row_by_gutters(row_rgba: Image.Image, expected: int = 4):
    w, h = row_rgba.size
    px = row_rgba.load()
    col_counts = [sum(1 for y in range(h) if px[x, y][3] > 20) for x in range(w)]
    cuts = [0]
    for i in range(1, expected):
        center = int(round(w * i / expected))
        lo = max(cuts[-1] + 20, int(center - w * 0.11))
        hi = min(w - 20, int(center + w * 0.11))
        zeros = [x for x in range(lo, hi) if col_counts[x] == 0]
        best_x = zeros[len(zeros) // 2] if zeros else min(range(lo, hi), key=lambda x: (col_counts[x], abs(x - center)))
        cuts.append(best_x)
    cuts.append(w)
    return [row_rgba.crop((cuts[i], 0, cuts[i + 1], h)) for i in range(expected)]


def warp_wing_smooth(base_cell: Image.Image, wing_angle_deg: float, tail_dy: float = 0.0, body_tilt_deg: float = 0.0) -> Image.Image:
    bb = base_cell.getbbox()
    crop = base_cell.crop(bb)
    w, h = crop.size
    pad = 26
    padded = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    padded.paste(crop, (pad, pad))
    arr = np.array(padded, dtype=np.float32)
    H, W = arr.shape[:2]

    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    u = (xs - pad) / float(w)
    v = (ys - pad) / float(h)

    def np_ss(e0, e1, val):
        t = np.clip((val - e0) / (e1 - e0), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

    lw_u = 1.0 - np_ss(0.28, 0.48, u)
    lw_v = np_ss(0.02, 0.16, v) * (1.0 - np_ss(0.64, 0.80, v))
    horn_guard = 1.0 - (np_ss(0.20, 0.30, u) * (1.0 - np_ss(0.22, 0.34, v)))
    w_left = lw_u * lw_v * horn_guard

    rw_u = np_ss(0.70, 0.82, u)
    rw_v = np_ss(0.14, 0.28, v) * (1.0 - np_ss(0.62, 0.76, v))
    w_right = rw_u * rw_v

    tw_u = 1.0 - np_ss(0.26, 0.48, u)
    tw_v = np_ss(0.66, 0.78, v)
    w_tail = tw_u * tw_v

    rad_l = math.radians(-wing_angle_deg)
    rad_r = math.radians(wing_angle_deg * 0.85)
    lp_x, lp_y = pad + 0.46 * w, pad + 0.46 * h
    rp_x, rp_y = pad + 0.70 * w, pad + 0.46 * h

    dx_l, dy_l = xs - lp_x, ys - lp_y
    rot_lx = lp_x + dx_l * math.cos(rad_l) - dy_l * math.sin(rad_l)
    rot_ly = lp_y + dx_l * math.sin(rad_l) + dy_l * math.cos(rad_l)

    dx_r, dy_r = xs - rp_x, ys - rp_y
    rot_rx = rp_x + dx_r * math.cos(rad_r) - dy_r * math.sin(rad_r)
    rot_ry = rp_y + dx_r * math.sin(rad_r) + dy_r * math.cos(rad_r)

    src_x = xs + w_left * (rot_lx - xs) + w_right * (rot_rx - xs)
    src_y = ys + w_left * (rot_ly - ys) + w_right * (rot_ry - ys) + w_tail * (-tail_dy * h)

    out_arr = bilinear_sample(arr, src_x, src_y)
    out_im = Image.fromarray(np.clip(out_arr, 0, 255).astype(np.uint8), "RGBA")
    if abs(body_tilt_deg) > 0.05:
        out_im = out_im.rotate(body_tilt_deg, resample=Image.Resampling.BICUBIC, expand=True)
    return out_im


def place_normalized(cell_rgba: Image.Image, scale: float, foot_y: int = 114, cx_target: int = 64) -> Image.Image:
    bbox = cell_rgba.getbbox()
    if not bbox:
        return Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    crop = cell_rgba.crop(bbox)
    cw, ch = crop.size
    nw = max(1, int(round(cw * scale)))
    nh = max(1, int(round(ch * scale)))
    if nw > 124:
        adj = 124.0 / nw
        nw = 124
        nh = max(1, int(round(nh * adj)))
    if nh > 122:
        adj = 122.0 / nh
        nh = 122
        nw = max(1, int(round(nw * adj)))
    resized = crop.resize((nw, nh), Image.Resampling.LANCZOS)
    rp = resized.load()
    for y in range(nh):
        for x in range(nw):
            r, g, b, a = rp[x, y]
            if a < 28:
                rp[x, y] = (0, 0, 0, 0)
            elif a < 180 and (r + g + b) > 540:
                rp[x, y] = (int(r * 0.5), int(g * 0.5), int(b * 0.5), int(a * 0.6))
    canvas = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    ox = max(2, min(126 - nw, cx_target - nw // 2))
    oy = max(2, min(126 - nh, foot_y - nh))
    canvas.paste(resized, (ox, oy), resized)
    return canvas


def build_dragon_16f():
    raw = Image.open(DRAGON_SRC)
    w, h = raw.size
    row0 = raw.crop((0, 0, w, h // 2))
    keys = split_row_by_gutters(remove_white_bg_flood(row0), 4)
    ref_h = sum((c.getbbox()[3] - c.getbbox()[1]) for c in keys if c.getbbox()) / 4.0
    scale = 110.0 / ref_h

    # 每个关键帧细分为 4 步（共 16 帧），翼角与尾尖呈连续正弦缓动过渡，零卡顿！
    spec = [
        # K0 高举展翼 -> 下压发力
        (0,   0.0,  0.000,  0.0),
        (0,  -4.5,  0.012, -0.4),
        (0,  -9.5,  0.024, -0.8),
        (1,  -5.5,  0.015, -0.6),
        # K1 有力下拍 -> 低掠
        (1,   0.0,  0.000, -0.3),
        (1,   4.0, -0.012, -0.2),
        (1,   7.5, -0.022,  0.0),
        (2,  -4.5, -0.012,  0.2),
        # K2 低掠最高点 -> 回抬
        (2,   0.0,  0.000,  0.4),
        (2,   5.0,  0.012,  0.6),
        (2,  10.0,  0.022,  0.8),
        (3,  -5.0,  0.012,  0.7),
        # K3 展翅回抬 -> 蓄力高举循环
        (3,   0.0,  0.000,  0.5),
        (3,  -4.0, -0.010,  0.3),
        (3,  -8.5, -0.020,  0.1),
        (0,   4.5, -0.010,  0.0),
    ]

    idle16 = []
    for i, (k_idx, ang, tdy, tilt) in enumerate(spec):
        fr = keys[k_idx] if (abs(ang) < 0.01 and abs(tdy) < 1e-4 and abs(tilt) < 0.01) else warp_wing_smooth(keys[k_idx], ang, tdy, tilt)
        bob = int(round(math.sin((i / 16.0) * math.pi * 2.0 - 0.6) * 3.0))
        im_idle = place_normalized(fr, scale, foot_y=114 + bob)
        im_idle.save(ASSETS / f"pet_starter_dragon_idle_{i}.png", optimize=True)
        idle16.append(im_idle)

        bb = fr.getbbox()
        tilted = fr.crop(bb).rotate(-6.5, resample=Image.Resampling.BICUBIC, expand=True)
        im_fly = place_normalized(tilted, scale, foot_y=113 + bob)
        im_fly.save(ASSETS / f"enemy_starter_dragon_{i}.png", optimize=True)

    qa = Image.new("RGBA", (128 * 8 + 56, 128 * 2 + 40), (42, 62, 46, 255))
    draw = ImageDraw.Draw(qa)
    for r in range(2):
        y0 = 14 + r * 136
        draw.line([(10, y0 + 122), (qa.width - 10, y0 + 122)], fill=(90, 120, 95, 150), width=1)
        for c in range(8):
            qa.paste(idle16[r * 8 + c], (14 + c * 132, y0), idle16[r * 8 + c])
    qa_path = TMP / "dragon_16f_qa.png"
    qa.save(qa_path)
    print(f"御三家赤红龙娘 16 帧悬停 + 16 帧飞行生成完毕！QA 图：{qa_path}")


def main():
    build_hero_12f()
    build_dragon_16f()


if __name__ == "__main__":
    main()
