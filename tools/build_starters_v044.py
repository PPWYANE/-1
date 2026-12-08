"""v0.44.0 御三家精修素材切图与归一化脚本：
1. 原画风大翼大角浮空赤红龙娘（starter_dragon）：4帧飞行 + 4帧悬停 + 4帧空中喷火
2. 协调自然摆臂版清爽史莱姆娘（starter_slime）：更新 4 帧行走（严守水平居中与脚底基线）
3. 8 帧丝滑低幅摆尾苍翠狼娘（wolf）：8 帧待机 (pet_wolf_idle_0..7) + 8 帧行走 (enemy_wolf_0..7)
"""
from collections import deque
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(r"E:\workbuddy")
ASSETS = ROOT / "game" / "assets"
BRAIN = Path(r"C:\Users\Pwyane\.gemini\antigravity\brain\d0ab0842-8cb1-4964-ab25-b5f961205f99")
STARTER_SRC = ROOT / "素材" / "宠物素材" / "御三家重构原图"
WOLF_SRC = ROOT / "素材" / "宠物素材" / "狼娘原图"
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
            if is_bg_white(*px[x, y][:3]):
                visited[y][x] = True
                q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            if not visited[y][x] and is_bg_white(*px[x, y][:3]):
                visited[y][x] = True
                q.append((x, y))

    while q:
        x, y = q.popleft()
        px[x, y] = (0, 0, 0, 0)
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if 0 <= nx < w and 0 <= ny < h and not visited[ny][nx] and is_bg_white(*px[nx, ny][:3]):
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


def clear_enclosed_white_pockets(rgba: Image.Image, thresh: int = 236, min_area: int = 120) -> Image.Image:
    w, h = rgba.size
    px = rgba.load()
    visited = [[False] * w for _ in range(h)]

    def is_pure_white(r, g, b, a):
        return a > 0 and r >= thresh and g >= thresh and b >= thresh and (max(r, g, b) - min(r, g, b) <= 18)

    for y in range(h):
        for x in range(w):
            if visited[y][x] or not is_pure_white(*px[x, y]):
                continue
            comp = []
            q = deque([(x, y)])
            visited[y][x] = True
            while q:
                cx, cy = q.popleft()
                comp.append((cx, cy))
                for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
                    if 0 <= nx < w and 0 <= ny < h and not visited[ny][nx] and is_pure_white(*px[nx, ny]):
                        visited[ny][nx] = True
                        q.append((nx, ny))
            if len(comp) >= min_area:
                for cx, cy in comp:
                    px[cx, cy] = (0, 0, 0, 0)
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


