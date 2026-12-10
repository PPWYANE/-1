"""切图并归一化 v0.43.0 重构后的两位御三家主宠：
1. 清爽无滴落水蓝史莱姆娘（starter_slime）：
   - game/assets/enemy_starter_slime_0..3.png    (4帧行走)
   - game/assets/pet_starter_slime_idle_0..3.png (4帧待机)
   - game/assets/pet_starter_slime_atk_0..3.png  (4帧水球施法攻击)
2. 扇翅漂浮大翼大角赤红龙娘（starter_dragon）：
   - game/assets/enemy_starter_dragon_0..3.png    (4帧微前倾振翅飞行)
   - game/assets/pet_starter_dragon_idle_0..3.png (4帧空中扇翅悬停待机)
   - game/assets/pet_starter_dragon_atk_0..3.png  (4帧空中喷火攻击)

所有输出统一 128x128 RGBA，按真实透明纵沟切分（零跨帧残影）、泛洪扣白底（保内部白色高光与0白边）。
"""
from collections import deque
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(r"E:\workbuddy")
SRC_SLIME = ROOT / "素材" / "宠物素材" / "御三家" / "水蓝史莱姆"
SRC_DRAGON = ROOT / "素材" / "宠物素材" / "御三家" / "赤红龙娘"
ASSETS = ROOT / "game" / "assets"
TMP = ROOT / "_tmp"
TMP.mkdir(exist_ok=True)


def remove_white_bg_flood(im: Image.Image, thresh: int = 232) -> Image.Image:
    rgba = im.convert("RGBA")
    w, h = rgba.size
    px = rgba.load()
    visited = [[False] * w for _ in range(h)]
    q = deque()

    def is_bg_white(r, g, b):
        return r >= thresh and g >= thresh and b >= thresh and (max(r, g, b) - min(r, g, b) <= 22)

    for x in range(w):
        for y in (0, h - 1):
            r, g, b, _ = px[x, y]
            if is_bg_white(r, g, b):
                visited[y][x] = True
                q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            if not visited[y][x]:
                r, g, b, _ = px[x, y]
                if is_bg_white(r, g, b):
                    visited[y][x] = True
                    q.append((x, y))

    while q:
        x, y = q.popleft()
        px[x, y] = (0, 0, 0, 0)
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if 0 <= nx < w and 0 <= ny < h and not visited[ny][nx]:
                r, g, b, _ = px[nx, ny]
                if is_bg_white(r, g, b):
                    visited[ny][nx] = True
                    q.append((nx, ny))

    for _ in range(2):
        to_clear = []
        to_darken = []
        for y in range(1, h - 1):
            for x in range(1, w - 1):
                r, g, b, a = px[x, y]
                if a == 0:
                    continue
                has_trans = (
                    px[x - 1, y][3] == 0
                    or px[x + 1, y][3] == 0
                    or px[x, y - 1][3] == 0
                    or px[x, y + 1][3] == 0
                )
                if not has_trans:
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


