"""从 AI 按原微像素画风精绘的盘羊卷角参考图提取高阶「盘羊卷曲龙角」透明贴片，
并通过 **精确二维刚体头部模板匹配（dx, dy, 俯仰旋转角 ang）** 逐帧死锁到龙娘头骨上！

彻底解决「盘角不随身体动、像贴在外面」的问题：
1. 以基准帧（enemy_dragon_blue_0 / enemy_dragon_red_0）的脸部+刘海刚体区域为模板，
   对全部 58 帧（16行走 + 8待机 + 4攻击 + 眨眼 × 蓝/红双龙）逐帧搜索最优 (dx, dy, ang)（1° 旋转精度）。
2. 将旧小弯角擦除掩码与精绘盘羊角贴片**同步施加完全一致的 (dx, dy, ang) 刚体变换**，确保角根 100% 锁死在太阳穴发际线上。
3. 远侧右角采用「发后遮挡」合成（仅在发丝外侧显露，不盖住前刘海与脸颊），近侧左盘角自然压在鬓角上方，真正长在头上！
"""
import colorsys
from collections import deque
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(r"E:\workbuddy")
ASSETS = ROOT / "game" / "assets"
REF_DIR = ROOT / "素材" / "怪物素材" / "稀有怪原图"
REF_DIR.mkdir(parents=True, exist_ok=True)
TMP = ROOT / "_tmp"
TMP.mkdir(exist_ok=True)

HEAD_PIVOT = (71, 35)  # 基准帧头部中心（脸+发冠旋转支点）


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

    # 清理盘羊角中间被卷角围住的纯白闭合空洞
    for y in range(int(h * 0.48)):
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
                        if 0 <= nx < w and 0 <= ny < int(h * 0.50) and not visited[ny][nx]:
                            rr, gg, bb, aa = px[nx, ny]
                            if aa > 0 and is_bg(rr, gg, bb):
                                visited[ny][nx] = True
                                cq.append((nx, ny))
                if len(comp) >= 25:
                    for cx, cy in comp:
                        px[cx, cy] = (0, 0, 0, 0)
    return rgba


def extract_horn_layers(ref_path: Path):
    """提取分为【近侧左盘角前景层】与【远侧右角后景层】的两张 128x128 透明贴片，实现真实前后遮挡。"""
    orig = Image.open(ASSETS / "enemy_dragon_blue_0.png").convert("RGBA")
    ref_raw = remove_white_bg_flood(Image.open(ref_path))
    ref_128 = ref_raw.resize((128, 128), Image.Resampling.LANCZOS)

    op = orig.load()
    rp = ref_128.load()
    horn_front = Image.new("RGBA", (128, 128), (0, 0, 0, 0))  # 左侧大盘羊角（压在左鬓发上方）
    horn_back = Image.new("RGBA", (128, 128), (0, 0, 0, 0))   # 右侧远角（压在发顶/前刘海后方）
    fp, bp = horn_front.load(), horn_back.load()

    for y in range(0, 50):
        for x in range(18, 112):
            rr, rg, rb, ra = rp[x, y]
            if ra < 45:
                continue
            or_, og, ob, oa = op[x, y]
            diff = abs(rr - or_) + abs(rg - og) + abs(rb - ob)
            h, s, v = colorsys.rgb_to_hsv(rr / 255.0, rg / 255.0, rb / 255.0)

            is_horn_px = False
            if oa < 40:
                is_horn_px = True
            else:
                in_left_coil = (24 <= x <= 68 and 4 <= y <= 45)
                in_right_horn = (62 <= x <= 106 and 4 <= y <= 44)
                if (in_left_coil or in_right_horn) and (diff > 55 or (s < 0.32 and v < 0.48) or (v > 0.72 and s < 0.58 and y < 44)):
                    if not (56 <= x <= 86 and 20 <= y <= 48 and diff < 95):
                        is_horn_px = True

            if is_horn_px:
                # 以 x=65 为界：左侧大盘角在前景（贴合左太阳穴），右侧远角在后景（藏在发冠/刘海后面）
                if x <= 64:
                    fp[x, y] = (rr, rg, rb, ra)
                else:
                    bp[x, y] = (rr, rg, rb, ra)

    def denoise(im):
        src = im.load()
        out = im.copy()
        dst = out.load()
        for y in range(1, 49):
            for x in range(19, 111):
                if src[x, y][3] == 0:
                    continue
                nb = sum(1 for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)) if src[x + dx, y + dy][3] > 60)
                if nb == 0:
                    dst[x, y] = (0, 0, 0, 0)
        return out

    return denoise(horn_front), denoise(horn_back)


