# -*- coding: utf-8 -*-
"""
为全部 5 只可收服稀有怪制作「局部躯体异色 + 精致形象小改」专属精灵帧（绝不使用低级全局 hue-rotate！）。

输出（均 128x128 透明 PNG，放入 game/assets/，由 ASSET_URL 自动加载）：
  1. 稀有·星辉史莱姆：enemy_rare_slime_0..5, pet_rare_slime_idle_0..3, pet_rare_slime_atk_0..3
     - 躯体/水洼转星辉薰衣草紫，头顶加一枚精致古金小星冠
  2. 稀有·雪绒猫娘：  enemy_rare_catgirl_0..5, pet_rare_cat_idle_0..3, pet_rare_cat_atk_0..3
     - 严格保白爪/金眼/粉肉垫，红发转银白香槟金、橘耳/橘尾转雪白+淡金条纹
  3. 稀有·绯金小恶魔：enemy_rare_devil_0..8, pet_rare_devil_idle_0..3, pet_rare_devil_atk_0..3
     - 严格保肤色，紫发转银玫粉、蝠翼与衣饰转暗红鎏金，头顶加微型悬浮金环
  4. 稀有·绯月蜘蛛娘：enemy_rare_spider_0..4, pet_rare_spider_idle_0..3, pet_rare_spider_atk_0..3
     - 严格保肤色与黑发，蛛腹饰以猩红金沙漏月纹 + 发侧红宝石结
  5. 稀有·金翼蓝龙娘：enemy_rare_dragon_blue_0..15, pet_rare_dragon_blue_idle_0..7,
                      pet_rare_dragon_blue_atk_0..3, pet_rare_dragon_blue_idle_blink
     - 严格保肤色与冰蓝发，龙翼/角/尾棘转璀璨霜金圣翼 + 头顶金星冠

同步输出对比验收图 _tmp/rare_variants_qa.png（上排普通原怪、下排稀有异色小改怪，一眼直观对比）。
"""
import colorsys
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "game" / "assets"
TMP = ROOT / "_tmp"

INK = (34, 22, 28, 255)


def is_outline(r, g, b):
    return max(r, g, b) < 58


def is_skin(r, g, b):
    """精准保护暖白/桃粉肤色与脸颊腮红，绝不把人物皮肤染绿或染紫。"""
    if r < 185 or g < 135 or b < 115:
        return False
    h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
    return (h <= 0.11 or h >= 0.94) and s <= 0.42 and v >= 0.72 and r >= g and r >= b


def head_top_anchor(im):
    """找到角色头顶中心 (cx, top_y)，用于逐帧跟随绘制头顶小皇冠/光环。"""
    w, h = im.size
    px = im.load()
    for y in range(h):
        xs = [x for x in range(w) if px[x, y][3] > 120]
        if len(xs) >= 5:
            # 取顶下 6 行内的加权水平中心
            band = []
            for yy in range(y, min(h, y + 8)):
                band.extend(x for x in range(w) if px[x, yy][3] > 120)
            cx = (min(band) + max(band)) // 2 if band else (min(xs) + max(xs)) // 2
            return cx, y
    return w // 2, 16


def draw_mini_crown(im, cx, ty, color=(246, 202, 82, 255), gem=(244, 63, 94, 255)):
    """在头顶绘制一枚精致像素风古金小王冠（带深墨轮廓与宝石点缀）。"""
    d = ImageDraw.Draw(im)
    by = max(10, ty + 2)
    pts = [
        (cx - 8, by), (cx - 9, by - 7), (cx - 4, by - 3),
        (cx, by - 9), (cx + 4, by - 3), (cx + 9, by - 7), (cx + 8, by),
    ]
    d.polygon(pts, fill=color, outline=INK)
    d.rectangle((cx - 7, by - 2, cx + 7, by), fill=(214, 158, 52, 255))
    d.ellipse((cx - 2, by - 5, cx + 2, by - 1), fill=gem, outline=INK)


def draw_mini_halo(im, cx, ty):
    """在头顶悬浮一枚精致古金小光环。"""
    d = ImageDraw.Draw(im)
    hy = max(6, ty - 4)
    d.ellipse((cx - 11, hy - 3, cx + 11, hy + 4), outline=INK, width=3)
    d.ellipse((cx - 10, hy - 2, cx + 10, hy + 3), outline=(252, 214, 96, 255), width=2)


