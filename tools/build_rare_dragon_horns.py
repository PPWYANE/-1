"""从 AI 按原微像素画风精绘的盘羊卷角参考图提取高阶「盘羊卷曲龙角」透明贴片，
并逐帧动态对齐头顶锚点贴合到 rare_dragon_blue（29帧）与 rare_dragon_red（29帧）全部帧上。

严格保留双龙娘原全身配色、翅膀、尾巴与头发，仅替换龙角为原画风精绘盘羊卷角！
"""
import colorsys
from collections import deque
from pathlib import Path
from PIL import Image

ROOT = Path(r"E:\workbuddy")
ASSETS = ROOT / "game" / "assets"
REF_DIR = ROOT / "素材" / "宠物素材" / "稀有龙角原图"
REF_DIR.mkdir(parents=True, exist_ok=True)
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

    # 清理盘羊角中间被卷角围住的纯白闭合空洞（仅上半区 y < 0.45*h）
    for y in range(int(h * 0.45)):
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
                        if 0 <= nx < w and 0 <= ny < int(h * 0.48) and not visited[ny][nx]:
                            rr, gg, bb, aa = px[nx, ny]
                            if aa > 0 and is_bg(rr, gg, bb):
                                visited[ny][nx] = True
                                cq.append((nx, ny))
                if len(comp) >= 25:
                    for cx, cy in comp:
                        px[cx, cy] = (0, 0, 0, 0)
    return rgba


def extract_horn_patch(ref_path: Path):
    """把精绘参考图按 enemy_dragon_blue_0.png 精确对齐缩放到 128x128，通过差分+色相抠出完整盘羊双角贴片。"""
    orig = Image.open(ASSETS / "enemy_dragon_blue_0.png").convert("RGBA")
    ref_raw = remove_white_bg_flood(Image.open(ref_path))

    # 用非透明 bbox 将参考图对齐回 128x128 坐标系（以脚底与主体宽对齐）
    ref_128 = ref_raw.resize((128, 128), Image.Resampling.LANCZOS)

    # 通过与原图逐像素差分 + 头部上半区掩码提取出盘羊双角（含左大盘羊卷角与右后小弯角）
    op = orig.load()
    rp = ref_128.load()
    horn = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    hp = horn.load()

    for y in range(0, 50):
        for x in range(18, 112):
            rr, rg, rb, ra = rp[x, y]
            if ra < 45:
                continue
            or_, og, ob, oa = op[x, y]
            # 1) 原图完全透明但参考图有像素 -> 100% 是新增的盘羊卷角外轮廓
            if oa < 40:
                hp[x, y] = (rr, rg, rb, ra)
                continue
            # 2) 在卷角覆盖头发的位置：盘羊角呈深黑曜石灰蓝(低饱和)或亮冰青白(高明度低饱和)，或与原图色差明显
            diff = abs(rr - or_) + abs(rg - og) + abs(rb - ob)
            h, s, v = colorsys.rgb_to_hsv(rr / 255.0, rg / 255.0, rb / 255.0)
            # 左侧盘羊角主圈区域 (x 24..68, y 4..45) 与顶部右角 (x 62..106, y 4..44)
            in_left_coil = (24 <= x <= 68 and 4 <= y <= 45)
            in_right_horn = (62 <= x <= 106 and 4 <= y <= 44)
            if (in_left_coil or in_right_horn) and (diff > 55 or (s < 0.32 and v < 0.48) or (v > 0.72 and s < 0.58 and y < 44)):
                # 保护原图蓝发中亮区不被误抠（脸部与前刘海中心 x 56..86, y 22..48）
                if 56 <= x <= 86 and 20 <= y <= 48 and diff < 95:
                    continue
                hp[x, y] = (rr, rg, rb, ra)

    # 轻度清理孤立 1px 噪点
    clean = horn.copy()
    cp = clean.load()
    for y in range(1, 49):
        for x in range(19, 111):
            if hp[x, y][3] == 0:
                continue
            nb = sum(1 for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)) if hp[x + dx, y + dy][3] > 60)
            if nb == 0:
                cp[x, y] = (0, 0, 0, 0)
    return clean


def recolor_horn_to_red(horn_blue: Image.Image) -> Image.Image:
    """将冰蓝盘羊角贴片转为匹配红龙娘的黑曜石-绯红-熔金盘羊角。"""
    out = Image.new("RGBA", horn_blue.size, (0, 0, 0, 0))
    sp, dp = horn_blue.load(), out.load()
    for y in range(128):
        for x in range(128):
            r, g, b, a = sp[x, y]
            if a == 0:
                continue
            h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
            if s > 0.14 and 0.45 <= h <= 0.72:
                # 冰蓝/青白高光 -> 绯红/暖珊瑚金高光；深蓝骨节 -> 暗赤黑曜石
                nh = 0.992 if v < 0.65 else 0.035
                ns = min(0.86, s * 1.05)
                nv = min(1.0, v * 1.02)
                rr, gg, bb = colorsys.hsv_to_rgb(nh, ns, nv)
                dp[x, y] = (int(rr * 255), int(gg * 255), int(bb * 255), a)
            else:
                # 暗黑曜石骨节微偏暖红
                dp[x, y] = (min(255, int(r * 1.12)), int(g * 0.92), int(b * 0.90), a)
    return out


