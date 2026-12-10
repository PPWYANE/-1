"""切图并归一化御三家「苍翠狼娘」精灵帧（128x128 RGBA，0白边，统一脚底基线与等比缩放）。

输入原图：
- 素材/宠物素材/御三家/苍翠狼娘/wolf_idle_atk_sheet.jpg (2x4: Row0=idle 0..3, Row1=atk 0..3)
- 素材/宠物素材/御三家/苍翠狼娘/wolf_walk_sheet.jpg     (2x4: Row0=walk 0..3)

输出（128x128 RGBA）：
- game/assets/enemy_wolf_0..3.png
- game/assets/pet_wolf_idle_0..3.png
- game/assets/pet_wolf_atk_0..3.png
- _tmp/wolf_starter_qa.png (含普通猫娘/主角同屏比例对比)
"""
from collections import deque
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(r"E:\workbuddy")
SRC_DIR = ROOT / "素材" / "宠物素材" / "御三家" / "苍翠狼娘"
ASSETS = ROOT / "game" / "assets"
TMP = ROOT / "_tmp"
TMP.mkdir(exist_ok=True)


def remove_white_bg_flood(im: Image.Image, thresh: int = 232) -> Image.Image:
    """从图像四边执行 BFS 泛洪扣白底，严格保护角色内部的白色毛发/手套/眼白。"""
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

    # 轻度外缘去白晕：只清理紧贴透明背景且偏亮偏灰的 1-2px 抗锯齿残留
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


def split_row_by_gutters(row_rgba: Image.Image, expected: int = 4):
    """在已扣白底的整行图像上按垂直透明列投影找真实间隔切分，避免跨帧残影。"""
    w, h = row_rgba.size
    px = row_rgba.load()
    col_counts = []
    for x in range(w):
        cnt = 0
        for y in range(h):
            if px[x, y][3] > 20:
                cnt += 1
        col_counts.append(cnt)

    # 在每个理论分割点附近 ±12% 宽度内寻找像素最少的列（理想为 0）
    cuts = [0]
    for i in range(1, expected):
        center = int(round(w * i / expected))
        lo = max(cuts[-1] + 20, int(center - w * 0.10))
        hi = min(w - 20, int(center + w * 0.10))
        # 优先找连续零列段的中点
        best_x = min(range(lo, hi), key=lambda x: (col_counts[x], abs(x - center)))
        zeros = [x for x in range(lo, hi) if col_counts[x] == 0]
        if zeros:
            # 取最靠近 center 的连续零段中点
            best_x = zeros[len(zeros) // 2]
        cuts.append(best_x)
    cuts.append(w)

    cells = []
    for i in range(expected):
        cells.append(row_rgba.crop((cuts[i], 0, cuts[i + 1], h)))
    return cells


def split_two_rows(im: Image.Image):
    w, h = im.size
    mid = h // 2
    return im.crop((0, 0, w, mid)), im.crop((0, mid, w, h))


def place_normalized(cell_rgba: Image.Image, scale: float, foot_y: int = 122, cx_target: int = 64) -> Image.Image:
    bbox = cell_rgba.getbbox()
    if not bbox:
        return Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    crop = cell_rgba.crop(bbox)
    cw, ch = crop.size
    nw = max(1, int(round(cw * scale)))
    nh = max(1, int(round(ch * scale)))
    # 攻击挥爪帧如果过宽，安全限制最大 124px 宽度同时不裁切主体
    if nw > 124:
        adj = 124.0 / nw
        nw = 124
        nh = max(1, int(round(nh * adj)))
    resized = crop.resize((nw, nh), Image.Resampling.LANCZOS)
    # 轻微清理缩放后极低 alpha 噪点，确保轮廓干净
    rp = resized.load()
    for y in range(nh):
        for x in range(nw):
            r, g, b, a = rp[x, y]
            if a < 28:
                rp[x, y] = (0, 0, 0, 0)
            elif a < 180 and (r + g + b) > 540:
                rp[x, y] = (int(r * 0.5), int(g * 0.5), int(b * 0.5), int(a * 0.6))

    canvas = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    ox = cx_target - nw // 2
    oy = foot_y - nh
    if oy < 2:
        oy = 2
    if ox < 2:
        ox = 2
    if ox + nw > 126:
        ox = 126 - nw
    canvas.paste(resized, (ox, oy), resized)
    return canvas


def main():
    idle_atk_im = Image.open(SRC_DIR / "wolf_idle_atk_sheet.jpg")
    walk_im = Image.open(SRC_DIR / "wolf_walk_sheet.jpg")

    idle_row_raw, atk_row_raw = split_two_rows(idle_atk_im)
    walk_row_raw, _ = split_two_rows(walk_im)

    idle_clean = split_row_by_gutters(remove_white_bg_flood(idle_row_raw), 4)
    atk_clean = split_row_by_gutters(remove_white_bg_flood(atk_row_raw), 4)
    walk_clean = split_row_by_gutters(remove_white_bg_flood(walk_row_raw), 4)

    # 以待机 4 帧的平均高度作为基准，让狼娘在 128x128 画布中占高 ~114px（与普通猫娘视觉体量一致）
    idle_heights = []
    for c in idle_clean:
        bb = c.getbbox()
        if bb:
            idle_heights.append(bb[3] - bb[1])
    ref_h = sum(idle_heights) / len(idle_heights)
    scale = 114.0 / ref_h

    out_walk = [place_normalized(c, scale, foot_y=122) for c in walk_clean]
    out_idle = [place_normalized(c, scale, foot_y=122) for c in idle_clean]
    out_atk = [place_normalized(c, scale, foot_y=122) for c in atk_clean]

    for i, im in enumerate(out_walk):
        im.save(ASSETS / f"enemy_wolf_{i}.png", optimize=True)
    for i, im in enumerate(out_idle):
        im.save(ASSETS / f"pet_wolf_idle_{i}.png", optimize=True)
    for i, im in enumerate(out_atk):
        im.save(ASSETS / f"pet_wolf_atk_{i}.png", optimize=True)

    # 生成 QA 对比图（3 行：Walk / Idle / Atk，右下附普通猫娘与主角对比）
    bg = (42, 62, 46, 255)
    qa = Image.new("RGBA", (128 * 5 + 48, 128 * 3 + 56), bg)
    draw = ImageDraw.Draw(qa)

    rows = [
        ("WALK", out_walk),
        ("IDLE", out_idle),
        ("ATK", out_atk),
    ]
    for r_idx, (label, frames) in enumerate(rows):
        y0 = 20 + r_idx * 136
        # 画一条浅参考脚底线
        draw.line([(12, y0 + 122), (qa.width - 12, y0 + 122)], fill=(90, 120, 95, 160), width=1)
        for c_idx, fr in enumerate(frames):
            qa.paste(fr, (16 + c_idx * 132, y0), fr)

    # 第 5 列放参考角色：普通猫娘 + 稀有猫娘 + 史莱姆娘
    refs = [
        ASSETS / "enemy_catgirl_0.png",
        ASSETS / "enemy_rare_catgirl_0.png",
        ASSETS / "enemy_slime_0.png",
    ]
    for r_idx, rp in enumerate(refs):
        if rp.exists():
            rim = Image.open(rp).convert("RGBA")
            qa.paste(rim, (16 + 4 * 132, 20 + r_idx * 136), rim)

    qa_path = TMP / "wolf_starter_qa.png"
    qa.save(qa_path)
    print(f"完成！已输出 12 帧苍翠狼娘素材，QA 对比图：{qa_path}")


if __name__ == "__main__":
    main()
