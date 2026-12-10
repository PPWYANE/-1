"""v0.49.0 主角（银发白裙）**24 帧分层骨架高流畅跑步**生成器：
- hero_side_0..23.png (24帧侧面跑步：独立双高跟小腿 180° 流畅交替奔跑+膝盖微屈抬腿，蓬松两层白裙与长银发行波飘逸)
- hero_back_0..23.png (24帧背面跑步：长银发行波飘摆 + 双层蕾丝白裙柔顺起伏 + 步态双峰重心律动)

严格从原始 6 帧备份 `素材/主角素材/旧版6帧备份/` 构建，在 2x 超采样（256x256）空间完成分层形变再缩回 128x128，
零双腿重影、零帧间跳变、头部王冠与红瞳 100% 锐利！
"""
import math
from collections import deque
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(r"E:\workbuddy")
ASSETS = ROOT / "game" / "assets"
HERO_BAK = ROOT / "素材" / "主角素材" / "旧版6帧备份"
TMP = ROOT / "_tmp"
TMP.mkdir(exist_ok=True)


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


def save_gif(frames, path: Path, duration_ms: int):
    gfs = []
    for fr in frames:
        bg = Image.new("RGB", (128, 128), (42, 62, 46))
        bg.paste(fr, (0, 0), fr)
        gfs.append(bg)
    gfs[0].save(path, save_all=True, append_images=gfs[1:], duration=duration_ms, loop=0)


# ============================================================
# 1. 主角侧面 24 帧（独立高跟双腿 + 灰色裙内衬 + 前景白裙银发）
# ============================================================