def split_two_rows(im: Image.Image):
    w, h = im.size
    mid = h // 2
    return im.crop((0, 0, w, mid)), im.crop((0, mid, w, h))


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
        if zeros:
            best_x = zeros[len(zeros) // 2]
        else:
            best_x = min(range(lo, hi), key=lambda x: (col_counts[x], abs(x - center)))
        cuts.append(best_x)
    cuts.append(w)
    return [row_rgba.crop((cuts[i], 0, cuts[i + 1], h)) for i in range(expected)]


def place_normalized(cell_rgba: Image.Image, scale: float, foot_y: int = 122, cx_target: int = 64, max_w: int = 124, max_h: int = 124) -> Image.Image:
    bbox = cell_rgba.getbbox()
    if not bbox:
        return Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    crop = cell_rgba.crop(bbox)
    cw, ch = crop.size
    nw = max(1, int(round(cw * scale)))
    nh = max(1, int(round(ch * scale)))
    if nw > max_w:
        adj = max_w / nw
        nw = max_w
        nh = max(1, int(round(nh * adj)))
    if nh > max_h:
        adj = max_h / nh
        nh = max_h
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


def build_slime():
    idle_atk = Image.open(SRC_SLIME / "starter_slime_idle_atk.jpg")
    walk_path = SRC_SLIME / "starter_slime_walk.jpg"
    idle_raw, atk_raw = split_two_rows(idle_atk)
    idle_clean = split_row_by_gutters(remove_white_bg_flood(idle_raw), 4)
    atk_clean = split_row_by_gutters(remove_white_bg_flood(atk_raw), 4)

    if walk_path.exists():
        walk_raw, _ = split_two_rows(Image.open(walk_path))
        walk_clean = split_row_by_gutters(remove_white_bg_flood(walk_raw), 4)
    else:
        walk_clean = idle_clean

    ref_h = sum((c.getbbox()[3] - c.getbbox()[1]) for c in idle_clean if c.getbbox()) / 4.0
    scale = 108.0 / ref_h

    out_walk = [place_normalized(c, scale, foot_y=122) for c in walk_clean]
    out_idle = [place_normalized(c, scale, foot_y=122) for c in idle_clean]
    out_atk = [place_normalized(c, scale, foot_y=122) for c in atk_clean]

    for i, im in enumerate(out_walk):
        im.save(ASSETS / f"enemy_starter_slime_{i}.png", optimize=True)
    for i, im in enumerate(out_idle):
        im.save(ASSETS / f"pet_starter_slime_idle_{i}.png", optimize=True)
    for i, im in enumerate(out_atk):
        im.save(ASSETS / f"pet_starter_slime_atk_{i}.png", optimize=True)
    return out_walk, out_idle, out_atk


def clear_enclosed_white_pockets(rgba: Image.Image, thresh: int = 236, min_area: int = 140) -> Image.Image:
    """清理被翅膀与尾巴围住的闭合纯白背景空洞（高分辨率下 >140px，远大于眼白高光，安全不伤角色细节）。"""
    w, h = rgba.size
    px = rgba.load()
    visited = [[False] * w for _ in range(h)]

    def is_pure_white(r, g, b, a):
        return a > 0 and r >= thresh and g >= thresh and b >= thresh and (max(r, g, b) - min(r, g, b) <= 18)

    for y in range(h):
        for x in range(w):
            if visited[y][x]:
                continue
            r, g, b, a = px[x, y]
            if not is_pure_white(r, g, b, a):
                continue
            comp = []
            q = deque([(x, y)])
            visited[y][x] = True
            while q:
                cx, cy = q.popleft()
                comp.append((cx, cy))
                for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
                    if 0 <= nx < w and 0 <= ny < h and not visited[ny][nx]:
                        rr, gg, bb, aa = px[nx, ny]
                        if is_pure_white(rr, gg, bb, aa):
                            visited[ny][nx] = True
                            q.append((nx, ny))
            if len(comp) >= min_area:
                for cx, cy in comp:
                    px[cx, cy] = (0, 0, 0, 0)
    return rgba


def build_dragon():
    hover_atk = Image.open(SRC_DRAGON / "starter_dragon_hover_atk.jpg")
    idle_raw, atk_raw = split_two_rows(hover_atk)
    idle_clean = split_row_by_gutters(clear_enclosed_white_pockets(remove_white_bg_flood(idle_raw)), 4)
    atk_clean = split_row_by_gutters(clear_enclosed_white_pockets(remove_white_bg_flood(atk_raw)), 4)

    # 大翅膀+大龙角整体轮廓更宽大，缩放到 116px 高度并在空中悬停（foot_y=112，离开地面投影）
    ref_h = sum((c.getbbox()[3] - c.getbbox()[1]) for c in idle_clean if c.getbbox()) / 4.0
    scale = 114.0 / ref_h

    hover_bob = [112, 108, 106, 110]
    out_idle = [place_normalized(c, scale, foot_y=hover_bob[i]) for i, c in enumerate(idle_clean)]
    out_atk = [place_normalized(c, scale, foot_y=110) for c in atk_clean]

    # 飞行移动帧：基于 4 帧扇翅悬停，顺时针微前倾 6 度模拟展翅前飞姿态
    out_fly = []
    for i, c in enumerate(idle_clean):
        bb = c.getbbox()
        crop = c.crop(bb)
        tilted = crop.rotate(-6, resample=Image.Resampling.BICUBIC, expand=True)
        out_fly.append(place_normalized(tilted, scale, foot_y=hover_bob[i]))

    for i, im in enumerate(out_fly):
        im.save(ASSETS / f"enemy_starter_dragon_{i}.png", optimize=True)
    for i, im in enumerate(out_idle):
        im.save(ASSETS / f"pet_starter_dragon_idle_{i}.png", optimize=True)
    for i, im in enumerate(out_atk):
        im.save(ASSETS / f"pet_starter_dragon_atk_{i}.png", optimize=True)
    return out_fly, out_idle, out_atk


def main():
    s_walk, s_idle, s_atk = build_slime()
    d_fly, d_idle, d_atk = build_dragon()

    # 生成御三家全家福 QA 验收图（6行x4列：史莱姆Walk/Idle/Atk + 龙娘Fly/Idle/Atk，右列附狼娘对比）
    bg = (42, 62, 46, 255)
    qa = Image.new("RGBA", (128 * 5 + 48, 128 * 4 + 64), bg)
    draw = ImageDraw.Draw(qa)
    rows = [
        (s_walk, 122),
        (s_atk, 122),
        (d_idle, 122),
        (d_atk, 122),
    ]
    for r_idx, (frames, fy) in enumerate(rows):
        y0 = 16 + r_idx * 136
        draw.line([(12, y0 + fy), (qa.width - 12, y0 + fy)], fill=(90, 120, 95, 160), width=1)
        for c_idx, fr in enumerate(frames):
            qa.paste(fr, (16 + c_idx * 132, y0), fr)

    # 第 5 列放狼娘对照
    wolf_refs = [
        ASSETS / "enemy_wolf_0.png",
        ASSETS / "pet_wolf_atk_1.png",
        ASSETS / "pet_wolf_idle_0.png",
        ASSETS / "enemy_rare_dragon_blue_0.png",
    ]
    for r_idx, rp in enumerate(wolf_refs):
        if rp.exists():
            rim = Image.open(rp).convert("RGBA")
            qa.paste(rim, (16 + 4 * 132, 16 + r_idx * 136), rim)

    qa_path = TMP / "starters_v043_qa.png"
    qa.save(qa_path)
    print(f"完成！已输出清爽史莱姆娘 12 帧 + 漂浮红龙娘 12 帧，QA 图：{qa_path}")


if __name__ == "__main__":
    main()
