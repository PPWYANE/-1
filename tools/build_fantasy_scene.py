# -*- coding: utf-8 -*-
"""
从奇幻手绘场景原画图集（素材/场景/奇幻手绘原图/）提取高精度 RGBA 装饰物精灵，
去白底 + 挖除封闭纯白背景空洞 + 边缘反预乘去白边（在深绿草地上 0 白边），
同时用新树木合成外圈密林地砖 sc_gr_tree_0..5.png，输出至 game/assets/。
"""
import os
import random
import shutil
from collections import deque
from pathlib import Path
from PIL import Image, ImageEnhance, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "素材" / "场景" / "奇幻手绘原图"
ASSETS = ROOT / "game" / "assets"


def find_split_valleys(im, n_parts, axis="x"):
    """沿指定轴统计非白像素密度，在等分点附近找最干净的空白分割线。"""
    rgb = im.convert("RGB")
    w, h = rgb.size
    px = rgb.load()
    length = w if axis == "x" else h
    other = h if axis == "x" else w
    counts = []
    for i in range(length):
        c = 0
        if axis == "x":
            for j in range(0, other, 2):
                r, g, b = px[i, j]
                if min(r, g, b) < 240 or (max(r, g, b) - min(r, g, b)) > 12:
                    c += 1
        else:
            for j in range(0, other, 2):
                r, g, b = px[j, i]
                if min(r, g, b) < 240 or (max(r, g, b) - min(r, g, b)) > 12:
                    c += 1
        counts.append(c)

    cuts = [0]
    for k in range(1, n_parts):
        guess = int(length * k / n_parts)
        win = int(length * 0.10)
        lo, hi = max(1, guess - win), min(length - 2, guess + win)
        best = min(range(lo, hi + 1), key=lambda idx: (counts[idx], abs(idx - guess)))
        cuts.append(best)
    cuts.append(length)
    return cuts