def recolor_horn_to_red(horn_blue: Image.Image) -> Image.Image:
    out = Image.new("RGBA", horn_blue.size, (0, 0, 0, 0))
    sp, dp = horn_blue.load(), out.load()
    for y in range(128):
        for x in range(128):
            r, g, b, a = sp[x, y]
            if a == 0:
                continue
            h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
            if s > 0.14 and 0.45 <= h <= 0.72:
                nh = 0.992 if v < 0.65 else 0.035
                ns = min(0.86, s * 1.05)
                nv = min(1.0, v * 1.02)
                rr, gg, bb = colorsys.hsv_to_rgb(nh, ns, nv)
                dp[x, y] = (int(rr * 255), int(gg * 255), int(bb * 255), a)
            else:
                dp[x, y] = (min(255, int(r * 1.12)), int(g * 0.92), int(b * 0.90), a)
    return out


def build_old_horn_mask(ref_im: Image.Image, palette: str) -> Image.Image:
    """在基准帧上建立「原小弯角擦除掩码」（仅覆盖突出在头发外侧的旧小角，供同步刚体变换使用）。"""
    mask = Image.new("L", (128, 128), 0)
    px = ref_im.load()
    mp = mask.load()
    for y in range(2, 32):
        for x in range(24, 68):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
            is_blue_hair = (palette == "blue" and 0.50 <= h <= 0.67 and s > 0.35 and v > 0.34)
            is_red_hair = (palette == "red" and (h < 0.06 or h > 0.92) and s > 0.38 and v > 0.32)
            if is_blue_hair or is_red_hair:
                continue
            if y < 27 or x < 58:
                mp[x, y] = 255
    # 膨胀 2px 确保旋转重采样后彻底不留旧小角残点
    cur = mask
    for _ in range(2):
        nxt = cur.copy()
        cp, np_ = cur.load(), nxt.load()
        for y in range(1, 127):
            for x in range(1, 127):
                if cp[x, y] == 0 and any(cp[x + dx, y + dy] > 0 for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1))):
                    np_[x, y] = 255
        cur = nxt
    return cur


def track_head_pose(im_pil: Image.Image, tpl: np.ndarray, tpl_mask: np.ndarray, tx0: int, ty0: int):
    """通过刚体模板匹配精确求解当前帧头部相对基准帧的 (dx, dy, ang_deg)。
    注意：如果当前帧头部顺时针偏了 ang 度、平移了 (dx, dy)，
    则将基准帧的角贴片先绕 HEAD_PIVOT 旋转 +ang 度、再平移 (+dx, +dy) 即可 100% 锁死在头骨上！
    """
    th, tw = tpl.shape[:2]
    best = (1e18, 0, 0, 0)
    # 粗搜 2° 步长
    for ang in range(-8, 9, 2):
        # 将当前帧反向旋回 -ang 与基准帧比对（PIL rotate 正角为逆时针）
        test_im = im_pil.rotate(-ang, resample=Image.Resampling.BILINEAR, center=HEAD_PIVOT) if ang else im_pil
        arr = np.array(test_im, dtype=np.float32)
        for dy in range(-8, 9):
            y0 = ty0 + dy
            if y0 < 0 or y0 + th > 128:
                continue
            for dx in range(-8, 9):
                x0 = tx0 + dx
                if x0 < 0 or x0 + tw > 128:
                    continue
                patch = arr[y0:y0 + th, x0:x0 + tw]
                diff = float(np.sum(((patch - tpl) * tpl_mask) ** 2))
                if diff < best[0]:
                    best = (diff, dx, dy, ang)
    # 围绕最优角做 ±1° 精搜
    _, bdx, bdy, bang = best
    for ang in (bang - 1, bang + 1):
        test_im = im_pil.rotate(-ang, resample=Image.Resampling.BILINEAR, center=HEAD_PIVOT) if ang else im_pil
        arr = np.array(test_im, dtype=np.float32)
        for dy in range(bdy - 2, bdy + 3):
            y0 = ty0 + dy
            if y0 < 0 or y0 + th > 128:
                continue
            for dx in range(bdx - 2, bdx + 3):
                x0 = tx0 + dx
                if x0 < 0 or x0 + tw > 128:
                    continue
                patch = arr[y0:y0 + th, x0:x0 + tw]
                diff = float(np.sum(((patch - tpl) * tpl_mask) ** 2))
                if diff < best[0]:
                    best = (diff, dx, dy, ang)
    return best[1], best[2], best[3]