def draw_ruby_hairpin(im, cx, ty):
    """在发侧绘制一枚红宝石金边蝴蝶发饰。"""
    d = ImageDraw.Draw(im)
    px, py = min(116, cx + 11), min(112, ty + 14)
    pts = [(px - 5, py - 3), (px, py - 1), (px + 5, py - 3), (px + 5, py + 3), (px, py + 1), (px - 5, py + 3)]
    d.polygon(pts, fill=(235, 42, 78, 255), outline=INK)
    d.ellipse((px - 2, py - 2, px + 2, py + 2), fill=(252, 216, 108, 255), outline=INK)


def recolor_pixels(im, fn):
    src = im.convert("RGBA")
    w, h = src.size
    out = Image.new("RGBA", (w, h))
    sp, dp = src.load(), out.load()
    for y in range(h):
        for x in range(w):
            r, g, b, a = sp[x, y]
            if a == 0:
                dp[x, y] = (0, 0, 0, 0)
            else:
                nr, ng, nb = fn(x, y, r, g, b)
                dp[x, y] = (
                    max(0, min(255, int(round(nr)))),
                    max(0, min(255, int(round(ng)))),
                    max(0, min(255, int(round(nb)))),
                    a,
                )
    return out


# ---------------- 5 种局部异色映射函数 ----------------

def fn_rare_slime(x, y, r, g, b):
    """星辉史莱姆：蓝水体 -> 星辉紫罗兰 + 局部金星高光，保眼白与暗描边。"""
    if is_outline(r, g, b):
        return r, g, b
    h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
    if 0.46 <= h <= 0.68 and s > 0.14:
        # 亮高光偏淡冰紫，中暗部偏星辉薰衣草紫
        nh = 0.745 + (1.0 - v) * 0.045
        ns = min(0.78, s * 0.92 + 0.05)
        nv = min(1.0, v * 1.03)
        rr, gg, bb = colorsys.hsv_to_rgb(nh, ns, nv)
        return rr * 255, gg * 255, bb * 255
    return r, g, b


def fn_rare_catgirl(x, y, r, g, b):
    """雪绒金猫娘：红发 -> 香槟银白金；橘毛/耳/尾 -> 雪白+暖金条纹；严保金眼与白爪粉肉垫！"""
    if is_outline(r, g, b):
        return r, g, b
    h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
    # 原本深红头发（h < 0.055 or h > 0.93, s > 0.42）-> 银白微金香槟发
    if (h < 0.052 or h > 0.93) and s > 0.40:
        nh = 0.115
        ns = min(0.24, s * 0.25)
        nv = min(0.98, 0.56 + v * 0.44)
        rr, gg, bb = colorsys.hsv_to_rgb(nh, ns, nv)
        return rr * 255, gg * 255, bb * 255
    # 橘色猫身/猫耳/猫尾（0.052 <= h <= 0.125, s > 0.36）-> 淡雪银灰 + 暖金耳尾斑
    if 0.052 <= h <= 0.125 and s > 0.36:
        # 保留瞳孔区域（眼睛在中上脸部 y 38..62, x 52..88 饱和高金黄）
        if 40 <= y <= 62 and 50 <= x <= 88 and h >= 0.095:
            return r, g, b
        nh = 0.11
        ns = s * 0.22
        nv = min(0.96, 0.58 + v * 0.40)
        rr, gg, bb = colorsys.hsv_to_rgb(nh, ns, nv)
        return rr * 255, gg * 255, bb * 255
    return r, g, b


def fn_rare_devil(x, y, r, g, b):
    """绯金小恶魔：保肤色！紫发 -> 银粉玫瑰发；紫黑蝠翼/裙装 -> 绯红鎏金。"""
    if is_outline(r, g, b) or is_skin(r, g, b):
        return r, g, b
    h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
    # 紫色系（发/翼/裙/靴：h 0.68..0.90）
    if 0.68 <= h <= 0.91 and s > 0.18:
        if y < 64 and v > 0.36:
            # 头发区 -> 银白玫瑰金发
            nh = 0.955
            ns = min(0.32, s * 0.42)
            nv = min(0.96, 0.52 + v * 0.48)
        else:
            # 翅膀/裙装/靴子 -> 贵族绯红暗金
            nh = 0.975 if v > 0.30 else 0.95
            ns = min(0.84, s * 1.12 + 0.10)
            nv = min(0.88, v * 1.12)
        rr, gg, bb = colorsys.hsv_to_rgb(nh, ns, nv)
        return rr * 255, gg * 255, bb * 255
    return r, g, b