def strip_white_clean(cell_img, aggressive_holes=False):
    """
    1) 四边泛洪剥离纯白/近白背景
    2) 清除封闭纯白背景洞（如橡树枝干缝隙、三叶草茎间缝隙），保护暖黄花瓣与青灰石面
    3) 轮廓外沿 2px 反预乘去白边（unmultiply against #FFFFFF），彻底消除深草地上的灰白毛边
    """
    im = cell_img.convert("RGBA")
    w, h = im.size
    px = im.load()

    def is_outer_white(r, g, b):
        return min(r, g, b) >= 236 and (max(r, g, b) - min(r, g, b)) <= 16

    seen = bytearray(w * h)
    q = deque()
    for x in range(w):
        for y in (0, h - 1):
            r, g, b, _ = px[x, y]
            if is_outer_white(r, g, b) and not seen[y * w + x]:
                seen[y * w + x] = 1
                q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            r, g, b, _ = px[x, y]
            if is_outer_white(r, g, b) and not seen[y * w + x]:
                seen[y * w + x] = 1
                q.append((x, y))

    while q:
        cx, cy = q.popleft()
        px[cx, cy] = (0, 0, 0, 0)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = cx + dx, cy + dy
            if 0 <= nx < w and 0 <= ny < h and not seen[ny * w + nx]:
                r, g, b, a = px[nx, ny]
                if a > 0 and is_outer_white(r, g, b):
                    seen[ny * w + nx] = 1
                    q.append((nx, ny))

    # 2) 封闭纯白背景空洞（严格中性纯白：绝不伤暖白花瓣 B<=225 或石碑冷灰）
    seen2 = bytearray(w * h)
    seed_min = 205 if aggressive_holes else 244
    seed_ch = 20 if aggressive_holes else 8
    walk_min = 195 if aggressive_holes else 242
    walk_ch = 22 if aggressive_holes else 10
    for sy in range(h):
        for sx in range(w):
            if seen2[sy * w + sx]:
                continue
            r, g, b, a = px[sx, sy]
            if a == 0 or min(r, g, b) < seed_min or (max(r, g, b) - min(r, g, b)) > seed_ch:
                continue
            dq = deque([(sx, sy)])
            seen2[sy * w + sx] = 1
            comp = []
            strict_cnt = 0
            while dq:
                cx, cy = dq.popleft()
                comp.append((cx, cy))
                rc, gc, bc, _ = px[cx, cy]
                if min(rc, gc, bc) >= 245 and (max(rc, gc, bc) - min(rc, gc, bc)) <= 8:
                    strict_cnt += 1
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = cx + dx, cy + dy
                    if 0 <= nx < w and 0 <= ny < h and not seen2[ny * w + nx]:
                        rn, gn, bn, an = px[nx, ny]
                        if an > 0 and min(rn, gn, bn) >= walk_min and (max(rn, gn, bn) - min(rn, gn, bn)) <= walk_ch:
                            seen2[ny * w + nx] = 1
                            dq.append((nx, ny))
            min_hole = 3 if aggressive_holes else 14
            min_ratio = 0.15 if aggressive_holes else 0.55
            if len(comp) >= min_hole and (strict_cnt >= len(comp) * min_ratio or (aggressive_holes and len(comp) <= 260)):
                for cx, cy in comp:
                    px[cx, cy] = (0, 0, 0, 0)

    # 3) 轮廓边界反预乘（Unmultiply White）：将与透明相邻 2 层内的白混色边缘还原为真实深色半透明线稿
    for _pass in range(2):
        orig = im.copy()
        opx = orig.load()
        for y in range(h):
            for x in range(w):
                r, g, b, a = opx[x, y]
                if a == 0:
                    continue
                touches_zero = False
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        nx, ny = x + dx, y + dy
                        if not (0 <= nx < w and 0 <= ny < h) or opx[nx, ny][3] == 0:
                            touches_zero = True
                            break
                    if touches_zero:
                        break
                if not touches_zero:
                    continue
                mx, mn = max(r, g, b), min(r, g, b)
                # 仅处理偏亮且低饱和的白底抗锯齿过渡像素（深色线稿与纯白混合后亮度在 95..255，色度低）
                if mn > 90 and (mx - mn) <= 36:
                    # 假设原始线稿深色约为 ~38，反推真实不透明度
                    cov = max(0.0, min(1.0, (250.0 - mn) / (250.0 - 42.0)))
                    if cov < 0.08:
                        px[x, y] = (0, 0, 0, 0)
                    else:
                        nr = int(max(24, min(255, (r - (1.0 - cov) * 255.0) / cov)))
                        ng = int(max(28, min(255, (g - (1.0 - cov) * 255.0) / cov)))
                        nb = int(max(24, min(255, (b - (1.0 - cov) * 255.0) / cov)))
                        na = int(round(a * cov))
                        px[x, y] = (nr, ng, nb, na)

    # 4) 清理小于 20px 的孤立噪点（保留小碎石组里的独立小石子：按相对距离或阈值控制）
    seen3 = bytearray(w * h)
    comps = []
    for y in range(h):
        for x in range(w):
            if seen3[y * w + x] or px[x, y][3] == 0:
                continue
            dq = deque([(x, y)])
            seen3[y * w + x] = 1
            comp = []
            while dq:
                cx, cy = dq.popleft()
                comp.append((cx, cy))
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        nx, ny = cx + dx, cy + dy
                        if 0 <= nx < w and 0 <= ny < h and not seen3[ny * w + nx] and px[nx, ny][3] > 0:
                            seen3[ny * w + nx] = 1
                            dq.append((nx, ny))
            comps.append(comp)
    for comp in comps:
        if len(comp) < 16:
            for cx, cy in comp:
                px[cx, cy] = (0, 0, 0, 0)

    bb = im.getchannel("A").getbbox()
    if not bb:
        return im
    return im.crop(bb)


def resize_fit(im, target_w=None, target_h=None, pad=2):
    """按目标高或宽等比高质量缩放，并四周留 2px 透明安全边（与阴影几何兼容）。"""
    w, h = im.size
    if target_h is not None and target_w is not None:
        s = min(target_w / w, target_h / h)
    elif target_h is not None:
        s = target_h / h
    else:
        s = target_w / w
    nw = max(1, int(round(w * s)))
    nh = max(1, int(round(h * s)))
    resized = im.resize((nw, nh), Image.LANCZOS)
    # 调和一点点饱和度与对比度，使其融入 #388c5d 草地环境光
    rgb = ImageEnhance.Color(resized.convert("RGB")).enhance(0.92)
    out = rgb.convert("RGBA")
    out.putalpha(resized.getchannel("A"))
    canvas = Image.new("RGBA", (nw + pad * 2, nh + pad * 2), (0, 0, 0, 0))
    canvas.paste(out, (pad, pad), out)
    return canvas


def center_post_horiz(im):
    """根据底部 18% 木桩像素中心补齐左右透明边，使木桩精确位于画布水平正中 w/2。"""
    w, h = im.size
    px = im.load()
    y0 = int(h * 0.82)
    xs = [x for y in range(y0, h) for x in range(w) if px[x, y][3] > 60]
    if not xs:
        return im
    post_cx = (min(xs) + max(xs)) / 2.0
    left_need = max(post_cx, w - post_cx)
    nw = int(round(left_need * 2)) + 4
    ox = int(round(nw / 2.0 - post_cx))
    canvas = Image.new("RGBA", (max(nw, w), h), (0, 0, 0, 0))
    canvas.paste(im, (max(0, ox), 0), im)
    return canvas


