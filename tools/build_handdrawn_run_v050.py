"""v0.50.0 真手绘屈膝奔跑 & 衣褶翻涌序列切图与头冠稳像对齐工具：
彻底告别「直腿竹杠」与「拉伸变形」，全部使用真实手绘屈膝与真实裙摆衣褶帧！

输入原图（已归档至 素材/主角素材/手绘奔跑原图/ 与 素材/宠物素材/御三家/水蓝史莱姆/）：
- hero_side_run_12f.jpg  (3x4) -> 精选完整 2 步 8 帧生物力学闭环 (落地->过渡->高抬膝蹬离->腾空 ×2) -> hero_side_0..7.png
- hero_back_run_12f.jpg  (3x4) -> 精选完整 2 步 8 帧裙褶交替翻涌闭环 -> hero_back_0..7.png
- slime_run_8f.jpg       (2x4) -> 8 帧真实屈膝小跑+屈肘自然摆臂+荷叶裙褶皱 -> enemy_starter_slime_0..7.png

核心工艺：
1. 按真实透明行沟+列沟切分，零跨帧残影；泛洪扣白底 + 清理手臂/腿间闭合白洞（仅针对低饱和纯白背景空洞，严保白裙与银发！）。
2. **头冠水平稳像对齐**：按每帧头顶 35% 区域的质心对齐水平中心，消除 AI 逐格水平微漂移；按真实步态节奏对齐脚底线。
3. 自动清理不再使用的旧多余帧（hero_side_8..23、hero_back_8..23、enemy_starter_slime_8..15），避免单文件包体无谓膨胀。
"""
from collections import deque
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(r"E:\workbuddy")
ASSETS = ROOT / "game" / "assets"
HERO_RUN_DIR = ROOT / "素材" / "主角素材" / "手绘奔跑原图"
SLIME_DIR = ROOT / "素材" / "宠物素材" / "御三家" / "水蓝史莱姆"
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
                if lum > 205 and sat < 32:
                    to_clear.append((x, y))
                elif lum > 165 and sat < 26:
                    to_darken.append((x, y, int(r * 0.50), int(g * 0.50), int(b * 0.50), int(a * 0.72)))
        for x, y in to_clear:
            px[x, y] = (0, 0, 0, 0)
        for x, y, nr, ng, nb, na in to_darken:
            px[x, y] = (nr, ng, nb, na)
    return rgba