def fn_rare_spider(x, y, r, g, b):
    """绯月蜘蛛娘：保肤色与黑发！白色上衣与长袖改为优雅钴蓝/宝蓝西幻衬衫，蛛腹微透暗紫红光泽。"""
    if is_outline(r, g, b) or is_skin(r, g, b):
        return r, g, b
    # 上衣区域（y 52..88）：原白衬衫为高明度低饱和中性白/浅灰，转为宝蓝/钴蓝衬衫并完整保留明暗褶皱
    if 52 <= y <= 88:
        lum = (r + g + b) / 3.0
        sat = max(r, g, b) - min(r, g, b)
        if lum >= 122 and sat <= 38:
            t = max(0.0, min(1.0, (lum - 110.0) / 145.0))
            nr = 28 + t * 58
            ng = 76 + t * 108
            nb = 165 + t * 88
            return nr, ng, nb
    # 下半部蛛腹/蛛腿深暗区微透血月暗紫红光泽
    if y >= 62 and max(r, g, b) < 115:
        return min(255, r * 1.32 + 12), g * 0.88, min(255, b * 1.12 + 6)
    return r, g, b


def decorate_rare_spider(im):
    """给蜘蛛娘发侧加红宝石发饰，并在蛛腹高光旁绘一枚绯红金沙漏小纹章。"""
    cx, ty = head_top_anchor(im)
    draw_ruby_hairpin(im, cx, ty)
    # 在蛛腹区域（左侧偏下 y=74..96, x=18..48）寻找深色实体像素中心贴一枚小猩红菱纹
    px = im.load()
    pts = [(x, y) for y in range(74, 98) for x in range(18, 52) if px[x, y][3] > 200 and max(px[x, y][:3]) < 95]
    if len(pts) > 30:
        mx = sum(p[0] for p in pts) // len(pts)
        my = sum(p[1] for p in pts) // len(pts)
        d = ImageDraw.Draw(im)
        # 绯红沙漏双三角纹章
        d.polygon([(mx - 4, my - 5), (mx + 4, my - 5), (mx, my)], fill=(244, 63, 94, 240), outline=(250, 204, 21, 220))
        d.polygon([(mx - 4, my + 5), (mx + 4, my + 5), (mx, my)], fill=(244, 63, 94, 240), outline=(250, 204, 21, 220))


def fn_identity(x, y, r, g, b):
    """保持原色不变（用于仅改变角形态的稀有龙娘）。"""
    return r, g, b