def main():
    # 1) 归档原图
    dragon_src = BRAIN / "crimson_dragon_girl_sheet_v2_1796731130205.jpg"
    slime_walk_src = BRAIN / "starter_slime_walk_sheet_1796731064940.jpg"
    wolf_idle_src = BRAIN / "pet_wolf_idle_8frame_sheet_v3_1796731118729.jpg"
    wolf_walk_src = BRAIN / "pet_wolf_walk_8frame_sheet_1796731182905.jpg"

    (STARTER_SRC / "starter_dragon_v044_origstyle.jpg").write_bytes(dragon_src.read_bytes())
    (STARTER_SRC / "starter_slime_walk_v044.jpg").write_bytes(slime_walk_src.read_bytes())
    (WOLF_SRC / "wolf_idle_8f_v044.jpg").write_bytes(wolf_idle_src.read_bytes())
    (WOLF_SRC / "wolf_walk_8f_v044.jpg").write_bytes(wolf_walk_src.read_bytes())

    # 2) 原画风漂浮红龙娘 (4 fly + 4 idle + 4 atk)
    d_r0, d_r1 = split_two_rows(Image.open(dragon_src))
    d_idle_c = split_row_by_gutters(clear_enclosed_white_pockets(remove_white_bg_flood(d_r0)), 4)
    d_atk_c = split_row_by_gutters(clear_enclosed_white_pockets(remove_white_bg_flood(d_r1)), 4)
    d_ref_h = sum((c.getbbox()[3] - c.getbbox()[1]) for c in d_idle_c if c.getbbox()) / 4.0
    d_scale = 114.0 / d_ref_h
    hover_bob = [112, 108, 106, 110]
    d_idle = [place_normalized(c, d_scale, foot_y=hover_bob[i]) for i, c in enumerate(d_idle_c)]
    d_atk = [place_normalized(c, d_scale, foot_y=110) for c in d_atk_c]
    d_fly = []
    for i, c in enumerate(d_idle_c):
        crop = c.crop(c.getbbox())
        tilted = crop.rotate(-6, resample=Image.Resampling.BICUBIC, expand=True)
        d_fly.append(place_normalized(tilted, d_scale, foot_y=hover_bob[i]))
    for i, im in enumerate(d_fly):
        im.save(ASSETS / f"enemy_starter_dragon_{i}.png", optimize=True)
    for i, im in enumerate(d_idle):
        im.save(ASSETS / f"pet_starter_dragon_idle_{i}.png", optimize=True)
    for i, im in enumerate(d_atk):
        im.save(ASSETS / f"pet_starter_dragon_atk_{i}.png", optimize=True)

    # 3) 协调自然摆臂清爽史莱姆娘 (更新 4 帧行走，用上排 4 帧)
    s_r0, _ = split_two_rows(Image.open(slime_walk_src))
    s_walk_c = split_row_by_gutters(remove_white_bg_flood(s_r0), 4)
    s_ref_h = sum((c.getbbox()[3] - c.getbbox()[1]) for c in s_walk_c if c.getbbox()) / 4.0
    s_scale = 108.0 / s_ref_h
    s_walk = [place_normalized(c, s_scale, foot_y=122, cx_target=64) for c in s_walk_c]
    for i, im in enumerate(s_walk):
        im.save(ASSETS / f"enemy_starter_slime_{i}.png", optimize=True)

    # 4) 8 帧丝滑低幅摆尾狼娘 (8 idle + 8 walk)
    wi_r0, wi_r1 = split_two_rows(Image.open(wolf_idle_src))
    wi_c = split_row_by_gutters(remove_white_bg_flood(wi_r0), 4) + split_row_by_gutters(remove_white_bg_flood(wi_r1), 4)
    ww_r0, ww_r1 = split_two_rows(Image.open(wolf_walk_src))
    ww_c = split_row_by_gutters(remove_white_bg_flood(ww_r0), 4) + split_row_by_gutters(remove_white_bg_flood(ww_r1), 4)
    w_ref_h = sum((c.getbbox()[3] - c.getbbox()[1]) for c in wi_c if c.getbbox()) / 8.0
    w_scale = 114.0 / w_ref_h
    w_idle = [place_normalized(c, w_scale, foot_y=122) for c in wi_c]
    w_walk = [place_normalized(c, w_scale, foot_y=122) for c in ww_c]
    for i, im in enumerate(w_idle):
        im.save(ASSETS / f"pet_wolf_idle_{i}.png", optimize=True)
    for i, im in enumerate(w_walk):
        im.save(ASSETS / f"enemy_wolf_{i}.png", optimize=True)

    # 5) 合成 QA 验收图 (4行x4列：原画风龙娘Idle/Atk + 新史莱姆Walk + 8帧狼娘采样)
    qa = Image.new("RGBA", (128 * 5 + 48, 128 * 4 + 64), (42, 62, 46, 255))
    draw = ImageDraw.Draw(qa)
    rows = [
        d_idle,
        d_atk,
        s_walk,
        [w_walk[0], w_walk[2], w_idle[0], w_idle[4]],
    ]
    for r_idx, frames in enumerate(rows):
        y0 = 16 + r_idx * 136
        draw.line([(12, y0 + 122), (qa.width - 12, y0 + 122)], fill=(90, 120, 95, 160), width=1)
        for c_idx, fr in enumerate(frames):
            qa.paste(fr, (16 + c_idx * 132, y0), fr)
    refs = [
        ASSETS / "enemy_dragon_red_0.png",
        ASSETS / "enemy_rare_dragon_blue_0.png",
        ASSETS / "enemy_rare_dragon_red_0.png",
        ASSETS / "pet_wolf_atk_1.png",
    ]
    for r_idx, rp in enumerate(refs):
        if rp.exists():
            rim = Image.open(rp).convert("RGBA")
            qa.paste(rim, (16 + 4 * 132, 16 + r_idx * 136), rim)

    qa_path = TMP / "v044_assets_qa.png"
    qa.save(qa_path)
    print(f"完成！v0.44.0 精修素材已全部切图输出，QA 图：{qa_path}")


if __name__ == "__main__":
    main()