def head_crown_anchor(im: Image.Image):
    """测量当前帧龙娘头部中心 X 与发顶 Y，供盘羊角贴片逐帧精准跟随头部起伏。"""
    px = im.load()
    # 以眼睛/头顶主发区 (y 14..42, x 44..94) 的非透明像素质心与最顶发色 Y 定位
    xs, ys = [], []
    for y in range(14, 44):
        for x in range(44, 96):
            r, g, b, a = px[x, y]
            if a > 120:
                h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
                # 只取高饱和头发色，排除旧角干扰
                if s > 0.35 and v > 0.32:
                    xs.append(x)
                    ys.append(y)
    if not xs:
        return 70, 14
    return int(round(sum(xs) / len(xs))), min(ys)


def erase_old_stubby_horn(im: Image.Image, palette: str, dx: int, dy: int):
    """擦除原小弯角露在发顶外侧的部分，避免双角重叠。"""
    px = im.load()
    for y in range(max(0, 4 + dy), min(36, 30 + dy)):
        for x in range(max(0, 26 + dx), min(72, 66 + dx)):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
            is_blue_hair = (palette == "blue" and 0.50 <= h <= 0.67 and s > 0.35 and v > 0.34)
            is_red_hair = (palette == "red" and (h < 0.06 or h > 0.92) and s > 0.38 and v > 0.32)
            if is_blue_hair or is_red_hair:
                continue
            if y < 24 + dy or x < 54 + dx:
                px[x, y] = (0, 0, 0, 0)


def apply_horn_to_frame(src_path: Path, dst_path: Path, horn_patch: Image.Image, ref_anchor, palette: str):
    im = Image.open(src_path).convert("RGBA")
    cx, ty = head_crown_anchor(im)
    dx = cx - ref_anchor[0]
    dy = ty - ref_anchor[1]
    erase_old_stubby_horn(im, palette, dx, dy)
    shifted = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    shifted.paste(horn_patch, (dx, dy), horn_patch)
    im.alpha_composite(shifted)
    im.save(dst_path, optimize=True)


def main():
    ref_src = Path(r"C:\Users\Pwyane\.gemini\antigravity\brain\d0ab0842-8cb1-4964-ab25-b5f961205f99\enemy_dragon_blue_royal_horns_1796731059724.jpg")
    ref_dst = REF_DIR / "rare_dragon_blue_spiral_horns.jpg"
    if ref_src.exists():
        ref_dst.write_bytes(ref_src.read_bytes())

    horn_blue = extract_horn_patch(ref_dst)
    horn_red = recolor_horn_to_red(horn_blue)
    horn_blue.save(TMP / "spiral_horn_blue.png")
    horn_red.save(TMP / "spiral_horn_red.png")

    ref_anchor = head_crown_anchor(Image.open(ASSETS / "enemy_dragon_blue_0.png").convert("RGBA"))
    print("Reference head anchor:", ref_anchor)

    total = 0
    series = [
        ("enemy_dragon_blue",    "enemy_rare_dragon_blue",   16, horn_blue, "blue"),
        ("pet_dragon_blue_idle", "pet_rare_dragon_blue_idle", 8, horn_blue, "blue"),
        ("pet_dragon_blue_atk",  "pet_rare_dragon_blue_atk",  4, horn_blue, "blue"),
        ("enemy_dragon_red",     "enemy_rare_dragon_red",    16, horn_red,  "red"),
        ("pet_dragon_idle",      "pet_rare_dragon_red_idle",  8, horn_red,  "red"),
        ("pet_dragon_atk",       "pet_rare_dragon_red_atk",   4, horn_red,  "red"),
    ]
    for sp, dp, cnt, patch, pal in series:
        for i in range(cnt):
            s = ASSETS / f"{sp}_{i}.png"
            if s.exists():
                apply_horn_to_frame(s, ASSETS / f"{dp}_{i}.png", patch, ref_anchor, pal)
                total += 1

    for src_name, dst_name, patch, pal in [
        ("pet_dragon_blue_idle_blink.png", "pet_rare_dragon_blue_idle_blink.png", horn_blue, "blue"),
        ("pet_dragon_idle_blink.png",      "pet_rare_dragon_red_idle_blink.png",  horn_red,  "red"),
    ]:
        s = ASSETS / src_name
        if s.exists():
            apply_horn_to_frame(s, ASSETS / dst_name, patch, ref_anchor, pal)
            total += 1

    # 生成 2x2 高清对比 QA 图（上排普通蓝/红龙娘，下排盘羊卷角稀有蓝/红龙娘 + 独立角贴片）
    qa = Image.new("RGBA", (620, 340), (46, 78, 56, 255))
    cols = [
        ("enemy_dragon_blue_0.png", "enemy_rare_dragon_blue_0.png"),
        ("enemy_dragon_red_0.png",  "enemy_rare_dragon_red_0.png"),
        ("pet_dragon_blue_idle_0.png", "pet_rare_dragon_blue_idle_0.png"),
        ("pet_dragon_idle_0.png", "pet_rare_dragon_red_idle_0.png"),
    ]
    for idx, (o, r) in enumerate(cols):
        imo = Image.open(ASSETS / o).convert("RGBA").resize((140, 140), Image.NEAREST)
        imr = Image.open(ASSETS / r).convert("RGBA").resize((140, 140), Image.NEAREST)
        qa.alpha_composite(imo, (16 + idx * 148, 18))
        qa.alpha_composite(imr, (16 + idx * 148, 178))
    qa_path = TMP / "rare_dragon_horns_qa.png"
    qa.save(qa_path)
    print(f"完成！共更新 {total} 帧稀有龙娘盘羊角，QA 图：{qa_path}")


if __name__ == "__main__":
    main()