def build_forest_tiles(raw_oak, raw_pine):
    """用新树木的纯树冠团块（不含树干、不贴边裁切）合成 6 张 128x128 密林底层砖 sc_gr_tree_0..5.png，
    即使渲染层随机翻转也完全自然，配合上层散落立姿大树形成立体密林围墙。"""
    from PIL import ImageDraw
    grass0 = Image.open(ASSETS / "sc_grass_0.png").convert("RGBA")
    grass1 = Image.open(ASSETS / "sc_grass_1.png").convert("RGBA")
    # 截取橡树最顶部纯叶团（不含树枝分叉），做圆形柔化遮罩制成各向同性的俯视灌丛团
    ow, oh = raw_oak.size
    crown = raw_oak.crop((int(ow * 0.12), 0, int(ow * 0.88), int(oh * 0.44))).resize((74, 64), Image.LANCZOS)
    cmask = Image.new("L", crown.size, 0)
    ImageDraw.Draw(cmask).ellipse((4, 4, 72, 62), fill=255)
    cmask = cmask.filter(ImageFilter.GaussianBlur(4))
    ca = Image.composite(crown.getchannel("A"), Image.new("L", crown.size, 0), cmask)
    crown.putalpha(ca)

    for idx in range(6):
        rnd = random.Random(3026 + idx * 131)
        # 必须使用纯透明 RGBA 底，绝不垫 128x128 方形草地底，彻底消除地图边缘密林的方形砖框！
        base = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
        # 树冠下方柔和圆形林荫（严格收在 16..112 安全区并羽化至 0，绝不触碰 0/128 边框）
        shade = Image.new("RGBA", (128, 128), (14, 34, 24, 0))
        sm = Image.new("L", (128, 128), 0)
        ImageDraw.Draw(sm).ellipse((18, 22, 110, 110), fill=62)
        sm = sm.filter(ImageFilter.GaussianBlur(10))
        shade.putalpha(sm)
        base.alpha_composite(shade)

        # 在砖内安全区 (20..108) 错落铺 2~3 团林冠灌丛，绝不触碰 0/128 边界
        spots = [
            (46 + rnd.randint(-6, 6), 48 + rnd.randint(-6, 6), 0.72),
            (80 + rnd.randint(-6, 6), 78 + rnd.randint(-6, 6), 0.78),
        ]
        if idx % 2 == 0:
            spots.append((76 + rnd.randint(-6, 6), 46 + rnd.randint(-6, 6), 0.62))
        for cx, cy, sc in spots:
            cw = int(round(crown.width * sc))
            ch = int(round(crown.height * sc))
            c_im = crown.resize((cw, ch), Image.LANCZOS)
            if rnd.random() < 0.5:
                c_im = c_im.transpose(Image.FLIP_LEFT_RIGHT)
            base.alpha_composite(c_im, (cx - cw // 2, cy - ch // 2))

        base.save(ASSETS / f"sc_gr_tree_{idx}.png", optimize=True)


def main():
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    trees_src = RAW_DIR / "trees_sheet.jpg"
    props_src = RAW_DIR / "rocks_bushes_sheet.jpg"
    road_src = RAW_DIR / "roadside_flora_sheet.jpg"

    # 1) 切分树木（1x3，树上无白花，开启 aggressive_holes 清净枝杈微小夹角）
    im_trees = Image.open(trees_src)
    xcuts = find_split_valleys(im_trees, 3, "x")
    raw_trees = [
        strip_white_clean(im_trees.crop((xcuts[i], 0, xcuts[i + 1], im_trees.height)), aggressive_holes=True)
        for i in range(3)
    ]

    # 2) 切分岩石与灌木（2x3）
    im_props = Image.open(props_src)
    pxcuts = find_split_valleys(im_props, 3, "x")
    pycuts = find_split_valleys(im_props, 2, "y")
    raw_props = []
    for r in range(2):
        for c in range(3):
            cell = im_props.crop((pxcuts[c], pycuts[r], pxcuts[c + 1], pycuts[r + 1]))
            raw_props.append(strip_white_clean(cell))

    # 3) 切分路边设施与花草（2x3）
    im_road = Image.open(road_src)
    rxcuts = find_split_valleys(im_road, 3, "x")
    rycuts = find_split_valleys(im_road, 2, "y")
    raw_road = []
    for r in range(2):
        for c in range(3):
            cell = im_road.crop((rxcuts[c], rycuts[r], rxcuts[c + 1], rycuts[r + 1]))
            raw_road.append(strip_white_clean(cell))

    # 保存规范化资产（按 1.25x 高清分辨率落盘，渲染时按缩放显示在高分屏更锐利）
    # 主角高 72px；树在世界上显示约 140~168px 高，岩石 42~88px，灌木 50~62px
    sign_clean = strip_white_clean(im_road.crop((rxcuts[0], rycuts[0], rxcuts[1], rycuts[1])), aggressive_holes=True)
    outputs = {
        "sc_tree_0": resize_fit(raw_trees[0], target_h=168),   # 阔叶橡树
        "sc_tree_1": resize_fit(raw_trees[1], target_h=156),   # 层叠松树
        "sc_tree_2": resize_fit(raw_trees[2], target_h=178),   # 古木雪松
        "sc_rock_0": resize_fit(raw_props[0], target_w=92),    # 青苔大岩簇
        "sc_rock_1": resize_fit(raw_props[1], target_w=60),    # 青苔中圆石
        "sc_rock_2": resize_fit(raw_props[2], target_w=46),    # 暖灰碎石组
        "sc_rock_3": resize_fit(raw_road[5],  target_w=44),    # 扁鹅卵石苔斑
        "sc_bush_0": resize_fit(raw_props[3], target_w=64),    # 翠绿灌木丛
        "sc_bush_1": resize_fit(raw_props[4], target_w=68),    # 浆果小花灌木
        "sc_bush_2": resize_fit(raw_props[5], target_w=62),    # 蕨叶野草丛
        "sc_sign_r": center_post_horiz(resize_fit(sign_clean, target_h=74)),  # 手绘木质路牌（朝右，木桩居中）
        "sc_sign_l": center_post_horiz(resize_fit(sign_clean.transpose(Image.FLIP_LEFT_RIGHT), target_h=74)),  # 朝左，木桩居中
        "sc_stele":  resize_fit(raw_road[1],  target_h=58),    # 符文苔藓界石
        "sc_log":    resize_fit(raw_road[2],  target_w=84),    # 青苔空心朽木
        "sc_tuft_0": resize_fit(strip_white_clean(im_road.crop((rxcuts[0], rycuts[1], rxcuts[1], rycuts[2])), aggressive_holes=True), target_w=34),    # 三叶草簇
        "sc_tuft_1": resize_fit(raw_road[4],  target_h=36),    # 野花草簇
        "sc_tuft_2": resize_fit(raw_road[5],  target_w=36),    # 苔藓小卵石地贴
    }

    for name, img in outputs.items():
        out_p = ASSETS / f"{name}.png"
        img.save(out_p, optimize=True)
        print(f"  {name:12s} -> {img.size[0]:3d}x{img.size[1]:3d}  ({out_p.stat().st_size // 1024} KB)")

    build_forest_tiles(raw_trees[0], raw_trees[1])
    print("  sc_gr_tree_0..5 -> 6 张 128x128 密林围墙砖已同步更新")
    build_road_surface()


def build_road_surface():
    """生成 100% 无石子、无斑点、零密恐的柔和手绘水粉夯土路面贴图 sc_road_paint.png (256x256 无缝)。"""
    rnd = random.Random(20261207)
    # 用大尺度周期性笔触做温润平缓的暖沙黄厚涂肌理（绝不画任何小圆石、碎点或孔洞）
    low_a = Image.new("RGB", (64, 64))
    low_b = Image.new("RGB", (64, 64))
    pa, pb = low_a.load(), low_b.load()
    base = (198, 162, 112)
    for y in range(64):
        for x in range(64):
            d1 = rnd.randint(-14, 14)
            pa[x, y] = (base[0] + d1, base[1] + int(d1 * 0.82), base[2] + int(d1 * 0.58))
            d2 = rnd.randint(-9, 9)
            pb[x, y] = (base[0] + d2, base[1] + int(d2 * 0.80), base[2] + int(d2 * 0.55))

    def tile_blur(small_im, rx, ry):
        up = small_im.resize((256, 256), Image.BICUBIC)
        t3 = Image.new("RGB", (768, 768))
        for ty in range(3):
            for tx in range(3):
                t3.paste(up, (tx * 256, ty * 256))
        # 先横向轻微拉长模拟平刷笔触，再柔和融合
        b1 = t3.resize((384, 768), Image.BICUBIC).resize((768, 768), Image.BICUBIC)
        b1 = b1.filter(ImageFilter.GaussianBlur(rx))
        t3_soft = t3.filter(ImageFilter.GaussianBlur(ry))
        return Image.blend(b1, t3_soft, 0.5).crop((256, 256, 512, 512))

    layer1 = tile_blur(low_a, 16, 22)
    layer2 = tile_blur(low_b, 8, 11)
    seamless = Image.blend(layer1, layer2, 0.35)

    dst = ASSETS / "sc_road_paint.png"
    seamless.save(dst, optimize=True)
    print(f"  sc_road_paint -> 256x256 纯净无石子手绘夯土贴图 ({dst.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