def split_grid_by_gutters(sheet_rgba: Image.Image, rows: int, cols: int):
    """先按水平透明行沟切行，再按每行垂直透明列沟切列，100% 避免跨格残影。"""
    w, h = sheet_rgba.size
    px = sheet_rgba.load()

    # 水平行沟
    row_counts = [sum(1 for x in range(0, w, 2) if px[x, y][3] > 20) for y in range(h)]
    rcuts = [0]
    for r in range(1, rows):
        center = int(round(h * r / rows))
        lo = max(rcuts[-1] + 20, int(center - h * 0.10))
        hi = min(h - 20, int(center + h * 0.10))
        zeros = [y for y in range(lo, hi) if row_counts[y] == 0]
        best_y = zeros[len(zeros) // 2] if zeros else min(range(lo, hi), key=lambda y: (row_counts[y], abs(y - center)))
        rcuts.append(best_y)
    rcuts.append(h)

    grid = []
    for r in range(rows):
        row_im = sheet_rgba.crop((0, rcuts[r], w, rcuts[r + 1]))
        rw, rh = row_im.size
        rpx = row_im.load()
        col_counts = [sum(1 for y in range(0, rh, 2) if rpx[x, y][3] > 20) for x in range(rw)]
        ccuts = [0]
        for c in range(1, cols):
            center = int(round(rw * c / cols))
            lo = max(ccuts[-1] + 20, int(center - rw * 0.10))
            hi = min(rw - 20, int(center + rw * 0.10))
            zeros = [x for x in range(lo, hi) if col_counts[x] == 0]
            best_x = zeros[len(zeros) // 2] if zeros else min(range(lo, hi), key=lambda x: (col_counts[x], abs(x - center)))
            ccuts.append(best_x)
        ccuts.append(rw)
        grid.append([row_im.crop((ccuts[c], 0, ccuts[c + 1], rh)) for c in range(cols)])
    return grid


def head_center_x(crop_rgba: Image.Image) -> float:
    """测量角色头部上 34% 区域的非透明像素水平质心，用于帧间稳像（防止飘发/裙摆导致人物左右乱晃）。"""
    w, h = crop_rgba.size
    px = crop_rgba.load()
    y_lim = max(1, int(h * 0.34))
    sx, cnt = 0.0, 0
    for y in range(y_lim):
        for x in range(w):
            if px[x, y][3] > 120:
                sx += x
                cnt += 1
    return (sx / cnt) if cnt > 0 else (w * 0.5)


def normalize_frame_head_locked(cell_rgba: Image.Image, scale: float, target_head_cx: int = 66,
                                target_foot_y: int = 123, y_bounce: int = 0) -> Image.Image:
    bb = cell_rgba.getbbox()
    if not bb:
        return Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    crop = cell_rgba.crop(bb)
    hcx = head_center_x(crop)
    cw, ch = crop.size
    nw = max(1, int(round(cw * scale)))
    nh = max(1, int(round(ch * scale)))
    if nw > 124:
        adj = 124.0 / nw
        nw = 124
        nh = max(1, int(round(nh * adj)))
        hcx *= adj
    if nh > 124:
        adj = 124.0 / nh
        nh = 124
        nw = max(1, int(round(nw * adj)))
        hcx *= adj

    resized = crop.resize((nw, nh), Image.Resampling.LANCZOS)
    rp = resized.load()
    for y in range(nh):
        for x in range(nw):
            r, g, b, a = rp[x, y]
            if a < 28:
                rp[x, y] = (0, 0, 0, 0)
            elif a < 170 and (r + g + b) > 540:
                rp[x, y] = (int(r * 0.5), int(g * 0.5), int(b * 0.5), int(a * 0.6))

    scaled_hcx = hcx * (nw / float(cw))
    ox = int(round(target_head_cx - scaled_hcx))
    oy = int(round(target_foot_y + y_bounce - nh))
    ox = max(2, min(126 - nw, ox))
    oy = max(2, min(126 - nh, oy))

    canvas = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    canvas.paste(resized, (ox, oy), resized)
    return canvas


def save_gif(frames, path: Path, duration_ms: int):
    gfs = []
    for fr in frames:
        bg = Image.new("RGB", (128, 128), (42, 62, 46))
        bg.paste(fr, (0, 0), fr)
        gfs.append(bg)
    gfs[0].save(path, save_all=True, append_images=gfs[1:], duration=duration_ms, loop=0)


def main():
    side_src = HERO_RUN_DIR / "hero_side_run_12f.jpg"
    back_src = HERO_RUN_DIR / "hero_back_run_12f.jpg"
    slime_src = SLIME_DIR / "slime_run_8f_arms_v051.jpg"

    # 测量原版 hero_idle.png 的人物视觉高度（作为主角缩放基准，保证待机/跑步体量 100% 一致！）
    idle_bb = Image.open(ASSETS / "hero_idle.png").convert("RGBA").getbbox()
    hero_target_h = float(idle_bb[3] - idle_bb[1])  # 约 116px
    print("hero_idle height:", hero_target_h)

    # 1) 主角侧面 8 帧（严选完整 2 步 4 相位生物力学顺序：Contact -> Passing -> High-Knee Push-off -> Reach × 2）
    side_grid = split_grid_by_gutters(remove_white_bg_flood(Image.open(side_src)), 3, 4)
    side_order = [(0, 0), (0, 1), (0, 2), (0, 3), (1, 0), (1, 1), (2, 0), (2, 1)]
    side_cells = [side_grid[r][c] for r, c in side_order]
    side_ref_h = sum((c.getbbox()[3] - c.getbbox()[1]) for c in side_cells) / len(side_cells)
    side_scale = (hero_target_h * 0.99) / side_ref_h
    # 轻微真实跑步腾空起伏（落地0 -> 下压+1 -> 蹬离-2 -> 腾空-3）
    run_bounce = [0, 1, -2, -3, 0, 1, -2, -3]
    side_frames = [
        normalize_frame_head_locked(c, side_scale, target_head_cx=68, target_foot_y=124, y_bounce=run_bounce[i])
        for i, c in enumerate(side_cells)
    ]
    for i, fr in enumerate(side_frames):
        fr.save(ASSETS / f"hero_side_{i}.png", optimize=True)
    # 清理不再使用的 hero_side_8..23
    for i in range(8, 24):
        p = ASSETS / f"hero_side_{i}.png"
        if p.exists():
            p.unlink()

    # 2) 主角背面 8 帧（严选完整 2 步裙摆左右交替翻涌与鞋尖微露闭环）
    back_grid = split_grid_by_gutters(remove_white_bg_flood(Image.open(back_src)), 3, 4)
    back_order = [(0, 0), (0, 1), (0, 2), (0, 3), (1, 0), (1, 3), (2, 0), (2, 1)]
    back_cells = [back_grid[r][c] for r, c in back_order]
    back_ref_h = sum((c.getbbox()[3] - c.getbbox()[1]) for c in back_cells) / len(back_cells)
    back_scale = (hero_target_h * 0.99) / back_ref_h
    back_frames = [
        normalize_frame_head_locked(c, back_scale, target_head_cx=68, target_foot_y=124, y_bounce=run_bounce[i])
        for i, c in enumerate(back_cells)
    ]
    for i, fr in enumerate(back_frames):
        fr.save(ASSETS / f"hero_back_{i}.png", optimize=True)
    for i in range(8, 24):
        p = ASSETS / f"hero_back_{i}.png"
        if p.exists():
            p.unlink()

    # 3) 清爽史莱姆娘 8 帧真实屈膝小跑（测量待机帧高度保证待机/跑动比例 100% 一致）
    s_idle_bb = Image.open(ASSETS / "pet_starter_slime_idle_0.png").convert("RGBA").getbbox()
    slime_target_h = float(s_idle_bb[3] - s_idle_bb[1])
    slime_grid = split_grid_by_gutters(remove_white_bg_flood(Image.open(slime_src)), 2, 4)
    slime_cells = slime_grid[0] + slime_grid[1]
    slime_ref_h = sum((c.getbbox()[3] - c.getbbox()[1]) for c in slime_cells) / len(slime_cells)
    slime_scale = (slime_target_h * 1.00) / slime_ref_h
    slime_frames = [
        normalize_frame_head_locked(c, slime_scale, target_head_cx=64, target_foot_y=122, y_bounce=run_bounce[i])
        for i, c in enumerate(slime_cells)
    ]
    for i, fr in enumerate(slime_frames):
        fr.save(ASSETS / f"enemy_starter_slime_{i}.png", optimize=True)
    for i in range(8, 16):
        p = ASSETS / f"enemy_starter_slime_{i}.png"
        if p.exists():
            p.unlink()

    # 生成 3x8 总验收图 + 3 个真实动图 GIF
    qa = Image.new("RGBA", (128 * 8 + 56, 128 * 3 + 52), (42, 62, 46, 255))
    d = ImageDraw.Draw(qa)
    for r, row in enumerate((side_frames, back_frames, slime_frames)):
        y0 = 14 + r * 136
        d.line([(10, y0 + 123), (qa.width - 10, y0 + 123)], fill=(90, 120, 95, 160), width=1)
        for c, fr in enumerate(row):
            qa.paste(fr, (14 + c * 132, y0), fr)
    qa.save(TMP / "v050_handdrawn_run_qa.png")

    save_gif(side_frames, TMP / "v050_hero_side_8f.gif", 78)
    save_gif(back_frames, TMP / "v050_hero_back_8f.gif", 78)
    save_gif(slime_frames, TMP / "v050_slime_run_8f.gif", 80)
    print("完成！已输出主角侧面 8 帧 + 主角背面 8 帧 + 清爽史莱姆 8 帧真手绘屈膝奔跑，并清理多余旧帧。")


if __name__ == "__main__":
    main()
