"""v0.48.0 御三家原画风赤红龙娘 **Spine/Live2D 级分层骨架 24 帧大幅柔顺振翅** 生成器：
- pet_starter_dragon_idle_0..23.png (24帧大幅舒展悬停扇翅)
- enemy_starter_dragon_0..23.png    (24帧微前倾大幅振翅飞行)

核心突破（彻底告别僵硬与小幅抖动）：
1. **三层独立骨架分离（左翼层 / 右翼层 / 身体核心层）**：
   - 将左右双翼从高分辨率母版 `keys[3]` 中干净剥离，并向肩胛骨后方自然延长翼根连接柄，放在身体层之后绘制。
   - 双翼从此**不受任何身体/发丝掩码裁切限制**，可以自由横跨 **72° 超大扇动弧度**（优雅高扬 -26° → 展翼有力深拍至腰侧 +46°），同时头部、龙角、脸部 100% 锐利零形变！
2. **真实空气动力学翼拍（宽面下拍 + 轻折上抬 + 翅梢柔性弯曲）**：
   - 下拍发力期：翼展充分打开（`scaleX 1.06`）强力向下扫风，翅梢因空气阻力产生逼真的**滞后反弓弯弧**；
   - 回抬减阻期：双翼柔和收窄微折（`scaleX 0.82`）优雅回抬，翅梢柔顺下垂跟随，绝非僵硬木板转动！
3. **全身反作用力浮空随动**：
   - 翅膀下拍瞬间推动身体轻盈上浮、双脚自然轻晃、龙尾滞后波浪摆动、发尾随加速度微扬，完整 24 帧零跳变无缝闭环！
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


def extract_rig_layers(master_cell: Image.Image):
    """基于 dragon_k3_grid.png 实测轮廓，将高清母版精准分离为：
    - body_core: 完整身体（头、角、发、脸、臂、腿、尾，绝不含翅膀）
    - left_wing: 完整左大翼（含向肩胛中心平滑延长的连接翼柄，永不脱节）
    - right_wing: 完整右远翼（基于高清左翼镜像+透视缩窄压暗，藏于后背右肩，展开幅度和左翼完全协调）
    """
    crop = master_cell.crop(master_cell.getbbox())
    w, h = crop.size
    arr = np.array(crop, dtype=np.uint8)

    body = np.zeros_like(arr)
    lwing = np.zeros_like(arr)

    # 精确多边形分界（基于 320x336 网格实测）：
    # 1) 左侧头发/左肩与左翼的分界线 x_hair_left(v)：
    #    - v < 0.20: 头发/角区（全归 body）
    #    - v in [0.20, 0.30]: 翼尖爪在 u=0.405 处贴近后发 -> 分界 u = 0.405
    #    - v in [0.30, 0.45]: 后发缘在 u=0.420 -> 分界 u = 0.415
    #    - v in [0.45, 0.50]: 翼柄从发下穿过 -> 分界 u = 0.450 -> 0.545
    #    - v in [0.50, 0.60]: 左翼底膜一直连到手臂后侧 u = 0.545 (手臂前缘在 u = 0.55)
    #    - v > 0.60: 全归 body（尾巴与腿）
    # 2) 右侧头发与右翼的分界线：
    #    - v in [0.22, 0.56], u > 0.815（在 v > 0.44 处右发丝内收到 u = 0.785）
    for y in range(h):
        v = y / float(h)
        # 左翼右边界 u_cut_l
        if v < 0.18 or v > 0.60:
            u_cut_l = -1.0
        elif v < 0.29:
            u_cut_l = 0.395
        elif v < 0.35:
            # 顺着小翼爪外缘与后发分离
            u_cut_l = 0.405 + (v - 0.29) / 0.06 * 0.015
        elif v < 0.46:
            u_cut_l = 0.420 + (v - 0.35) / 0.11 * 0.045
        elif v < 0.51:
            u_cut_l = 0.465 + (v - 0.46) / 0.05 * 0.075
        else:
            u_cut_l = 0.540 - (v - 0.51) / 0.09 * 0.030

        # 右翼左边界 u_cut_r
        if 0.21 <= v <= 0.56:
            if v < 0.33:
                u_cut_r = 0.845
            elif v < 0.44:
                u_cut_r = 0.845 - (v - 0.33) / 0.11 * 0.045
            else:
                u_cut_r = 0.800 - (v - 0.44) / 0.12 * 0.045
        else:
            u_cut_r = 2.0

        for x in range(w):
            if arr[y, x, 3] == 0:
                continue
            u = x / float(w)
            if u < u_cut_l:
                lwing[y, x] = arr[y, x]
            elif u > u_cut_r:
                # 原始右翼像素从 body 中剥离（我们用更完整的远翼层替换，避免旋转露残茬）
                pass
            else:
                body[y, x] = arr[y, x]

    # 1) 清理 body 左发缘上残留的小灰翼爪（u 0.38..0.46, v 0.27..0.34 的低饱和灰暗色像素）
    for y in range(int(0.26 * h), int(0.35 * h)):
        for x in range(int(0.37 * w), int(0.46 * w)):
            r, g, b, a = body[y, x]
            if a > 0:
                sat = max(int(r), int(g), int(b)) - min(int(r), int(g), int(b))
                if sat < 35 and int(r) < 140:
                    body[y, x] = (0, 0, 0, 0)

    # 2) 对左翼做最大连通域清洗，彻底清除游离的 2px 发丝噪点！
    lh, lw = lwing.shape[:2]
    vis = np.zeros((lh, lw), dtype=np.bool_)
    best_comp = []
    for y in range(lh):
        for x in range(lw):
            if lwing[y, x, 3] > 20 and not vis[y, x]:
                comp = []
                q = deque([(x, y)])
                vis[y, x] = True
                while q:
                    cx, cy = q.popleft()
                    comp.append((cx, cy))
                    for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
                        if 0 <= nx < lw and 0 <= ny < lh and not vis[ny, nx] and lwing[ny, nx, 3] > 20:
                            vis[ny, nx] = True
                            q.append((nx, ny))
                if len(comp) > len(best_comp):
                    best_comp = comp
    lwing_clean = np.zeros_like(lwing)
    for cx, cy in best_comp:
        lwing_clean[cy, cx] = lwing[cy, cx]

    # 3) 沿原翼根向肩胛中心自然补一段纤细平滑的暗红翼骨连柄（绝不做生硬方角）
    lwing_im = Image.fromarray(lwing_clean, "RGBA")
    ld = ImageDraw.Draw(lwing_im)
    px_root = int(0.57 * w)
    py_root = int(0.50 * h)
    # 先在后方补细滑翼柄，再把原清晰左翼盖回最上层，确保接口零突变！
    bridge = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bridge)
    bd.polygon(
        [
            (int(0.41 * w), int(0.44 * h)),
            (px_root, py_root - int(0.025 * h)),
            (px_root, py_root + int(0.032 * h)),
            (int(0.44 * w), int(0.53 * h)),
        ],
        fill=(132, 36, 44, 255),
        outline=(44, 14, 20, 255),
        width=2,
    )
    bridge.alpha_composite(lwing_im)
    lwing_im = bridge

    # 构造完整、舒展、带远景透视压暗的【右远翼层】（基于左翼水平镜像，宽度缩至 0.72x，明度微压 0.82x，自然有前后纵深感）
    lw_crop = lwing_im.crop(lwing_im.getbbox())
    rw_mir = lw_crop.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    rw_w = int(round(rw_mir.width * 0.74))
    rw_h = int(round(rw_mir.height * 0.90))
    rw_mir = rw_mir.resize((rw_w, rw_h), Image.Resampling.LANCZOS)
    # 轻度压暗远侧翼，模拟背光景深
    rw_arr = np.array(rw_mir, dtype=np.float32)
    rw_arr[..., :3] *= 0.80
    rwing_im = Image.fromarray(np.clip(rw_arr, 0, 255).astype(np.uint8), "RGBA")

    body_im = Image.fromarray(body, "RGBA")
    return body_im, lwing_im, rwing_im, (w, h)


def deform_wing(wing_im: Image.Image, pivot_xy, angle_deg: float, flex_deg: float,
                scale_x: float, scale_y: float, is_right: bool = False) -> Image.Image:
    """对单只独立翅膀施加真实柔性蝠翼变形：
    - 绕翼根 pivot_xy 旋转 angle_deg（正角=左翼向下大幅拍打，负角=向上扬起）
    - 沿翼展距离 dist 施加二次柔性弯曲 flex_deg * dist^1.5（模拟空气阻力下翅梢的柔性反弓/滞后跟随！）
    - 按 (scale_x, scale_y) 在下拍时充分展宽、回抬时轻度收折减阻！
    """
    arr = np.array(wing_im, dtype=np.float32)
    arr[..., :3] *= (arr[..., 3:4] / 255.0)
    H, W = arr.shape[:2]
    px, py = float(pivot_xy[0]), float(pivot_xy[1])
    span = max(1.0, (W - px) if is_right else px)

    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    dx = (xs - px) / max(scale_x, 0.35)
    dy = (ys - py) / max(scale_y, 0.35)

    # 计算距翼根的归一化翼展半径 dist ∈ [0, 1.3]
    dist = np.clip(np.hypot(dx, dy) / span, 0.0, 1.4)
    # 翼根角度 + 翅梢二次柔性弯曲滞后
    local_deg = angle_deg + flex_deg * (dist ** 1.45)
    # 逆向映射：左翼正角=向下拍（屏幕 y 增大，dx<0 需逆时针 -> 逆向采样 +rad）；右翼镜像相反
    rad = np.radians(local_deg if not is_right else -local_deg)
    c, s = np.cos(rad), np.sin(rad)

    src_x = px + dx * c - dy * s
    src_y = py + dx * s + dy * c

    sampled = bilinear_sample(arr, src_x, src_y)
    a = sampled[..., 3:4]
    rgb = np.where(a > 1.0, sampled[..., :3] / np.maximum(a / 255.0, 1e-4), 0.0)
    a_clean = np.where(a < 26.0, 0.0, np.where(a > 218.0, 255.0, (a - 26.0) / (218.0 - 26.0) * 255.0))
    out = np.concatenate([np.clip(rgb, 0, 255), np.clip(a_clean, 0, 255)], axis=-1).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def animate_body_core(body_im: Image.Image, theta: float) -> Image.Image:
    """对身体核心层施加轻盈悬浮随动（龙尾滞后波浪 + 悬空脚尖微摆 + 呼吸微倾），头部与脸部 100% 锐利不动！"""
    arr = np.array(body_im, dtype=np.float32)
    arr[..., :3] *= (arr[..., 3:4] / 255.0)
    H, W = arr.shape[:2]
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    u = xs / float(W)
    v = ys / float(H)

    def np_ss(e0, e1, val):
        t = np.clip((val - e0) / (e1 - e0), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

    # 龙尾区 (u < 0.52, v > 0.63) 随振翅波浪摆动
    w_tail = (1.0 - np_ss(0.32, 0.53, u)) * np_ss(0.62, 0.72, v)
    tail_dist = np.clip((0.52 - u) / 0.42, 0.0, 1.2)
    tail_dy = np.sin(theta - 1.2 - tail_dist * 0.9) * (0.042 * H) * tail_dist
    tail_dx = np.cos(theta - 1.2) * (0.012 * W) * tail_dist

    # 悬空小腿与脚尖 (u > 0.48, v > 0.75) 随上升/下落柔和轻摆
    w_legs = np_ss(0.48, 0.56, u) * np_ss(0.74, 0.85, v)
    leg_dx = math.sin(theta - 0.9) * (0.022 * W)
    leg_dy = math.cos(theta - 0.9) * (0.012 * H)

    # 后发梢微扬 (u in [0.38, 0.55], v in [0.34, 0.48])
    w_hair = (1.0 - np_ss(0.42, 0.55, u)) * np_ss(0.32, 0.40, v) * (1.0 - np_ss(0.45, 0.52, v))
    hair_dy = math.sin(theta - 0.4) * (0.012 * H)

    src_x = xs - w_tail * tail_dx - w_legs * leg_dx
    src_y = ys - w_tail * tail_dy - w_legs * leg_dy - w_hair * hair_dy

    sampled = bilinear_sample(arr, src_x, src_y)
    a = sampled[..., 3:4]
    rgb = np.where(a > 1.0, sampled[..., :3] / np.maximum(a / 255.0, 1e-4), 0.0)
    a_clean = np.where(a < 26.0, 0.0, np.where(a > 218.0, 255.0, (a - 26.0) / (218.0 - 26.0) * 255.0))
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
    if nh > 124:
        adj = 124.0 / nh
        nh = 124
        nw = max(1, int(round(nw * adj)))
    resized = crop.resize((nw, nh), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    ox = max(2, min(126 - nw, cx_target - nw // 2))
    oy = max(2, min(126 - nh, foot_y - nh))
    canvas.paste(resized, (ox, oy), resized)
    return canvas


def main():
    raw = Image.open(SRC)
    w_all, h_all = raw.size
    keys = split_row_by_gutters(remove_white_bg_flood(raw.crop((0, 0, w_all, h_all // 2))), 4)
    master = keys[3]

    body_im, lwing_im, rwing_im, (bw, bh) = extract_rig_layers(master)

    # 输出 3 层骨架剥离检查图
    pad = 90
    CW, CH = bw + pad * 2, bh + pad * 2

    # 构造大画布上的独立三层
    lwing_canvas = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    lwing_canvas.paste(lwing_im, (pad, pad), lwing_im)
    l_pivot = (pad + int(0.56 * bw), pad + int(0.50 * bh))

    rwing_canvas = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    r_pivot = (pad + int(0.66 * bw), pad + int(0.49 * bh))
    # 将镜像右远翼的左侧翼根对准 r_pivot 贴入画布
    rwing_canvas.paste(rwing_im, (r_pivot[0] - int(0.18 * rwing_im.width), r_pivot[1] - int(0.58 * rwing_im.height)), rwing_im)

    layer_qa = Image.new("RGBA", (bw * 3 + 40, bh + 20), (42, 62, 46, 255))
    layer_qa.paste(body_im, (10, 10), body_im)
    layer_qa.paste(lwing_im, (bw + 20, 10), lwing_im)
    layer_qa.paste(rwing_im, (bw * 2 + 30, 10 + int(0.22 * bh)), rwing_im)
    layer_qa.save(TMP / "dragon_rig_layers_qa.png")

    # 固定按身体核心高度定统一缩放比，避免翅膀大扇动时导致整个人物忽大忽小！
    scale = 104.0 / float(bh)
    # 锁定身体在 128x128 中的锚点：用统一参考框把每帧精准映射到 128x128（绝不因 getbbox 随翅膀晃动造成人物左右/上下漂移！）
    body_cx_in_canvas = pad + int(0.60 * bw)
    body_foot_in_canvas = pad + bh

    N = 24
    idle_frames = []
    for i in range(N):
        theta = (i / float(N)) * math.pi * 2.0

        # ---- 1) 空气动力学非对称翼拍曲线（发力下拍快而舒展、回抬柔顺收折）----
        #    theta=0: 上抬最高点；theta=0..0.95π: 有力展翼下拍；theta=0.95π..2π: 收折回抬
        #    用二阶谐波构造自然发力感：下拍速度快、触底略缓冲
        s_wave = -math.cos(theta) - 0.18 * math.sin(2.0 * theta)
        # s_wave ∈ [-1.15, +1.15] -> 映射到巨大而优雅的 72° 弧度：
        # 最高点约 -24°（自然优雅展开，绝不竖插过头角），最低点约 +48°（有力深拍至腰腿侧！）
        wing_deg = 12.0 + s_wave * 31.0

        #    瞬时角速度 d(wing_deg)/d(theta) 决定翅梢空气阻力柔性弯曲（下拍时翅梢向上反弓、回抬时向下软垂！）
        vel = math.sin(theta) - 0.36 * math.cos(2.0 * theta)
        flex_deg = -vel * 16.0  # 强烈柔和的翅梢弹性跟随！

        #    翼展羽化（Feathering）：下拍期(vel>0) 翼面张开到 1.07x，回抬期(vel<0) 轻收折至 0.80x 减阻！
        feather = 0.5 + 0.5 * math.tanh(vel * 1.4)  # 0(回抬) .. 1(下拍)
        sx = 0.80 + 0.27 * feather
        sy = 0.86 + 0.18 * feather

        # 右远翼略带 0.12 rad 细微自然相位差
        rw_deg = 12.0 + (-math.cos(theta - 0.10) - 0.18 * math.sin(2.0 * (theta - 0.10))) * 29.0
        rw_vel = math.sin(theta - 0.10) - 0.36 * math.cos(2.0 * (theta - 0.10))
        rw_flex = -rw_vel * 14.0
        rw_feather = 0.5 + 0.5 * math.tanh(rw_vel * 1.4)

        lw_def = deform_wing(lwing_canvas, l_pivot, wing_deg, flex_deg, sx, sy, is_right=False)
        rw_def = deform_wing(rwing_canvas, r_pivot, rw_deg, rw_flex, 0.80 + 0.25 * rw_feather, 0.86 + 0.16 * rw_feather, is_right=True)

        # ---- 2) 全身随动（垂直上下浮沉 100% 交由游戏运行时按精确翼拍相位 sub-pixel 驱动，帧内不再叠加错相位移！）----
        body_anim = animate_body_core(body_im, theta)
        lift_px = 0

        comp = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
        comp.alpha_composite(rw_def, (0, -lift_px))
        comp.alpha_composite(lw_def, (0, -lift_px))
        comp.alpha_composite(body_anim, (pad, pad - lift_px))

        # ---- 3) 严格以【固定身体锚点】缩放到 128x128（确保翅膀大范围上下挥舞时人物身体绝不乱跳！）----
        def render_to_128(src_rgba: Image.Image, tilt_deg: float = 0.0):
            if abs(tilt_deg) > 0.05:
                src_rgba = src_rgba.rotate(tilt_deg, resample=Image.Resampling.BICUBIC, center=(body_cx_in_canvas, pad + int(0.55 * bh)))
            nw = max(1, int(round(src_rgba.width * scale)))
            nh = max(1, int(round(src_rgba.height * scale)))
            resized = src_rgba.resize((nw, nh), Image.Resampling.LANCZOS)
            out128 = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
            ox = int(round(68 - body_cx_in_canvas * scale))
            oy = int(round(115 - body_foot_in_canvas * scale))
            out128.paste(resized, (ox, oy), resized)
            return out128

        # 悬停态：极轻微 ±1.5° 悬浮呼吸摇摆
        idle_tilt = math.sin(theta - 0.5) * 1.5
        im_idle = render_to_128(comp, tilt_deg=idle_tilt)
        im_idle.save(ASSETS / f"pet_starter_dragon_idle_{i}.png", optimize=True)
        idle_frames.append(im_idle)

        # 飞行态：前倾 -7° 加上柔和推进摇摆
        im_fly = render_to_128(comp, tilt_deg=-7.0 + idle_tilt)
        im_fly.save(ASSETS / f"enemy_starter_dragon_{i}.png", optimize=True)

    # 输出 3x8 全 24 帧 QA 图 + 动态 GIF 预览
    qa = Image.new("RGBA", (128 * 8 + 56, 128 * 3 + 52), (42, 62, 46, 255))
    draw = ImageDraw.Draw(qa)
    for r in range(3):
        y0 = 14 + r * 136
        draw.line([(10, y0 + 122), (qa.width - 10, y0 + 122)], fill=(90, 120, 95, 150), width=1)
        for c in range(8):
            qa.paste(idle_frames[r * 8 + c], (14 + c * 132, y0), idle_frames[r * 8 + c])
    qa.save(TMP / "dragon_24f_rig_qa.png")

    # 保存动画 GIF 供直观检查（在深绿草地底上）
    gif_frames = []
    for fr in idle_frames:
        bg = Image.new("RGB", (128, 128), (42, 62, 46))
        bg.paste(fr, (0, 0), fr)
        gif_frames.append(bg)
    gif_frames[0].save(TMP / "dragon_24f_preview.gif", save_all=True, append_images=gif_frames[1:], duration=42, loop=0)
    print("完成！已输出三层骨架 24 帧大幅柔顺振翅悬停 + 24 帧飞行，QA 图：E:\\workbuddy\\_tmp\\dragon_24f_rig_qa.png")


if __name__ == "__main__":
    main()
