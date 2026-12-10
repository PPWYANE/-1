"""v0.49.0 另外两位御三家角色（清爽水蓝史莱姆娘 & 苍翠狼娘）**分层骨架 16 帧超丝滑动画**生成器：

1. 清爽水蓝史莱姆娘（starter_slime）：
   - pet_starter_slime_idle_0..15.png (16帧水灵果冻呼吸待机：脚底稳固贴地，水波短发/荷叶裙轻柔起伏)
   - enemy_starter_slime_0..15.png    (16帧自然协调行走：双腿 180° 交替步态+抬膝，双手自然微摆贴近身体，发梢与裙摆滞后弹跳)
2. 苍翠狼娘（wolf）：
   - pet_wolf_idle_0..15.png          (16帧柔顺低幅摆尾待机：独立大尾巴柔性滞后轻摆、不猛甩，附俏皮耳尖轻动与呼吸)
   - enemy_wolf_0..15.png             (16帧敏捷奔跑/小跑：独立双靴 180° 交替迈步+双爪手套反相摆臂+蓬松大尾流线波浪)

全部采用高清源图独立分层剥离 + 连续正弦相位驱动（零跳帧、零双影、头部五官 100% 锐利），
并严格按固定身体/脚底锚点归一化至 128x128 RGBA，杜绝地面阴影漂移。
"""
import math
from collections import deque
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(r"E:\workbuddy")
ASSETS = ROOT / "game" / "assets"
SLIME_SRC = ROOT / "素材" / "宠物素材" / "御三家" / "水蓝史莱姆" / "starter_slime_idle_atk.jpg"
WOLF_SRC = ROOT / "素材" / "宠物素材" / "御三家" / "苍翠狼娘" / "wolf_idle_8f_v044.jpg"
TMP = ROOT / "_tmp"
TMP.mkdir(exist_ok=True)


# ============================================================
# 通用高精扣底、纵沟切图与重采样工具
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


def keep_largest_component(arr: np.ndarray) -> np.ndarray:
    h, w = arr.shape[:2]
    vis = np.zeros((h, w), dtype=np.bool_)
    best = []
    for y in range(h):
        for x in range(w):
            if arr[y, x, 3] > 20 and not vis[y, x]:
                comp = []
                q = deque([(x, y)])
                vis[y, x] = True
                while q:
                    cx, cy = q.popleft()
                    comp.append((cx, cy))
                    for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
                        if 0 <= nx < w and 0 <= ny < h and not vis[ny, nx] and arr[ny, nx, 3] > 20:
                            vis[ny, nx] = True
                            q.append((nx, ny))
                if len(comp) > len(best):
                    best = comp
    out = np.zeros_like(arr)
    for cx, cy in best:
        out[cy, cx] = arr[cy, cx]
    return out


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