def reshape_dragon_horn(im: Image.Image, palette: str = "blue"):
    """龙娘稀有个体专属：保留原全身配色，抹去原小弯角，重绘更修长华丽的「分叉王冠龙角」（4x 超采样暗描边+赛璐璐高光）。"""
    px = im.load()
    # 1) 定位本帧原龙角锚点（上半区左侧深色角像素）
    horn_pts = []
    for y in range(2, 34):
        for x in range(24, 72):
            r, g, b, a = px[x, y]
            if a < 100:
                continue
            lum = (r + g + b) / 3.0
            sat = max(r, g, b) - min(r, g, b)
            # 蓝/红龙娘原角均为黑曜石暗色带微蓝/微红反光，比明亮的头发更暗或偏左上方
            if (x < 56 and y < 28) or (lum < 95 and y < 28 and x < 68):
                horn_pts.append((x, y))

    if not horn_pts:
        return

    # 角根部大致位于原角最右下方接入发顶处
    bx = max(p[0] for p in horn_pts) - 2
    by = max(p[1] for p in horn_pts) - 3

    # 2) 仅擦除突出在发顶外部的原小弯角（严格保护蓝/红高饱和亮发像素）
    for y in range(2, min(32, by + 3)):
        for x in range(22, bx + 2):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
            is_blue_hair = (palette == "blue" and 0.50 <= h <= 0.66 and s > 0.35 and v > 0.36)
            is_red_hair = (palette == "red" and (h < 0.06 or h > 0.92) and s > 0.38 and v > 0.34)
            if is_blue_hair or is_red_hair:
                continue
            # 位于原角斜带上方/左侧的非发色像素全部清掉
            if y < by - 2 or x < bx - 6:
                px[x, y] = (0, 0, 0, 0)

    # 3) 在 4x 超采样透明层上绘制修长优雅的「高阶双弯长龙角」（反曲上扬月牙双角 + 细小分枝，剪影与普通短弯角截然不同）
    S = 4
    layer = Image.new("RGBA", (128 * S, 128 * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    if palette == "blue":
        outline_c = (12, 22, 42, 255)
        dark_c = (28, 46, 82, 255)
        mid_c = (72, 168, 232, 255)
        tip_c = (206, 242, 255, 255)
    else:
        outline_c = (38, 12, 18, 255)
        dark_c = (74, 22, 32, 255)
        mid_c = (218, 68, 56, 255)
        tip_c = (255, 212, 130, 255)

    def P(dx, dy):
        return (int((bx + dx) * S), int((by + dy) * S))

    # 远侧副角（从头顶右后方修长上扬弯出，形成清晰的对称高阶双角剪影）
    back_horn = [
        P(9, -3),
        P(13, -10),
        P(17, -17),
        P(22, -22),
        P(20, -14),
        P(16, -7),
        P(12, -1),
    ]
    d.polygon(back_horn, fill=dark_c, outline=outline_c, width=int(1.6 * S))
    d.polygon([P(13, -10), P(17, -16), P(21, -21), P(18, -14), P(15, -9)], fill=mid_c)

    # 近侧主长角：从角根向左上优雅弯出，再高高反曲直指天空（优雅 S 形龙角 + 一枚精致后挑小叉）
    main_horn = [
        P(2, 2),
        P(-4, 0),
        P(-11, -3),
        P(-18, -8),
        P(-24, -14),   # 向左上伸展的修长弯弧外脊
        P(-18, -12),
        P(-15, -16),
        P(-14, -24),   # 高耸反曲主尖（竖直上扬，与普通趴伏短角形成鲜明轮廓差）
        P(-10, -17),
        P(-7, -11),
        P(-2, -6),
        P(4, -2),
    ]
    d.polygon(main_horn, fill=dark_c, outline=outline_c, width=int(1.6 * S))

    # 赛璐璐中层受光面（沿龙角上脊）
    mid_poly = [
        P(-2, -2), P(-9, -6), P(-16, -10), P(-22, -13),
        P(-16, -12), P(-14, -22), P(-11, -15), P(-7, -10), P(0, -4),
    ]
    d.polygon(mid_poly, fill=mid_c)

    # 亮晶角尖与节纹高光
    d.polygon([P(-14, -23), P(-12, -17), P(-14, -16)], fill=tip_c)
    d.polygon([P(-23, -14), P(-18, -12), P(-19, -10)], fill=tip_c)
    d.polygon([P(21, -21), P(18, -16), P(20, -15)], fill=tip_c)

    # 重描外轮廓保证 128px 下清晰锐利
    d.line(main_horn + [main_horn[0]], fill=outline_c, width=int(1.35 * S), joint="curve")
    d.line(back_horn + [back_horn[0]], fill=outline_c, width=int(1.25 * S), joint="curve")

    horn_128 = layer.resize((128, 128), Image.Resampling.LANCZOS)
    im.alpha_composite(horn_128)


def decorate_rare_dragon_blue(im):
    reshape_dragon_horn(im, "blue")


def decorate_rare_dragon_red(im):
    reshape_dragon_horn(im, "red")


def process_series(src_prefix, dst_prefix, count, color_fn, deco_fn=None):
    n_ok = 0
    for i in range(count):
        src_p = ASSETS / f"{src_prefix}_{i}.png"
        if not src_p.exists():
            continue
        im = recolor_pixels(Image.open(src_p), color_fn)
        if deco_fn:
            deco_fn(im)
        im.save(ASSETS / f"{dst_prefix}_{i}.png", optimize=True)
        n_ok += 1
    return n_ok


def main():
    TMP.mkdir(parents=True, exist_ok=True)
    total = 0

    def crown_slime(im):
        cx, ty = head_top_anchor(im)
        draw_mini_crown(im, cx, ty, color=(250, 212, 92, 255), gem=(192, 132, 252, 255))

    def crown_cat(im):
        cx, ty = head_top_anchor(im)
        draw_ruby_hairpin(im, cx - 2, ty + 2)

    def halo_devil(im):
        cx, ty = head_top_anchor(im)
        draw_mini_halo(im, cx, ty)

    def crown_dragon(im):
        cx, ty = head_top_anchor(im)
        draw_mini_crown(im, cx + 2, ty, color=(250, 214, 98, 255), gem=(56, 189, 248, 255))

    jobs = [
        ("enemy_slime",          "enemy_rare_slime",          6,  fn_rare_slime,       crown_slime),
        ("pet_slime_idle",       "pet_rare_slime_idle",       4,  fn_rare_slime,       crown_slime),
        ("pet_slime_atk",        "pet_rare_slime_atk",        4,  fn_rare_slime,       crown_slime),

        ("enemy_catgirl",        "enemy_rare_catgirl",        6,  fn_rare_catgirl,     crown_cat),
        ("pet_cat_idle",         "pet_rare_cat_idle",         4,  fn_rare_catgirl,     crown_cat),
        ("pet_cat_atk",          "pet_rare_cat_atk",          4,  fn_rare_catgirl,     crown_cat),

        ("enemy_devil",          "enemy_rare_devil",          9,  fn_rare_devil,       halo_devil),
        ("pet_devil_idle",       "pet_rare_devil_idle",       4,  fn_rare_devil,       halo_devil),
        ("pet_devil_atk",        "pet_rare_devil_atk",        4,  fn_rare_devil,       halo_devil),

        ("enemy_spider",         "enemy_rare_spider",         5,  fn_rare_spider,      decorate_rare_spider),
        ("pet_spider_idle",      "pet_rare_spider_idle",      4,  fn_rare_spider,      decorate_rare_spider),
        ("pet_spider_atk",       "pet_rare_spider_atk",       4,  fn_rare_spider,      decorate_rare_spider),

        ("enemy_dragon_blue",    "enemy_rare_dragon_blue",   16,  fn_identity,         decorate_rare_dragon_blue),
        ("pet_dragon_blue_idle", "pet_rare_dragon_blue_idle", 8,  fn_identity,         decorate_rare_dragon_blue),
        ("pet_dragon_blue_atk",  "pet_rare_dragon_blue_atk",  4,  fn_identity,         decorate_rare_dragon_blue),

        ("enemy_dragon_red",     "enemy_rare_dragon_red",    16,  fn_identity,         decorate_rare_dragon_red),
        ("pet_dragon_idle",      "pet_rare_dragon_red_idle",  8,  fn_identity,         decorate_rare_dragon_red),
        ("pet_dragon_atk",       "pet_rare_dragon_red_atk",   4,  fn_identity,         decorate_rare_dragon_red),
    ]
    for sp, dp, cnt, cfn, dfn in jobs:
        total += process_series(sp, dp, cnt, cfn, dfn)

    # 蓝/红龙娘眨眼单帧
    for src_name, dst_name, deco_fn in [
        ("pet_dragon_blue_idle_blink.png", "pet_rare_dragon_blue_idle_blink.png", decorate_rare_dragon_blue),
        ("pet_dragon_idle_blink.png",      "pet_rare_dragon_red_idle_blink.png",  decorate_rare_dragon_red),
    ]:
        blink_src = ASSETS / src_name
        if blink_src.exists():
            im = Image.open(blink_src).convert("RGBA")
            deco_fn(im)
            im.save(ASSETS / dst_name, optimize=True)
            total += 1

    # 生成上下对比验收图（上排普通原怪，下排稀有异色/异角变体）
    pairs = [
        ("enemy_slime_0",       "enemy_rare_slime_0"),
        ("enemy_catgirl_0",     "enemy_rare_catgirl_0"),
        ("enemy_devil_0",       "enemy_rare_devil_0"),
        ("enemy_spider_0",      "enemy_rare_spider_0"),
        ("enemy_dragon_blue_0", "enemy_rare_dragon_blue_0"),
        ("enemy_dragon_red_0",  "enemy_rare_dragon_red_0"),
    ]
    qa = Image.new("RGBA", (20 + len(pairs) * 158 + 10, 340), (46, 78, 56, 255))
    for idx, (orig, rare) in enumerate(pairs):
        im_o = Image.open(ASSETS / f"{orig}.png").convert("RGBA").resize((144, 144), Image.NEAREST)
        im_r = Image.open(ASSETS / f"{rare}.png").convert("RGBA").resize((144, 144), Image.NEAREST)
        qa.alpha_composite(im_o, (20 + idx * 158, 18))
        qa.alpha_composite(im_r, (20 + idx * 158, 178))
    qa_path = TMP / "rare_variants_qa.png"
    qa.save(qa_path)
    print(f"完成！共生成 {total} 张稀有怪专属帧，对比验收图：{qa_path}")


if __name__ == "__main__":
    main()