def build_hero_side_24f():
    # 以 hero_side_0.png 为 2x 超采样母版 (256x256)
    src128 = Image.open(HERO_BAK / "hero_side_0.png").convert("RGBA")
    src = src128.resize((256, 256), Image.Resampling.NEAREST)
    arr = np.array(src, dtype=np.uint8)
    H, W = 256, 256

    # 基于 hero_side_grid.png (256x256) 实测分界：
    # - 上半身 + 前景提起的白色荷叶裙：y < 204（左侧白裙尾到 y=206，右侧白裙角到 y=202）
    # - 前右腿（纤细肤色小腿 + 完整清晰白高跟鞋）：x in [132..174], y in [198..255]
    # - 后方裙内衬灰影（y >= 200）：填补两腿背后区域，保持优雅长裙层次
    upper = np.zeros_like(arr)
    train = np.zeros_like(arr)
    front_leg = np.zeros_like(arr)

    for y in range(H):
        v = y / 256.0
        # 白色蕾丝前裙下沿曲线 y_hem(u)
        for x in range(W):
            r, g, b, a = arr[y, x]
            if a == 0:
                continue
            u = x / 256.0
            # 前裙底边轮廓：左端(u=0.22)约 v=0.80 -> 中段(u=0.50)约 v=0.80 -> 右裙角(u=0.72)约 v=0.775
            if u < 0.30:
                v_hem = 0.77 + (u - 0.22) * 0.35
            elif u < 0.62:
                v_hem = 0.802
            else:
                v_hem = 0.802 - (u - 0.62) * 0.28

            if v < v_hem:
                upper[y, x] = arr[y, x]
            else:
                # 下半区分离【清晰前右腿】与【裙底内衬】
                # 前右腿位于 u in [0.51, 0.68], v >= 0.792（肤色/白鞋/暗描边）
                # 左后腿（u in [0.30, 0.45], v in [0.80, 0.91]）从内衬中剔除并用灰影填补
                in_front_leg = (
                    (0.515 <= u <= 0.605 and 0.790 <= v <= 0.920)
                    or (0.545 <= u <= 0.678 and 0.905 <= v <= 0.995)
                )
                in_old_back_leg = (0.31 <= u <= 0.44 and 0.795 <= v <= 0.915)
                if in_front_leg:
                    # 排除小腿两侧紧挨着的纯灰阴影裙里像素（v < 0.915 的低饱和中灰），让双腿轮廓 100% 纤细干净！
                    sat = max(int(r), int(g), int(b)) - min(int(r), int(g), int(b))
                    lum = (int(r) + int(g) + int(b)) / 3.0
                    if v < 0.915 and sat < 18 and 95 <= lum <= 190:
                        train[y, x] = arr[y, x]
                    else:
                        front_leg[y, x] = arr[y, x]
                elif not in_old_back_leg:
                    # 保留后方裙尾内衬（灰白内里）
                    train[y, x] = arr[y, x]

    front_leg = keep_largest_component(front_leg)

    # 给前腿向上补一小段圆润肤色大腿根（藏在白色蕾丝前裙后方），确保奔跑大步摆动永不脱节
    leg_f_im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(leg_f_im)
    ld.polygon(
        [(136, 186), (149, 186), (153, 210), (138, 210)],
        fill=(242, 200, 184, 255),
        outline=(54, 34, 38, 255),
        width=2,
    )
    leg_f_im.alpha_composite(Image.fromarray(front_leg, "RGBA"))

    # 后腿复用清晰前腿并略微压暗 0.86x 体现景深层次！
    lf_arr = np.array(leg_f_im, dtype=np.float32)
    lb_arr = lf_arr.copy()
    lb_arr[..., :3] *= 0.86
    leg_b_im = Image.fromarray(np.clip(lb_arr, 0, 255).astype(np.uint8), "RGBA")

    # 修补裙底灰影内衬：用顺滑曲线与柔和暗部渐变填充旧后腿留白，绝不出现生硬平直灰块！
    train_im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    td = ImageDraw.Draw(train_im)
    td.polygon(
        [(78, 204), (160, 198), (156, 216), (138, 232), (108, 238), (78, 234)],
        fill=(132, 128, 138, 255),
    )
    td.polygon(
        [(82, 214), (148, 208), (134, 230), (106, 236), (82, 232)],
        fill=(152, 148, 158, 255),
    )
    train_im.alpha_composite(Image.fromarray(train, "RGBA"))

    upper_im = Image.fromarray(upper, "RGBA")

    # 保存侧面 4 层骨架检查图
    lqa = Image.new("RGBA", (W * 4 + 30, H + 20), (42, 62, 46, 255))
    for idx, p in enumerate((upper_im, train_im, leg_f_im, leg_b_im)):
        lqa.paste(p, (6 + idx * (W + 6), 10), p)
    lqa.save(TMP / "hero_side_layers_qa.png")

    hip = (142, 196)  # 髋关节在 256x256 画布上的旋转支点

    def deform_upper_and_train(im_layer: Image.Image, theta: float, is_train: bool = False) -> Image.Image:
        """对飘逸长银发、两层蕾丝白裙与裙尾施加行波飘动（头部王冠与红瞳 100% 锐利不动！）。"""
        a = np.array(im_layer, dtype=np.float32)
        a[..., :3] *= (a[..., 3:4] / 255.0)
        ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
        u, v = xs / 256.0, ys / 256.0

        # 左侧长银发飘尾 (u < 0.46, v in [0.28, 0.62])
        w_hair = (1.0 - np_ss(0.32, 0.46, u)) * np_ss(0.24, 0.36, v) * (1.0 - np_ss(0.56, 0.66, v))
        h_dist = np.clip((0.46 - u) / 0.25, 0.0, 1.3)
        hair_dx = np.sin(theta * 2.0 - h_dist * 1.4) * 5.0 * h_dist
        hair_dy = np.cos(theta * 2.0 - h_dist * 1.4) * 4.0 * h_dist

        # 两层白裙与裙摆行波 (v >= 0.56)
        w_skirt = np_ss(0.54, 0.64, v)
        s_dist = np.clip((v - 0.54) / 0.36, 0.0, 1.2)
        skirt_dx = np.sin(theta * 2.0 - s_dist * 1.2) * (6.0 if is_train else 4.8) * s_dist
        skirt_dy = np.cos(theta * 2.0 - 0.4) * 2.8 * s_dist

        sx = xs - w_hair * hair_dx - w_skirt * skirt_dx
        sy = ys - w_hair * hair_dy - w_skirt * skirt_dy

        sampled = bilinear_sample(a, sx, sy)
        al = sampled[..., 3:4]
        rgb = np.where(al > 1.0, sampled[..., :3] / np.maximum(al / 255.0, 1e-4), 0.0)
        a_clean = np.where(al < 28.0, 0.0, np.where(al > 218.0, 255.0, (al - 28.0) / (218.0 - 28.0) * 255.0))
        out = np.concatenate([np.clip(rgb, 0, 255), np.clip(a_clean, 0, 255)], axis=-1).astype(np.uint8)
        return Image.fromarray(out, "RGBA")

    def pose_hero_leg(leg_im: Image.Image, phase: float, x_offset: float) -> Image.Image:
        """优雅跑步腿部运动学：
        - phase ∈ [0, 2π)：前摆抬膝(sin>0 -> 轻快向前上方屈伸)，蹬地后摆(sin<0 -> 贴地向后舒展并轻勾脚跟！)
        """
        s = math.sin(phase)
        c = math.cos(phase)
        # 向前迈步最高摆角 +24°（注意原图前腿已向前伸约 12°，所以偏移区间约 [-48°(后蹬勾脚) .. +14°(前伸迈步)]）
        ang = -16.0 + s * 30.0
        # 向前摆动(c > 0)或后勾脚跟(s < -0.3)时脚离地轻盈抬起，触地蹬伸时稳稳落到脚底线
        lift = max(0.0, c) * 14.0 + max(0.0, -s - 0.25) * 12.0
        dx = x_offset + s * 10.0
        rot = leg_im.rotate(ang, resample=Image.Resampling.BICUBIC, center=hip)
        out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        out.paste(rot, (int(round(dx)), int(round(-lift))), rot)
        return out

    N = 24
    frames = []
    for i in range(N):
        theta = (i / float(N)) * math.pi * 2.0
        # 每步轻盈重心上下起伏（双峰 sin(2θ)，约 ±4.5px @256 = ±2.2px @128）
        bob_y = int(round(-abs(math.cos(theta)) * 6.5))

        tr_i = deform_upper_and_train(train_im, theta, is_train=True)
        up_i = deform_upper_and_train(upper_im, theta, is_train=False)
        lb_i = pose_hero_leg(leg_b_im, theta + math.pi, x_offset=-12.0)
        lf_i = pose_hero_leg(leg_f_im, theta, x_offset=-2.0)

        comp = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        comp.alpha_composite(tr_i, (0, bob_y))
        comp.alpha_composite(lb_i, (0, int(round(bob_y * 0.45))))
        comp.alpha_composite(lf_i, (0, int(round(bob_y * 0.45))))
        comp.alpha_composite(up_i, (0, bob_y))

        # 轻度跑步前倾微律动
        tilt = -1.2 + math.sin(theta * 2.0) * 1.1
        comp = comp.rotate(tilt, resample=Image.Resampling.BICUBIC, center=(128, 224))
        fr128 = comp.resize((128, 128), Image.Resampling.LANCZOS)
        fr128.save(ASSETS / f"hero_side_{i}.png", optimize=True)
        frames.append(fr128)

    qa = Image.new("RGBA", (128 * 8 + 56, 128 * 3 + 52), (42, 62, 46, 255))
    d = ImageDraw.Draw(qa)
    for r in range(3):
        y0 = 14 + r * 136
        d.line([(10, y0 + 122), (qa.width - 10, y0 + 122)], fill=(90, 120, 95, 150), width=1)
        for c in range(8):
            qa.paste(frames[r * 8 + c], (14 + c * 132, y0), frames[r * 8 + c])
    qa.save(TMP / "hero_side_24f_qa.png")
    save_gif(frames, TMP / "hero_side_24f.gif", 32)
    print("主角侧面 24 帧高流畅跑步生成完毕！")