def np_ss(e0, e1, val):
    t = np.clip((val - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def rotate_part(part_canvas: Image.Image, pivot_xy, angle_deg: float, dx: float = 0.0, dy: float = 0.0) -> Image.Image:
    """绕关节 pivot_xy 旋转部件并微移 (dx, dy)，保持抗锯齿清晰无灰边。"""
    if abs(angle_deg) < 0.05 and abs(dx) < 0.05 and abs(dy) < 0.05:
        return part_canvas
    rot = part_canvas.rotate(angle_deg, resample=Image.Resampling.BICUBIC, center=pivot_xy)
    if abs(dx) < 0.05 and abs(dy) < 0.05:
        return rot
    out = Image.new("RGBA", rot.size, (0, 0, 0, 0))
    out.paste(rot, (int(round(dx)), int(round(dy))), rot)
    return out


def render_anchored_128(comp: Image.Image, scale: float, anchor_cx: float, anchor_foot_y: float,
                        target_cx: int = 64, target_foot_y: int = 122, tilt_deg: float = 0.0) -> Image.Image:
    """严格按固定锚点缩放到 128x128，杜绝身体或阴影左右漂移。"""
    src = comp
    if abs(tilt_deg) > 0.05:
        src = comp.rotate(tilt_deg, resample=Image.Resampling.BICUBIC, center=(anchor_cx, anchor_foot_y - comp.height * 0.25))
    nw = max(1, int(round(src.width * scale)))
    nh = max(1, int(round(src.height * scale)))
    resized = src.resize((nw, nh), Image.Resampling.LANCZOS)
    # 清理缩放后的极低 alpha 噪点
    rp = resized.load()
    for y in range(nh):
        for x in range(nw):
            r, g, b, a = rp[x, y]
            if a < 24:
                rp[x, y] = (0, 0, 0, 0)
    out128 = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    ox = int(round(target_cx - anchor_cx * scale))
    oy = int(round(target_foot_y - anchor_foot_y * scale))
    out128.paste(resized, (ox, oy), resized)
    return out128


def save_gif(frames, path: Path, duration_ms: int):
    gfs = []
    for fr in frames:
        bg = Image.new("RGB", (128, 128), (42, 62, 46))
        bg.paste(fr, (0, 0), fr)
        gfs.append(bg)
    gfs[0].save(path, save_all=True, append_images=gfs[1:], duration=duration_ms, loop=0)


# ============================================================
# 1. 清爽水蓝史莱姆娘 16 帧骨架动画（待机 16f + 行走 16f）
# ============================================================

def build_slime_16f():
    raw = Image.open(SLIME_SRC)
    w_all, h_all = raw.size
    cells = split_row_by_gutters(remove_white_bg_flood(raw.crop((0, 0, w_all, h_all // 2))), 4)
    master = cells[0].crop(cells[0].getbbox())
    w, h = master.size
    arr = np.array(master, dtype=np.uint8)

    # 基于 slime_master_grid.png (177x326) 精准剥离五层：
    # - leg_l: u in [0.24, 0.56], v >= 0.795（向上延伸一段水蓝大腿根藏于裙底）
    # - leg_r: u in [0.58, 0.91], v >= 0.795
    # - arm_l (前景左臂): u < 0.42 & v in [0.47, 0.78]，避开裙子左侧（裙左斜边约 u = 0.36 at v=0.60 -> 0.24 at v=0.78）
    # - arm_r (远景右臂): u > 0.73 & v in [0.48, 0.76]，避开裙子右侧（裙右斜边约 u = 0.72 at v=0.52 -> 0.89 at v=0.75）
    body = np.zeros_like(arr)
    leg_l = np.zeros_like(arr)
    leg_r = np.zeros_like(arr)
    arm_l = np.zeros_like(arr)
    arm_r = np.zeros_like(arr)

    for y in range(h):
        v = y / float(h)
        # 左臂与裙子斜分界（止步于裙荷叶边上方 v<=0.725，绝不切到荷叶裙角）
        u_arm_l_cut = 0.415 - max(0.0, (v - 0.49) / 0.24) * 0.125
        u_arm_r_cut = 0.725 + max(0.0, (v - 0.50) / 0.25) * 0.175
        for x in range(w):
            if arr[y, x, 3] == 0:
                continue
            u = x / float(w)
            if v >= 0.822:
                if u < 0.565:
                    leg_l[y, x] = arr[y, x]
                else:
                    leg_r[y, x] = arr[y, x]
            elif 0.48 <= v <= 0.735 and u < u_arm_l_cut:
                arm_l[y, x] = arr[y, x]
            elif 0.50 <= v <= 0.745 and u > u_arm_r_cut:
                arm_r[y, x] = arr[y, x]
            else:
                body[y, x] = arr[y, x]

    leg_l = keep_largest_component(leg_l)
    leg_r = keep_largest_component(leg_r)
    arm_l = keep_largest_component(arm_l)
    arm_r = keep_largest_component(arm_r)

    # 给双腿向上补一段水蓝大腿根（藏在荷叶裙后方），确保迈步大角度旋转时永不与裙底脱节
    def extend_leg_top(leg_arr, x0_u, x1_u, top_v=0.74, bot_v=0.82):
        im = Image.fromarray(leg_arr, "RGBA")
        bridge = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(bridge)
        d.rectangle(
            [int(x0_u * w), int(top_v * h), int(x1_u * w), int(bot_v * h)],
            fill=(136, 226, 240, 255),
            outline=(26, 62, 86, 255),
            width=2,
        )
        bridge.alpha_composite(im)
        return bridge

    leg_l_im = extend_leg_top(leg_l, 0.34, 0.51)
    leg_r_im = extend_leg_top(leg_r, 0.63, 0.79)

    # 给左右双臂肩端略补圆润水蓝肩关节（防摆臂露细缝）
    def pad_arm_shoulder(arm_arr, cx_u, cy_u, rad_u=0.055):
        im = Image.fromarray(arm_arr, "RGBA")
        bridge = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(bridge)
        rx, ry = int(rad_u * w), int(rad_u * w)
        cx, cy = int(cx_u * w), int(cy_u * h)
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(148, 232, 244, 255), outline=(26, 62, 86, 255), width=2)
        bridge.alpha_composite(im)
        return bridge

    arm_l_im = pad_arm_shoulder(arm_l, 0.39, 0.52, 0.050)
    arm_r_im = pad_arm_shoulder(arm_r, 0.74, 0.54, 0.045)
    body_im = Image.fromarray(body, "RGBA")

    # 保存剥离层检查图
    lqa = Image.new("RGBA", (w * 5 + 36, h + 20), (42, 62, 46, 255))
    for idx, part in enumerate((body_im, leg_l_im, leg_r_im, arm_l_im, arm_r_im)):
        lqa.paste(part, (6 + idx * (w + 6), 10), part)
    lqa.save(TMP / "slime_rig_layers_qa.png")

    pad = 64
    CW, CH = w + pad * 2, h + pad * 2

    def to_canvas(im):
        c = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
        c.paste(im, (pad, pad), im)
        return c

    c_body = to_canvas(body_im)
    c_leg_l = to_canvas(leg_l_im)
    c_leg_r = to_canvas(leg_r_im)
    c_arm_l = to_canvas(arm_l_im)
    c_arm_r = to_canvas(arm_r_im)

    # 关节枢轴坐标（在大画布上）
    hip_l = (pad + int(0.43 * w), pad + int(0.79 * h))
    hip_r = (pad + int(0.70 * w), pad + int(0.79 * h))
    sh_l = (pad + int(0.40 * w), pad + int(0.51 * h))
    sh_r = (pad + int(0.73 * w), pad + int(0.53 * h))

    anchor_cx = pad + 0.54 * w
    anchor_foot_y = pad + h
    scale = 108.0 / float(h)

    def soft_deform_slime_body(src_body: Image.Image, theta: float, is_walk: bool) -> Image.Image:
        """柔顺水波短发微扬 + 荷叶水裙律动 + 轻盈水灵呼吸缩放（脸部五官严格保护不动）。"""
        arr_b = np.array(src_body, dtype=np.float32)
        arr_b[..., :3] *= (arr_b[..., 3:4] / 255.0)
        H, W = arr_b.shape[:2]
        ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
        u = (xs - pad) / float(w)
        v = (ys - pad) / float(h)

        # 左右发尾微轻盈飘动（避开中间脸部 u in [0.35, 0.80] & v in [0.22, 0.42]）
        w_hair_l = (1.0 - np_ss(0.18, 0.36, u)) * np_ss(0.16, 0.28, v) * (1.0 - np_ss(0.43, 0.50, v))
        w_hair_r = np_ss(0.78, 0.90, u) * np_ss(0.20, 0.32, v) * (1.0 - np_ss(0.43, 0.50, v))
        # 荷叶裙摆 (v in [0.62, 0.84]) 柔和摆动
        w_skirt = np_ss(0.58, 0.70, v) * (1.0 - np_ss(0.83, 0.88, v))

        if is_walk:
            hair_dx = math.sin(theta * 2.0 - 0.6) * (0.024 * w)
            hair_dy = math.cos(theta * 2.0 - 0.6) * (0.014 * h)
            skirt_dx = math.sin(theta - 0.4) * (0.026 * w)
            skirt_dy = math.sin(theta * 2.0 - 0.5) * (0.010 * h)
            breath_sy = 1.0 + math.sin(theta * 2.0) * 0.018
            breath_sx = 1.0 - math.sin(theta * 2.0) * 0.012
        else:
            hair_dx = math.sin(theta - 0.5) * (0.015 * w)
            hair_dy = math.cos(theta - 0.5) * (0.010 * h)
            skirt_dx = math.sin(theta - 0.8) * (0.014 * w)
            skirt_dy = math.sin(theta - 0.3) * (0.008 * h)
            # 果冻水灵呼吸：以脚底/裙底为支点做 ±2.2% 柔和弹性呼吸
            breath_sy = 1.0 + math.sin(theta) * 0.022
            breath_sx = 1.0 - math.sin(theta) * 0.015

        # 围绕躯干下部支点施加柔顺果冻呼吸
        px, py = anchor_cx, pad + 0.82 * h
        sx = px + (xs - px) / breath_sx - (w_hair_l + w_hair_r) * hair_dx - w_skirt * skirt_dx
        sy = py + (ys - py) / breath_sy - (w_hair_l + w_hair_r) * hair_dy - w_skirt * skirt_dy

        sampled = bilinear_sample(arr_b, sx, sy)
        a = sampled[..., 3:4]
        rgb = np.where(a > 1.0, sampled[..., :3] / np.maximum(a / 255.0, 1e-4), 0.0)
        a_clean = np.where(a < 26.0, 0.0, np.where(a > 218.0, 255.0, (a - 26.0) / (218.0 - 26.0) * 255.0))
        out = np.concatenate([np.clip(rgb, 0, 255), np.clip(a_clean, 0, 255)], axis=-1).astype(np.uint8)
        return Image.fromarray(out, "RGBA")

    N = 16
    idle_frames, walk_frames = [], []
    for i in range(N):
        theta = (i / float(N)) * math.pi * 2.0

        # ---- A. 16 帧待机（脚底稳稳贴地，果冻轻弹呼吸 + 头发裙摆柔和律动 + 双臂轻微呼吸）----
        b_idle = soft_deform_slime_body(c_body, theta, is_walk=False)
        arm_breath = math.sin(theta - 0.4) * 4.0
        al_idle = rotate_part(c_arm_l, sh_l, -arm_breath, 0, -math.sin(theta) * 2.5)
        ar_idle = rotate_part(c_arm_r, sh_r, arm_breath, 0, -math.sin(theta) * 2.5)

        comp_i = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
        comp_i.alpha_composite(ar_idle)
        comp_i.alpha_composite(c_leg_r)
        comp_i.alpha_composite(c_leg_l)
        comp_i.alpha_composite(b_idle)
        comp_i.alpha_composite(al_idle)
        im_i = render_anchored_128(comp_i, scale, anchor_cx, anchor_foot_y)
        im_i.save(ASSETS / f"pet_starter_slime_idle_{i}.png", optimize=True)
        idle_frames.append(im_i)

        # ---- B. 16 帧行走（双腿 180° 流畅交替迈步 + 抬膝 + 双手贴身小幅反相摆臂 + 步态双峰轻弹）----
        # 步态相位：sin(theta) > 0 时右腿前迈、左腿后蹬；反相亦然
        stride = math.sin(theta)
        # 每一步（半周期）重心轻盈弹起一次：在迈步最高点抬升 ~7px（高分辨空间，约 2.3px 屏像素）
        bob_y = -abs(math.cos(theta)) * 8.0

        # 左腿（近侧）：与 stride 反相（stride<0 时前迈）
        ang_ll = -stride * 22.0
        lift_ll = max(0.0, -stride) * 7.5   # 向前迈出时柔和抬脚离地
        dx_ll = -stride * 7.0
        # 右腿（远侧）：与 stride 同相（stride>0 时前迈）
        ang_lr = stride * 22.0
        lift_lr = max(0.0, stride) * 7.5
        dx_lr = stride * 7.0

        # 双手协调反相小幅摆动（严格收在 ±11° 以内，绝不夸张前伸！）
        ang_al = stride * 11.0    # 左腿后蹬时左臂自然微前摆
        ang_ar = -stride * 10.0

        b_walk = soft_deform_slime_body(c_body, theta, is_walk=True)
        ll_w = rotate_part(c_leg_l, hip_l, ang_ll, dx_ll, bob_y * 0.45 - lift_ll)
        lr_w = rotate_part(c_leg_r, hip_r, ang_lr, dx_lr, bob_y * 0.45 - lift_lr)
        al_w = rotate_part(c_arm_l, sh_l, ang_al, 0, bob_y)
        ar_w = rotate_part(c_arm_r, sh_r, ang_ar, 0, bob_y)

        comp_w = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
        comp_w.alpha_composite(ar_w)
        comp_w.alpha_composite(lr_w)
        comp_w.alpha_composite(ll_w)
        comp_w.alpha_composite(b_walk, (0, int(round(bob_y))))
        comp_w.alpha_composite(al_w)
        # 轻快小前倾 2.2° + 轻微左右步态倾角
        im_w = render_anchored_128(comp_w, scale, anchor_cx, anchor_foot_y, tilt_deg=-2.2 + stride * 1.2)
        im_w.save(ASSETS / f"enemy_starter_slime_{i}.png", optimize=True)
        walk_frames.append(im_w)

    # 输出 QA 展开图 & 动图预览
    qa = Image.new("RGBA", (128 * 8 + 56, 128 * 4 + 64), (42, 62, 46, 255))
    d = ImageDraw.Draw(qa)
    rows = [idle_frames[:8], idle_frames[8:], walk_frames[:8], walk_frames[8:]]
    for r, row in enumerate(rows):
        y0 = 14 + r * 136
        d.line([(10, y0 + 122), (qa.width - 10, y0 + 122)], fill=(90, 120, 95, 150), width=1)
        for c, fr in enumerate(row):
            qa.paste(fr, (14 + c * 132, y0), fr)
    qa.save(TMP / "slime_16f_qa.png")
    save_gif(idle_frames, TMP / "slime_16f_idle.gif", 66)
    save_gif(walk_frames, TMP / "slime_16f_walk.gif", 55)
    print("清爽水蓝史莱姆娘 16 帧待机 + 16 帧行走生成完毕！")


# ============================================================
# 2. 苍翠狼娘 16 帧骨架动画（低幅柔尾待机 16f + 敏捷奔跑 16f）
# ============================================================

def build_wolf_16f():
    raw = Image.open(WOLF_SRC)
    w_all, h_all = raw.size
    cells = split_row_by_gutters(remove_white_bg_flood(raw.crop((0, 0, w_all, h_all // 2))), 4)
    master = cells[0].crop(cells[0].getbbox())
    w, h = master.size
    arr = np.array(master, dtype=np.uint8)

    # 基于 wolf_master_grid.png (227x357) 精准剥离六层：
    # - tail: 左侧蓬松银翠大尾 u < 0.485 & v >= 0.77（避开左爪手套 u>=0.32 & v<=0.82 与左靴 u>=0.43 & v>=0.83）
    # - leg_l (左靴腿): u in [0.42, 0.65], v >= 0.795
    # - leg_r (右靴腿): u in [0.65, 0.92], v >= 0.795
    # - arm_l (前景左爪臂): u in [0.32, 0.565], v in [0.51, 0.825]
    # - arm_r (远景右爪臂): u in [0.78, 0.98], v in [0.56, 0.815]
    # - body: 其余完整头部、双狼耳、围巾、森林游侠裙装
    body = np.zeros_like(arr)
    tail = np.zeros_like(arr)
    leg_l = np.zeros_like(arr)
    leg_r = np.zeros_like(arr)
    arm_l = np.zeros_like(arr)
    arm_r = np.zeros_like(arr)

    for y in range(h):
        v = y / float(h)
        for x in range(w):
            if arr[y, x, 3] == 0:
                continue
            u = x / float(w)
            # 1) 左侧大尾（在 v>=0.765 且 u<0.45，并在 v in [0.765,0.82] 严格避开左爪 u>0.335）
            in_tail = (
                (v >= 0.765 and u < 0.335)
                or (v >= 0.825 and u < 0.435)
                or (0.81 <= v < 0.825 and u < 0.385)
            )
            if in_tail:
                tail[y, x] = arr[y, x]
            # 2) 前景左臂与大爪手套（严控右边界 u<=0.538 与底边 v<=0.802，不带膝盖皮肤）
            elif (0.51 <= v <= 0.60 and 0.42 <= u <= 0.54) or (0.60 < v <= 0.802 and 0.315 <= u <= 0.538):
                arm_l[y, x] = arr[y, x]
            # 3) 远景右臂与爪套（u >= 0.795, v 0.55..0.80）
            elif 0.55 <= v <= 0.80 and u >= 0.795:
                arm_r[y, x] = arr[y, x]
            # 4) 双腿与战靴（v >= 0.795，左右靴以 u=0.648 分界）
            elif v >= 0.795:
                if u < 0.648:
                    leg_l[y, x] = arr[y, x]
                else:
                    leg_r[y, x] = arr[y, x]
            else:
                body[y, x] = arr[y, x]

    tail = keep_largest_component(tail)
    leg_l = keep_largest_component(leg_l)
    leg_r = keep_largest_component(leg_r)
    arm_l = keep_largest_component(arm_l)
    arm_r = keep_largest_component(arm_r)

    # 在 body 左臂后方仅补紧贴腰线的细条深绿游侠裙（严格收在 u 0.50..0.59 内，绝不外溢到左臂外侧！）
    body_im = Image.fromarray(body, "RGBA")
    bd = ImageDraw.Draw(body_im)
    bd.polygon(
        [
            (int(0.51 * w), int(0.57 * h)),
            (int(0.59 * w), int(0.57 * h)),
            (int(0.59 * w), int(0.77 * h)),
            (int(0.49 * w), int(0.77 * h)),
        ],
        fill=(34, 72, 46, 255),
        outline=(22, 34, 24, 255),
        width=2,
    )
    # 恢复原 body 像素到最上层（只填充原先透明的空洞）
    body_orig = Image.fromarray(body, "RGBA")
    body_im.alpha_composite(body_orig)

    # 给大尾巴向右侧腰臀后方延伸一段银白色尾根，确保柔顺摇摆时尾根藏在裙后绝不脱节！
    tail_raw = Image.fromarray(tail, "RGBA")
    tail_im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    td = ImageDraw.Draw(tail_im)
    td.polygon(
        [
            (int(0.32 * w), int(0.79 * h)),
            (int(0.56 * w), int(0.74 * h)),
            (int(0.57 * w), int(0.84 * h)),
            (int(0.38 * w), int(0.92 * h)),
        ],
        fill=(196, 208, 206, 255),
        outline=(28, 38, 32, 255),
        width=2,
    )
    tail_im.alpha_composite(tail_raw)

    # 给双腿向上补一段肤色大腿根（藏在裙底后方），确保大步奔跑永不脱节
    def extend_wolf_leg(leg_arr, x0_u, x1_u):
        im = Image.fromarray(leg_arr, "RGBA")
        br = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(br)
        d.rectangle([int(x0_u * w), int(0.74 * h), int(x1_u * w), int(0.82 * h)],
                    fill=(242, 200, 174, 255), outline=(40, 28, 24, 255), width=2)
        br.alpha_composite(im)
        return br

    leg_l_im = extend_wolf_leg(leg_l, 0.49, 0.62)
    leg_r_im = extend_wolf_leg(leg_r, 0.68, 0.80)

    arm_l_im = Image.fromarray(arm_l, "RGBA")
    arm_r_im = Image.fromarray(arm_r, "RGBA")

    # 保存狼娘 6 层骨架检查图
    lqa = Image.new("RGBA", (w * 6 + 42, h + 20), (42, 62, 46, 255))
    for idx, part in enumerate((body_im, tail_im, leg_l_im, leg_r_im, arm_l_im, arm_r_im)):
        lqa.paste(part, (6 + idx * (w + 6), 10), part)
    lqa.save(TMP / "wolf_rig_layers_qa.png")

    pad = 72
    CW, CH = w + pad * 2, h + pad * 2

    def to_canvas(im):
        c = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
        c.paste(im, (pad, pad), im)
        return c

    c_body = to_canvas(body_im)
    c_tail = to_canvas(tail_im)
    c_leg_l = to_canvas(leg_l_im)
    c_leg_r = to_canvas(leg_r_im)
    c_arm_l = to_canvas(arm_l_im)
    c_arm_r = to_canvas(arm_r_im)

    # 关节枢轴坐标
    tail_root = (pad + int(0.54 * w), pad + int(0.79 * h))
    hip_l = (pad + int(0.56 * w), pad + int(0.79 * h))
    hip_r = (pad + int(0.74 * w), pad + int(0.79 * h))
    sh_l = (pad + int(0.49 * w), pad + int(0.54 * h))
    sh_r = (pad + int(0.80 * w), pad + int(0.58 * h))

    anchor_cx = pad + 0.63 * w
    anchor_foot_y = pad + h
    scale = 112.0 / float(h)

    def deform_wolf_tail(src_tail: Image.Image, base_deg: float, tip_flex_deg: float) -> Image.Image:
        """对独立蓬松大尾施加连续柔性弯摆（尾根微转 + 尾尖柔顺二次弯曲滞后），绝不生硬甩动！"""
        arr_t = np.array(src_tail, dtype=np.float32)
        arr_t[..., :3] *= (arr_t[..., 3:4] / 255.0)
        H, W = arr_t.shape[:2]
        px, py = float(tail_root[0]), float(tail_root[1])
        span = max(1.0, 0.54 * w)
        ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
        dx, dy = xs - px, ys - py
        dist = np.clip(np.hypot(dx, dy) / span, 0.0, 1.3)
        # 逆向映射：正角=尾尖向下微压，负角=尾尖轻柔上翘
        rad = np.radians(base_deg + tip_flex_deg * (dist ** 1.5))
        c, s = np.cos(rad), np.sin(rad)
        sx = px + dx * c - dy * s
        sy = py + dx * s + dy * c
        sampled = bilinear_sample(arr_t, sx, sy)
        a = sampled[..., 3:4]
        rgb = np.where(a > 1.0, sampled[..., :3] / np.maximum(a / 255.0, 1e-4), 0.0)
        a_clean = np.where(a < 26.0, 0.0, np.where(a > 218.0, 255.0, (a - 26.0) / (218.0 - 26.0) * 255.0))
        out = np.concatenate([np.clip(rgb, 0, 255), np.clip(a_clean, 0, 255)], axis=-1).astype(np.uint8)
        return Image.fromarray(out, "RGBA")

    def deform_wolf_body(src_body: Image.Image, theta: float, is_walk: bool, ear_twitch: float = 0.0) -> Image.Image:
        """狼娘躯干自然呼吸 + 俏皮狼耳轻抖 + 绿围巾发尾微动（五官 100% 锐利不动）。"""
        arr_b = np.array(src_body, dtype=np.float32)
        arr_b[..., :3] *= (arr_b[..., 3:4] / 255.0)
        H, W = arr_b.shape[:2]
        ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
        u = (xs - pad) / float(w)
        v = (ys - pad) / float(h)

        # 左/右狼耳尖（v < 0.20）俏皮轻动
        w_ear_l = (1.0 - np_ss(0.14, 0.22, v)) * (1.0 - np_ss(0.55, 0.65, u))
        w_ear_r = (1.0 - np_ss(0.14, 0.22, v)) * np_ss(0.65, 0.75, u)
        # 围巾结与左侧发尾（u < 0.48, v in [0.35, 0.56]）
        w_scarf = (1.0 - np_ss(0.36, 0.50, u)) * np_ss(0.34, 0.44, v) * (1.0 - np_ss(0.54, 0.60, v))

        if is_walk:
            ear_dy = math.sin(theta * 2.0 - 0.5) * (0.014 * h)
            scarf_dx = math.sin(theta * 2.0 - 0.6) * (0.022 * w)
            breath_sy = 1.0 + math.sin(theta * 2.0) * 0.014
        else:
            ear_dy = ear_twitch * (0.018 * h)
            scarf_dx = math.sin(theta - 0.5) * (0.010 * w)
            breath_sy = 1.0 + math.sin(theta) * 0.018

        px, py = anchor_cx, pad + 0.80 * h
        sx = px + (xs - px) - w_scarf * scarf_dx - w_ear_l * (ear_twitch * 0.016 * w)
        sy = py + (ys - py) / breath_sy - (w_ear_l + w_ear_r * 0.6) * ear_dy

        sampled = bilinear_sample(arr_b, sx, sy)
        a = sampled[..., 3:4]
        rgb = np.where(a > 1.0, sampled[..., :3] / np.maximum(a / 255.0, 1e-4), 0.0)
        a_clean = np.where(a < 26.0, 0.0, np.where(a > 218.0, 255.0, (a - 26.0) / (218.0 - 26.0) * 255.0))
        out = np.concatenate([np.clip(rgb, 0, 255), np.clip(a_clean, 0, 255)], axis=-1).astype(np.uint8)
        return Image.fromarray(out, "RGBA")

    N = 16
    idle_frames, walk_frames = [], []
    for i in range(N):
        theta = (i / float(N)) * math.pi * 2.0

        # ---- A. 16 帧待机（柔和低幅摆尾 -8°..+7° + 尾尖滞后柔弯 + 第10~13帧耳尖轻抖 + 稳固站姿）----
        t_deg = math.sin(theta) * 7.5
        t_flex = math.cos(theta) * 7.0   # 尾尖滞后柔性摆动
        tail_i = deform_wolf_tail(c_tail, t_deg, t_flex)
        # 在帧 10..13 触发一次可爱灵动的耳尖微颤
        ear_tw = math.sin((i - 9) / 4.0 * math.pi) if 10 <= i <= 13 else 0.0
        body_i = deform_wolf_body(c_body, theta, is_walk=False, ear_twitch=ear_tw)
        arm_b = math.sin(theta - 0.3) * 3.0
        al_i = rotate_part(c_arm_l, sh_l, -arm_b, 0, -math.sin(theta) * 2.5)
        ar_i = rotate_part(c_arm_r, sh_r, arm_b, 0, -math.sin(theta) * 2.5)

        comp_i = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
        comp_i.alpha_composite(tail_i)
        comp_i.alpha_composite(ar_i)
        comp_i.alpha_composite(c_leg_r)
        comp_i.alpha_composite(c_leg_l)
        comp_i.alpha_composite(body_i)
        comp_i.alpha_composite(al_i)
        im_i = render_anchored_128(comp_i, scale, anchor_cx, anchor_foot_y, target_cx=68)
        im_i.save(ASSETS / f"pet_wolf_idle_{i}.png", optimize=True)
        idle_frames.append(im_i)

        # ---- B. 16 帧敏捷奔跑/小跑（180° 交替步幅 ±25° + 反相摆臂 ±20° + 尾巴自然柔顺流线摆动）----
        stride = math.sin(theta)
        bob_y = -abs(math.cos(theta)) * 10.5

        ang_ll = -stride * 25.0
        lift_ll = max(0.0, -stride) * 10.0
        dx_ll = -stride * 10.0

        ang_lr = stride * 25.0
        lift_lr = max(0.0, stride) * 10.0
        dx_lr = stride * 10.0

        # 狼爪手套充满活力的自然反相摆臂
        ang_al = stride * 20.0
        ang_ar = -stride * 18.0

        # 跑动时尾巴柔和舒展摆动（不猛抬过高！范围约 -10°..+8° + 柔性波浪）
        tail_w = deform_wolf_tail(c_tail, -2.0 + math.sin(theta * 2.0 - 0.7) * 7.5, math.cos(theta * 2.0 - 0.7) * 8.5)
        body_w = deform_wolf_body(c_body, theta, is_walk=True)
        ll_w = rotate_part(c_leg_l, hip_l, ang_ll, dx_ll, bob_y * 0.45 - lift_ll)
        lr_w = rotate_part(c_leg_r, hip_r, ang_lr, dx_lr, bob_y * 0.45 - lift_lr)
        al_w = rotate_part(c_arm_l, sh_l, ang_al, 0, bob_y)
        ar_w = rotate_part(c_arm_r, sh_r, ang_ar, 0, bob_y)

        comp_w = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
        comp_w.alpha_composite(tail_w, (0, int(round(bob_y * 0.8))))
        comp_w.alpha_composite(ar_w)
        comp_w.alpha_composite(lr_w)
        comp_w.alpha_composite(ll_w)
        comp_w.alpha_composite(body_w, (0, int(round(bob_y))))
        comp_w.alpha_composite(al_w)
        im_w = render_anchored_128(comp_w, scale, anchor_cx, anchor_foot_y, target_cx=68, tilt_deg=-3.6 + stride * 1.4)
        im_w.save(ASSETS / f"enemy_wolf_{i}.png", optimize=True)
        walk_frames.append(im_w)

    qa = Image.new("RGBA", (128 * 8 + 56, 128 * 4 + 64), (42, 62, 46, 255))
    d = ImageDraw.Draw(qa)
    rows = [idle_frames[:8], idle_frames[8:], walk_frames[:8], walk_frames[8:]]
    for r, row in enumerate(rows):
        y0 = 14 + r * 136
        d.line([(10, y0 + 122), (qa.width - 10, y0 + 122)], fill=(90, 120, 95, 150), width=1)
        for c, fr in enumerate(row):
            qa.paste(fr, (14 + c * 132, y0), fr)
    qa.save(TMP / "wolf_16f_qa.png")
    save_gif(idle_frames, TMP / "wolf_16f_idle.gif", 66)
    save_gif(walk_frames, TMP / "wolf_16f_walk.gif", 52)
    print("苍翠狼娘 16 帧待机 + 16 帧奔跑生成完毕！")


def main():
    build_slime_16f()
    build_wolf_16f()


if __name__ == "__main__":
    main()
