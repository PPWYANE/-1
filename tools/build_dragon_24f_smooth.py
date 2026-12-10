"""v0.47.0 御三家原画风赤红龙娘 **24 帧连续相位柔顺振翅** 生成器：
- pet_starter_dragon_idle_0..23.png (24帧丝滑悬停扇翅)
- enemy_starter_dragon_0..23.png    (24帧微前倾振翅飞行)

彻底解决「扇翅僵硬 + 有几帧翅膀抬太高」的根本原因：
1. 放弃在多张差异过大的关键帧（尤其是翅膀举得过高的 K0）之间硬切，改以姿态最自然舒展的中位展翼帧（K3）为单一高清母版，
   让全 24 帧由连续正弦相位 θ ∈ [0, 2π) 平滑驱动——相邻帧永无跳变、首尾 0↔23 无缝闭环！
2. 严格限制上扬最大幅度（仅轻柔微抬 +10°，绝不竖直高举过头角），重点刻画舒展有力的下拍（-24°）与轻盈回收。
3. 引入真实生物翼拍「翅梢相位滞后（Secondary Motion）」：
   翼根随 sin(θ) 先发力，翅梢随 sin(θ - 0.65) 柔顺滞后弯曲，配合轻度翼面纵缩透视与龙尾随动波浪，
   告别僵硬的纸板扇动，呈现 Live2D / Spine 级别的柔顺浮空振翅！
"""
import math
from collections import deque
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(r"E:\workbuddy")
ASSETS = ROOT / "game" / "assets"
SRC = ROOT / "素材" / "宠物素材" / "御三家" / "赤红龙娘" / "starter_dragon_v044_origstyle.jpg"
TMP = ROOT / "_tmp"
TMP.mkdir(exist_ok=True)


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

    # 清理闭合纯白空洞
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

    # 轻度外缘去白晕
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


def bilinear_sample(arr: np.ndarray, sx: np.ndarray, sy: np.ndarray) -> np.ndarray:
    H, W = arr.shape[:2]
    x0 = np.floor(sx).astype(np.int32)
    y0 = np.floor(sy).astype(np.int32)
    fx = (sx - x0)[..., None]
    fy = (sy - y0)[..., None]
    x0c = np.clip(x0, 0, W - 1)
    x1c = np.clip(x0 + 1, 0, W - 1)
    y0c = np.clip(y0, 0, H - 1)
    y1c = np.clip(y0 + 1, 0, H - 1)
    return (
        arr[y0c, x0c] * (1.0 - fx) * (1.0 - fy)
        + arr[y0c, x1c] * fx * (1.0 - fy)
        + arr[y1c, x0c] * (1.0 - fx) * fy
        + arr[y1c, x1c] * fx * fy
    )