def transform_layer(im: Image.Image, dx: int, dy: int, ang: int, is_mask: bool = False) -> Image.Image:
    """精确逆变换：与 track_head_pose（先绕 HEAD_PIVOT 旋 -ang 再取 +dx/+dy）严格互逆 -> 先平移 (+dx,+dy)，再绕 HEAD_PIVOT 旋 +ang！"""
    resamp = Image.Resampling.NEAREST if is_mask else Image.Resampling.BICUBIC
    mode = "L" if is_mask else "RGBA"
    bg = 0 if is_mask else (0, 0, 0, 0)
    shifted = Image.new(mode, (128, 128), bg)
    if is_mask:
        shifted.paste(im, (dx, dy))
    else:
        shifted.paste(im, (dx, dy), im)
    return shifted.rotate(ang, resample=resamp, center=HEAD_PIVOT) if ang else shifted


def apply_tracked_horn(src_path: Path, dst_path: Path, horn_front: Image.Image, horn_back: Image.Image,
                       old_mask: Image.Image, tpl: np.ndarray, tpl_mask: np.ndarray,
                       tx0: int, ty0: int, palette: str):
    im = Image.open(src_path).convert("RGBA")
    dx, dy, ang = track_head_pose(im, tpl, tpl_mask, tx0, ty0)

    # 1) 按同步刚体变换精确擦除旧小弯角（绝不伤蓝/红高饱和发丝）
    m_tf = transform_layer(old_mask, dx, dy, ang, is_mask=True)
    mp = m_tf.load()
    px = im.load()
    for y in range(128):
        for x in range(128):
            if mp[x, y] > 128:
                r, g, b, a = px[x, y]
                if a == 0:
                    continue
                h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
                is_blue_hair = (palette == "blue" and 0.50 <= h <= 0.67 and s > 0.35 and v > 0.34)
                is_red_hair = (palette == "red" and (h < 0.06 or h > 0.92) and s > 0.38 and v > 0.32)
                if not (is_blue_hair or is_red_hair):
                    px[x, y] = (0, 0, 0, 0)

    # 2) 远侧右角贴在角色【后层】，近侧左大盘角贴在角色【前层】，完全锁死在头骨上！
    hb_tf = transform_layer(horn_back, dx, dy, ang, is_mask=False)
    hf_tf = transform_layer(horn_front, dx, dy, ang, is_mask=False)

    final = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    final.alpha_composite(hb_tf)
    final.alpha_composite(im)
    final.alpha_composite(hf_tf)
    final.save(dst_path, optimize=True)
    return dx, dy, ang


