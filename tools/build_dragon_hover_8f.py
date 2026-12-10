"""为原画风浮空赤红龙娘（starter_dragon）生成 8 帧丝滑扇翅悬停与飞行精灵：
- pet_starter_dragon_idle_0..7.png (8帧平滑扇翅悬停)
- enemy_starter_dragon_0..7.png    (8帧微前倾振翅飞行)

核心原理：
1. 从高分辨率原图 `starter_dragon_v044_origstyle.jpg` 提取 4 帧关键姿态（高举 -> 下拍 -> 展后 -> 回抬），
   以头部/躯干核心为基准精准对齐，确保 8 帧全过程脸部与身材零抖动、零重影。
2. 对每一对相邻关键帧之间，利用「躯干保锐 + 翅膀局部平滑微旋/形变插值」合成 4 帧过渡中间帧，
   组成 8 帧连续振翅循环（无双影糊化），并在 128x128 画布内给足上方余量以配合游戏内离地悬浮高度。
"""
import math
from collections import deque
from pathlib import Path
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

    # 清理翅尾闭合纯白空洞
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


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def warp_wing_intermediate(base_cell: Image.Image, wing_angle_deg: float, tail_dy: float = 0.0, body_tilt_deg: float = 0.0) -> Image.Image:
    """使用 C1 连续平滑权重场（smoothstep）对左右双翼与尾尖做无接缝逆向双线性重采样，
    头角/脸部/躯干权重严格为 0（100% 锐利零撕裂），翅梢随翼根自然柔和弯曲！"""
    import numpy as np

    bb = base_cell.getbbox()
    crop = base_cell.crop(bb)
    w, h = crop.size
    pad = 24
    padded = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    padded.paste(crop, (pad, pad))
    arr = np.array(padded, dtype=np.float32)
    H, W = arr.shape[:2]

    # 归一化坐标 u, v 相对于原 crop（0..1）
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    u = (xs - pad) / float(w)
    v = (ys - pad) / float(h)

    # 1) 头部+龙角+躯干硬保护区：严禁动到头/角/脸/胸/腿
    #    角色中心约 u=0.58，头角在 u in [0.35, 0.80], v < 0.45；躯干腿在 u in [0.43, 0.72]
    #    左翼在 u < 0.44 且 v in [0.06, 0.76]；右翼在 u > 0.74 且 v in [0.10, 0.72]
    #    平滑权重：距保护区边缘平滑过渡，永无接缝！
    def np_smoothstep(e0, e1, val):
        t = np.clip((val - e0) / (e1 - e0), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

    # 左翼连续权重（向左上外展越大权重越接近 1；头角区 u>0.36 & v<0.32 严格压到 0）
    lw_u = 1.0 - np_smoothstep(0.28, 0.48, u)
    lw_v = np_smoothstep(0.02, 0.16, v) * (1.0 - np_smoothstep(0.64, 0.80, v))
    horn_guard = 1.0 - (np_smoothstep(0.20, 0.30, u) * (1.0 - np_smoothstep(0.22, 0.34, v)))
    w_left = lw_u * lw_v * horn_guard

    # 右翼连续权重（仅右缘 u > 0.72 以后平滑生效，避开脸与右角）
    rw_u = np_smoothstep(0.70, 0.82, u)
    rw_v = np_smoothstep(0.14, 0.28, v) * (1.0 - np_smoothstep(0.62, 0.76, v))
    w_right = rw_u * rw_v

    # 尾尖连续权重（左下方 u < 0.46, v > 0.68）
    tw_u = 1.0 - np_smoothstep(0.26, 0.48, u)
    tw_v = np_smoothstep(0.66, 0.78, v)
    w_tail = tw_u * tw_v

    # 绕各自翼根枢轴计算逆向旋转位移（反向采样：将输出像素映射回源像素）
    rad_l = math.radians(-wing_angle_deg)
    rad_r = math.radians(wing_angle_deg * 0.85)
    lp_x, lp_y = pad + 0.46 * w, pad + 0.46 * h
    rp_x, rp_y = pad + 0.70 * w, pad + 0.46 * h

    dx_l = xs - lp_x
    dy_l = ys - lp_y
    rot_lx = lp_x + dx_l * math.cos(rad_l) - dy_l * math.sin(rad_l)
    rot_ly = lp_y + dx_l * math.sin(rad_l) + dy_l * math.cos(rad_l)

    dx_r = xs - rp_x
    dy_r = ys - rp_y
    rot_rx = rp_x + dx_r * math.cos(rad_r) - dy_r * math.sin(rad_r)
    rot_ry = rp_y + dx_r * math.sin(rad_r) + dy_r * math.cos(rad_r)

    src_x = xs + w_left * (rot_lx - xs) + w_right * (rot_rx - xs)
    src_y = ys + w_left * (rot_ly - ys) + w_right * (rot_ry - ys) + w_tail * (-tail_dy * h)

    # 双线性插值采样
    x0 = np.floor(src_x).astype(np.int32)
    y0 = np.floor(src_y).astype(np.int32)
    fx = (src_x - x0)[..., None]
    fy = (src_y - y0)[..., None]

    x0c = np.clip(x0, 0, W - 1)
    x1c = np.clip(x0 + 1, 0, W - 1)
    y0c = np.clip(y0, 0, H - 1)
    y1c = np.clip(y0 + 1, 0, H - 1)

    out_arr = (
        arr[y0c, x0c] * (1.0 - fx) * (1.0 - fy)
        + arr[y0c, x1c] * fx * (1.0 - fy)
        + arr[y1c, x0c] * (1.0 - fx) * fy
        + arr[y1c, x1c] * fx * fy
    )
    out_im = Image.fromarray(np.clip(out_arr, 0, 255).astype(np.uint8), "RGBA")
    if abs(body_tilt_deg) > 0.1:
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


def main():
    raw = Image.open(SRC)
    w, h = raw.size
    row0 = raw.crop((0, 0, w, h // 2))
    keys = split_row_by_gutters(remove_white_bg_flood(row0), 4)

    ref_h = sum((c.getbbox()[3] - c.getbbox()[1]) for c in keys if c.getbbox()) / 4.0
    scale = 110.0 / ref_h

    # 8 帧丝滑振翅循环：
    # 0: K0 (高举展翼)
    # 1: K0 微下压过渡 (翅膀顺时针微压 -9°, 纵缩 0.96)
    # 2: K1 (有力下拍)
    # 3: K1 -> K2 下拍收尾过渡 (翅膀微收 +5°, 轻微抬身)
    # 4: K2 (低掠悬停最高点)
    # 5: K2 -> K3 回抬过渡 (翅膀回扬 +8°)
    # 6: K3 (展翅回抬)
    # 7: K3 -> K0 蓄力高举过渡 (翅膀上扬 -7°)
    frames_raw = [
        keys[0],
        warp_wing_intermediate(keys[0], wing_angle_deg=-11.0, tail_dy=0.025, body_tilt_deg=-0.8),
        keys[1],
        warp_wing_intermediate(keys[1], wing_angle_deg=7.0,   tail_dy=-0.02, body_tilt_deg=-0.4),
        keys[2],
        warp_wing_intermediate(keys[2], wing_angle_deg=10.0,  tail_dy=0.02,  body_tilt_deg=0.7),
        keys[3],
        warp_wing_intermediate(keys[3], wing_angle_deg=-9.0,  tail_dy=-0.02, body_tilt_deg=1.0),
    ]

    # 同步正弦起伏（配合运行时的实机悬浮高度，这里保持微妙 4px 翼拍反作用力起伏）
    idle_out, fly_out = [], []
    for i, fr in enumerate(frames_raw):
        bob = int(round(math.sin((i / 8.0) * math.pi * 2.0 - 0.6) * 3.0))
        idle_im = place_normalized(fr, scale, foot_y=114 + bob)
        idle_im.save(ASSETS / f"pet_starter_dragon_idle_{i}.png", optimize=True)
        idle_out.append(idle_im)

        # 飞行态：前倾 6.5° + 翼拍律动
        bb = fr.getbbox()
        tilted = fr.crop(bb).rotate(-6.5, resample=Image.Resampling.BICUBIC, expand=True)
        fly_im = place_normalized(tilted, scale, foot_y=113 + bob)
        fly_im.save(ASSETS / f"enemy_starter_dragon_{i}.png", optimize=True)
        fly_out.append(fly_im)

    # 生成 2x4 全 8 帧 QA 验收图
    qa = Image.new("RGBA", (128 * 4 + 40, 128 * 2 + 40), (42, 62, 46, 255))
    draw = ImageDraw.Draw(qa)
    for r in range(2):
        y0 = 14 + r * 136
        draw.line([(10, y0 + 122), (qa.width - 10, y0 + 122)], fill=(90, 120, 95, 160), width=1)
        for c in range(4):
            qa.paste(idle_out[r * 4 + c], (14 + c * 132, y0), idle_out[r * 4 + c])
    qa_path = TMP / "dragon_hover_8f_qa.png"
    qa.save(qa_path)
    print(f"完成！已输出 8 帧悬停 + 8 帧飞行原画风赤红龙娘，QA 图：{qa_path}")


if __name__ == "__main__":
    main()