# ============================================================
# 2. 主角背面 24 帧（长银发行波飘摆 + 双层白裙轻舞 + 步伐律动）
# ============================================================

def build_hero_back_24f():
    src128 = Image.open(HERO_BAK / "hero_back_0.png").convert("RGBA")
    src = src128.resize((256, 256), Image.Resampling.NEAREST)
    arr = np.array(src, dtype=np.float32)
    arr[..., :3] *= (arr[..., 3:4] / 255.0)
    H, W = 256, 256
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    u, v = xs / 256.0, ys / 256.0

    # 后方飘逸银发尾 (v in [0.30, 0.64], 向左外延飘摆)
    w_hair = np_ss(0.28, 0.38, v) * (1.0 - np_ss(0.58, 0.68, v)) * (1.0 - np_ss(0.60, 0.72, u))
    h_dist = np.clip((0.62 - u) / 0.34, 0.0, 1.3)
    # 蓬松双层白长裙 (v >= 0.54)
    w_skirt = np_ss(0.52, 0.64, v)
    s_dist = np.clip((v - 0.52) / 0.44, 0.0, 1.2)

    N = 24
    frames = []
    for i in range(N):
        theta = (i / float(N)) * math.pi * 2.0
        # 步态双峰轻盈上下起伏 + 左右交替迈步带来的优雅裙摆与银发摇曳
        bob_y = -abs(math.cos(theta)) * 5.8
        hair_dx = np.sin(theta - h_dist * 1.1) * 7.5 * h_dist
        hair_dy = np.cos(theta * 2.0 - h_dist * 1.0) * 4.5 * h_dist
        skirt_dx = np.sin(theta - s_dist * 1.2) * 8.5 * s_dist
        skirt_dy = np.sin(theta * 2.0 - s_dist * 0.9) * 3.5 * s_dist

        # 轻微左右交替重心倾斜 (±1.8°)
        tilt_rad = math.radians(math.sin(theta) * 1.8)
        cx, cy = 128.0, 232.0
        dx, dy = xs - cx, ys - cy
        rx = cx + dx * math.cos(tilt_rad) - dy * math.sin(tilt_rad)
        ry = cy + dx * math.sin(tilt_rad) + dy * math.cos(tilt_rad)

        sx = rx - w_hair * hair_dx - w_skirt * skirt_dx
        sy = ry - bob_y - w_hair * hair_dy - w_skirt * skirt_dy

        sampled = bilinear_sample(arr, sx, sy)
        al = sampled[..., 3:4]
        rgb = np.where(al > 1.0, sampled[..., :3] / np.maximum(al / 255.0, 1e-4), 0.0)
        a_clean = np.where(al < 28.0, 0.0, np.where(al > 218.0, 255.0, (al - 28.0) / (218.0 - 28.0) * 255.0))
        out = np.concatenate([np.clip(rgb, 0, 255), np.clip(a_clean, 0, 255)], axis=-1).astype(np.uint8)
        fr128 = Image.fromarray(out, "RGBA").resize((128, 128), Image.Resampling.LANCZOS)
        fr128.save(ASSETS / f"hero_back_{i}.png", optimize=True)
        frames.append(fr128)

    qa = Image.new("RGBA", (128 * 8 + 56, 128 * 3 + 52), (42, 62, 46, 255))
    d = ImageDraw.Draw(qa)
    for r in range(3):
        y0 = 14 + r * 136
        d.line([(10, y0 + 122), (qa.width - 10, y0 + 122)], fill=(90, 120, 95, 150), width=1)
        for c in range(8):
            qa.paste(frames[r * 8 + c], (14 + c * 132, y0), frames[r * 8 + c])
    qa.save(TMP / "hero_back_24f_qa.png")
    save_gif(frames, TMP / "hero_back_24f.gif", 32)
    print("主角背面 24 帧高流畅跑步生成完毕！")


def main():
    build_hero_side_24f()
    build_hero_back_24f()


if __name__ == "__main__":
    main()