def render_phase_frame(base_cell: Image.Image, theta: float) -> Image.Image:
    """给定连续相位 θ ∈ [0, 2π)，在单一中位舒展母版上生成带翅梢柔性滞后的柔顺振翅帧。"""
    bb = base_cell.getbbox()
    crop = base_cell.crop(bb)
    w, h = crop.size
    pad = 42
    padded = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    padded.paste(crop, (pad, pad))

    arr = np.array(padded, dtype=np.float32)
    # 预乘 Alpha 防透明边缘渗色
    arr[..., :3] *= (arr[..., 3:4] / 255.0)
    H, W = arr.shape[:2]

    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    u = (xs - pad) / float(w)
    v = (ys - pad) / float(h)

    def np_ss(e0, e1, val):
        t = np.clip((val - e0) / (e1 - e0), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

    # 1) 空间平滑权重：严保头角、脸部与躯干绝对锐利；左右翼平滑过渡无接缝
    #    左翼在 u < 0.48, v in [0.10, 0.78]；头角硬保护区在 u > 0.24 & v < 0.34
    lw_u = 1.0 - np_ss(0.28, 0.48, u)
    lw_v = np_ss(0.06, 0.22, v) * (1.0 - np_ss(0.62, 0.78, v))
    horn_guard = 1.0 - (np_ss(0.22, 0.32, u) * (1.0 - np_ss(0.22, 0.34, v)))
    w_left = lw_u * lw_v * horn_guard

    #    右翼在 u > 0.70, v in [0.16, 0.72]
    rw_u = np_ss(0.69, 0.81, u)
    rw_v = np_ss(0.14, 0.28, v) * (1.0 - np_ss(0.60, 0.74, v))
    w_right = rw_u * rw_v

    #    龙尾在左下方 u < 0.48, v > 0.66
    tw_u = 1.0 - np_ss(0.24, 0.48, u)
    tw_v = np_ss(0.65, 0.78, v)
    w_tail = tw_u * tw_v

    #    双脚尖微轻盈摆动（下半身 v > 0.78, u > 0.48）
    leg_w = np_ss(0.76, 0.88, v) * np_ss(0.46, 0.56, u)

    # 2) 柔顺翼拍物理模型（限制上扬最高仅 +9°，下拍舒展到 -23°，绝不僵硬竖举！）
    #    沿翼展外延距离 dist_l / dist_r 引入翅梢滞后相位 lag，让翼膜呈弧线柔和弯曲
    dist_l = np.clip((0.46 - u) / 0.46, 0.0, 1.0)
    dist_r = np.clip((u - 0.70) / 0.30, 0.0, 1.0)

    # 偏心正弦波：下拍略快有力，上抬轻柔缓慢（更像真实翅膀拍打空气）
    phase_l = theta - dist_l * 0.68
    phase_r = theta - dist_r * 0.62

    # 角度映射：正值=向下拍（逆时针旋转左翼），负值=向上微抬（严格压低上抬上限）
    wave_l = np.sin(phase_l) + 0.16 * np.sin(2.0 * phase_l)
    wave_r = np.sin(phase_r) + 0.16 * np.sin(2.0 * phase_r)
    # 将 [-1.16, 1.16] 映射到 [-9°, +22°]（左翼正角为顺/逆时针下拍，注意 PIL/屏幕 y 向下）
    # 逆向采样坐标系下：正角 = 翅膀向下舒展拍打，负角 = 翅膀轻微上抬
    # 严格限制上抬上限（仅 -6° 绝不高举过头角），加大舒展有力的下拍幅度至 +34°！
    ang_l_deg = 14.0 + wave_l * 18.0
    ang_r_deg = 14.0 + wave_r * 16.0

    # 反向映射：要让输出左翼向下拍（屏幕 y 增大），源采样点需反向旋转 +rad
    rad_l = np.radians(ang_l_deg)
    rad_r = np.radians(-ang_r_deg)

    lp_x, lp_y = pad + 0.46 * w, pad + 0.44 * h
    rp_x, rp_y = pad + 0.70 * w, pad + 0.44 * h

    dx_l, dy_l = xs - lp_x, ys - lp_y
    cos_l, sin_l = np.cos(rad_l), np.sin(rad_l)
    rot_lx = lp_x + dx_l * cos_l - dy_l * sin_l
    rot_ly = lp_y + dx_l * sin_l + dy_l * cos_l

    dx_r, dy_r = xs - rp_x, ys - rp_y
    cos_r, sin_r = np.cos(rad_r), np.sin(rad_r)
    rot_rx = rp_x + dx_r * cos_r - dy_r * sin_r
    rot_ry = rp_y + dx_r * sin_r + dy_r * cos_r

    # 翅膀下拍到底部时略微向内收拢透视（x 微缩），让扇动更有三维空间感
    foreshort_l = (1.0 - np.cos(phase_l)) * 0.045 * dist_l * w
    foreshort_r = (1.0 - np.cos(phase_r)) * 0.040 * dist_r * w

    # 龙尾随动柔顺波浪 + 双脚轻盈悬浮微摆
    tail_dy = math.sin(theta - 1.15) * 0.032 * h
    tail_dx = math.cos(theta - 1.15) * 0.014 * w
    leg_dx = math.sin(theta - 0.8) * 0.016 * w

    src_x = xs + w_left * (rot_lx - xs - foreshort_l) + w_right * (rot_rx - xs + foreshort_r) - w_tail * tail_dx - leg_w * leg_dx
    src_y = ys + w_left * (rot_ly - ys) + w_right * (rot_ry - ys) - w_tail * tail_dy

    sampled = bilinear_sample(arr, src_x, src_y)
    a = sampled[..., 3:4]
    rgb = np.where(a > 1.0, sampled[..., :3] / np.maximum(a / 255.0, 1e-4), 0.0)
    a_clean = np.where(a < 28.0, 0.0, np.where(a > 218.0, 255.0, (a - 28.0) / (218.0 - 28.0) * 255.0))
    out = np.concatenate([np.clip(rgb, 0, 255), np.clip(a_clean, 0, 255)], axis=-1).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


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
    canvas = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    ox = max(2, min(126 - nw, cx_target - nw // 2))
    oy = max(2, min(126 - nh, foot_y - nh))
    canvas.paste(resized, (ox, oy), resized)
    return canvas


def main():
    raw = Image.open(SRC)
    w, h = raw.size
    row0 = raw.crop((0, 0, w, h // 2))
    keys = split_row_by_gutters(remove_white_bg_flood(row0), 4)

    # 选用姿态最自然舒展的中位展翼帧 keys[3] 作为单一母版（告别过高的 K0！）
    master = keys[3]
    bb = master.getbbox()
    ref_h = bb[3] - bb[1]
    scale = 108.0 / ref_h

    N = 24
    idle_frames = []
    for i in range(N):
        theta = (i / float(N)) * math.pi * 2.0
        fr = render_phase_frame(master, theta)
        # 随翅膀下拍反作用力产生轻微 2.5px 帧内起伏（与游戏运行时大浮沉叠加更自然）
        bob = int(round(math.sin(theta - 1.1) * 2.5))
        im_idle = place_normalized(fr, scale, foot_y=114 + bob)
        im_idle.save(ASSETS / f"pet_starter_dragon_idle_{i}.png", optimize=True)
        idle_frames.append(im_idle)

        # 飞行态：轻度前倾 6.5°
        fbb = fr.getbbox()
        tilted = fr.crop(fbb).rotate(-6.5, resample=Image.Resampling.BICUBIC, expand=True)
        im_fly = place_normalized(tilted, scale, foot_y=113 + bob)
        im_fly.save(ASSETS / f"enemy_starter_dragon_{i}.png", optimize=True)

    # 生成 3x8 全 24 帧 QA 验收图
    qa = Image.new("RGBA", (128 * 8 + 56, 128 * 3 + 52), (42, 62, 46, 255))
    draw = ImageDraw.Draw(qa)
    for r in range(3):
        y0 = 14 + r * 136
        draw.line([(10, y0 + 122), (qa.width - 10, y0 + 122)], fill=(90, 120, 95, 150), width=1)
        for c in range(8):
            qa.paste(idle_frames[r * 8 + c], (14 + c * 132, y0), idle_frames[r * 8 + c])
    qa_path = TMP / "dragon_24f_qa.png"
    qa.save(qa_path)
    print(f"完成！已生成 24 帧连续相位柔顺振翅悬停 + 24 帧飞行，QA 图：{qa_path}")


if __name__ == "__main__":
    main()