def main():
    ref_dst = REF_DIR / "rare_dragon_blue_spiral_horns.jpg"
    horn_blue_f, horn_blue_b = extract_horn_layers(ref_dst)
    horn_red_f, horn_red_b = recolor_horn_to_red(horn_blue_f), recolor_horn_to_red(horn_blue_b)

    tx0, ty0, tx1, ty1 = 52, 18, 90, 52

    configs = [
        ("blue", "enemy_dragon_blue_0.png", horn_blue_f, horn_blue_b, [
            ("enemy_dragon_blue",    "enemy_rare_dragon_blue",   16),
            ("pet_dragon_blue_idle", "pet_rare_dragon_blue_idle", 8),
            ("pet_dragon_blue_atk",  "pet_rare_dragon_blue_atk",  4),
        ], ("pet_dragon_blue_idle_blink.png", "pet_rare_dragon_blue_idle_blink.png")),
        ("red",  "enemy_dragon_red_0.png",  horn_red_f,  horn_red_b, [
            ("enemy_dragon_red",     "enemy_rare_dragon_red",    16),
            ("pet_dragon_idle",      "pet_rare_dragon_red_idle",  8),
            ("pet_dragon_atk",       "pet_rare_dragon_red_atk",   4),
        ], ("pet_dragon_idle_blink.png", "pet_rare_dragon_red_idle_blink.png")),
    ]

    total = 0
    for pal, ref_name, hf, hb, series_list, blink_pair in configs:
        ref_im = Image.open(ASSETS / ref_name).convert("RGBA")
        ref_arr = np.array(ref_im, dtype=np.float32)
        tpl = ref_arr[ty0:ty1, tx0:tx1]
        tpl_mask = (tpl[..., 3] > 120).astype(np.float32)[..., None]
        old_mask = build_old_horn_mask(ref_im, pal)

        for sp, dp, cnt in series_list:
            poses = []
            for i in range(cnt):
                s = ASSETS / f"{sp}_{i}.png"
                if s.exists():
                    pose = apply_tracked_horn(s, ASSETS / f"{dp}_{i}.png", hf, hb, old_mask, tpl, tpl_mask, tx0, ty0, pal)
                    poses.append(pose)
                    total += 1
            print(f"[{pal}] {dp} ({len(poses)}f): sample poses = {poses[:6]}")

        bs, bd = ASSETS / blink_pair[0], ASSETS / blink_pair[1]
        if bs.exists():
            apply_tracked_horn(bs, bd, hf, hb, old_mask, tpl, tpl_mask, tx0, ty0, pal)
            total += 1

    # 生成动态极端帧 QA 对比图（检验行走低头/抬头、待机大起伏、攻击后仰/前扑时盘角是否 100% 锁死在头上！）
    samples_blue = [
        "enemy_rare_dragon_blue_0.png",
        "enemy_rare_dragon_blue_1.png",
        "enemy_rare_dragon_blue_5.png",
        "enemy_rare_dragon_blue_12.png",
        "pet_rare_dragon_blue_idle_2.png",
        "pet_rare_dragon_blue_idle_6.png",
        "pet_rare_dragon_blue_atk_0.png",
        "pet_rare_dragon_blue_atk_2.png",
    ]
    samples_red = [
        "enemy_rare_dragon_red_0.png",
        "enemy_rare_dragon_red_1.png",
        "enemy_rare_dragon_red_5.png",
        "enemy_rare_dragon_red_12.png",
        "pet_rare_dragon_red_idle_2.png",
        "pet_rare_dragon_red_idle_6.png",
        "pet_rare_dragon_red_atk_0.png",
        "pet_rare_dragon_red_atk_2.png",
    ]
    qa = Image.new("RGBA", (128 * 8 + 48, 128 * 2 + 40), (42, 62, 46, 255))
    draw = ImageDraw.Draw(qa)
    for r_idx, row in enumerate((samples_blue, samples_red)):
        y0 = 14 + r_idx * 136
        draw.line([(10, y0 + 122), (qa.width - 10, y0 + 122)], fill=(90, 120, 95, 150), width=1)
        for c_idx, fname in enumerate(row):
            im = Image.open(ASSETS / fname).convert("RGBA")
            qa.paste(im, (12 + c_idx * 132, y0), im)
    qa_path = TMP / "rare_dragon_horns_motion_qa.png"
    qa.save(qa_path)
    print(f"完成！共精确锁死更新 {total} 帧稀有龙娘盘羊角，极端动态 QA 图：{qa_path}")


if __name__ == "__main__":
    main()
