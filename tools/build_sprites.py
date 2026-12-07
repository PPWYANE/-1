# -*- coding: utf-8 -*-
"""素材构建脚本（R18 重写）：直接吃「逐帧拆分图」，不再自己切帧。

为什么要改
----------
R17 及以前是从整张帧图集上**等分切格子**取帧，格子边界会把跨界的裙摆切掉
（用户实测：主角侧面奔跑时裙摆少一块），而且相邻帧的鞋尖会漏进来。
R18 起用户已把每帧单独抠好（原图集尺寸不变、只保留本帧的不透明区域），
所以这里不再切帧，改为「按主连通块定位 → 统一缩放 → 帧中心对齐」。

输入
----
    素材/主角素材/拆分/侧面 (1)..(6).png     主角侧面（背面不重新生成，沿用 game/assets）
    素材/主角素材/1.png                      主角待机
    素材/怪物素材/史莱姆拆分/1..6.png         基础怪
    素材/怪物素材/猫娘拆分/1..6.png           第二档怪
    素材/怪物素材/小恶魔.gif                  第三档怪（9 帧 GIF，背景是棋盘格，需抠）

输出
----
    game/assets/hero_side_0..5.png    128×128 透明，脚底对齐
    game/assets/hero_idle.png
    game/assets/enemy_{slime,catgirl}_0..5.png
    game/assets/enemy_devil_0..8.png

约定
----
- **水平按「帧中心」对齐**，不是按角色 bbox 居中：否则裙摆/腿的摆动会被抵消，动画变成原地抖。
- **垂直用 6 帧共用的窗口 + 脚底对齐**：抬脚的帧自然悬空，不会因为逐帧 bbox 而被压回地面。
- 主角侧面用固定缩放，与**未重新生成**的 hero_back_* 保持同一比例，换方向时不会忽大忽小。
"""
import os
import re
import sys
from collections import deque

from PIL import Image, ImageDraw

ROOT = r"E:\workbuddy"
OUT = os.path.join(ROOT, "game", "assets")

OUT_SIZE = 128
CONTENT_RATIO = 0.94        # 内容占画布高度的比例
FILL = (0, 0, 0, 0)

# 主角侧面固定缩放 = 128*0.94/1120。1120 是背面图集的内容高度，
# 背面本轮不重新生成，所以这个数字必须锁死，否则侧面/背面大小不一致。
HERO_FIXED_SCALE = OUT_SIZE * 0.94 / 1120.0

# 逐帧拆分素材：key -> 配置
FRAME_SETS = [
    dict(key="hero_side", src=("主角素材", "拆分"), out="hero_side",
         fixed_scale=HERO_FIXED_SCALE, align_head=True),
    dict(key="slime", src=("怪物素材", "史莱姆拆分"), out="enemy_slime",
         align_head=True),
    dict(key="catgirl", src=("怪物素材", "猫娘拆分"), out="enemy_catgirl",
         align_head=True,          # 猫娘原图集 6 帧不等宽，必须按头胸重心对齐消除 22px 循环瞬移
         kill_white=False,         # 用户明确要求别动猫娘的白色（白脚掌曾被误挖）
         kill_flat_shadow=False),  # 脚底投影**保留**：用户认定它是立体感的一部分
]
IDLE_SRC = ("主角素材", "1.png")
SHEET_SETS = [
    # 新版重绘高动态紫发小恶魔 6 帧奔跑循环（朝右，白底精抠去白边）
    dict(key="devil", src=("怪物素材", "小恶魔重绘6帧.jpg"), out="enemy_devil", cols=6),
    # 新版重绘大头 Q 版蜘蛛娘（跳过原第 2 帧无意义抬手下蹲，保留 5 帧流畅步态）
    dict(key="spider", src=("怪物素材", "蜘蛛娘Q版6帧.jpg"), out="enemy_spider", cols=6,
         skip_cols={1}, leg_holes_only=True, head_ratio=0.45),
]
GIF_SETS = [
    # 龙娘（蓝=精英怪、红=Boss）：开启 align_head=0.34（仅取头部+双角重心，完全不受背后大幅度拍翅与摆尾拉扯，
    # 彻底消除跑动时的左右晃动以及转身时的水平跳变，达到与猫娘同款的丝滑重心锁定！）
    dict(key="dragon_blue", src=("怪物素材", "蓝龙娘.gif"), out="enemy_dragon_blue",
         frames=(9, 29), bg="flat", bg_tol=14, kill_ground_line=True, align_head=0.34, protect_torso_holes=True),
    dict(key="dragon_red", src=("怪物素材", "红龙娘.gif"), out="enemy_dragon_red",
         frames=(13, 28), bg="flat", bg_tol=14, kill_ground_line=True, align_head=0.34, protect_torso_holes=True),
]

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


# ---------------------------------------------------------------- 基础工具
def natural_key(path):
    """让 '侧面 (2).png' 排在 '侧面 (10).png' 前面。"""
    name = os.path.basename(path)
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", name)]


def list_frames(dirpath):
    files = [os.path.join(dirpath, f) for f in os.listdir(dirpath)
             if f.lower().endswith((".png", ".webp", ".bmp", ".jpg"))]
    files.sort(key=natural_key)
    return files


def main_span(alpha, axis, rel=0.08, gap=24):
    """在指定轴上找「主段」，用于排除相邻帧漏进来的碎屑。

    做法：把 alpha 图压成 1 像素宽/高（PIL 的 BOX 重采样是 C 实现，400 万像素也很快），
    得到每列/每行的平均不透明度剖面；碎屑所在的列均值极低，角色所在的列高得多。
    取累计值最大的连续段（允许 gap 个像素的空隙），再在该段内精修。
    """
    W, H = alpha.size
    if axis == "x":
        prof = list(alpha.resize((W, 1), Image.BOX).tobytes())
    else:
        prof = list(alpha.resize((1, H), Image.BOX).tobytes())
    n = len(prof)
    thr = max(3.0, max(prof) * rel)

    spans, s = [], None
    for i, v in enumerate(prof):
        if v >= thr:
            if s is None:
                s = i
        else:
            if s is not None:
                spans.append([s, i - 1])
                s = None
    if s is not None:
        spans.append([s, n - 1])

    # 合并距离小于 gap 的段（角色身上可能有很细的缝隙）
    merged = []
    for sp in spans:
        if merged and sp[0] - merged[-1][1] - 1 <= gap:
            merged[-1][1] = sp[1]
        else:
            merged.append(sp)
    if not merged:
        return 0, n - 1
    best = max(merged, key=lambda sp: sum(prof[sp[0]:sp[1] + 1]))
    return best[0], best[1]


def frame_bbox(img):
    """去掉跨帧碎屑后的包围盒（PIL 语义：右下为开区间）。"""
    alpha = img.split()[3]
    W, H = img.size
    sx0, sx1 = main_span(alpha, "x")
    sub = alpha.crop((sx0, 0, sx1 + 1, H))
    bb = sub.getbbox()
    if not bb:
        return None
    left, right = sx0 + bb[0], sx0 + bb[2]

    sub = alpha.crop((left, 0, right, H))
    sy0, sy1 = main_span(sub, "y")
    sub2 = sub.crop((0, sy0, sub.width, sy1 + 1))
    bb2 = sub2.getbbox()
    if not bb2:
        return None
    return (left, sy0 + bb2[1], right, sy0 + bb2[3])


def crop_pad(img, box):
    """裁切，超出边界处补透明（PIL 的 crop 超界行为不可靠，这里自己拼）。"""
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    canvas = Image.new("RGBA", (max(1, x1 - x0), max(1, y1 - y0)), FILL)
    W, H = img.size
    sx0, sy0, sx1, sy1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if sx1 > sx0 and sy1 > sy0:
        canvas.paste(img.crop((sx0, sy0, sx1, sy1)), (sx0 - x0, sy0 - y0))
    return canvas


# ---------------------------------------------------------------- 清理
def despeckle(img, min_px=40):
    """去掉抠图残留的小碎块。"""
    w, h = img.size
    px = img.load()
    seen = [[False] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            if seen[y][x] or px[x, y][3] == 0:
                continue
            stack = [(x, y)]
            seen[y][x] = True
            comp = []
            while stack:
                cx, cy = stack.pop()
                comp.append((cx, cy))
                for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                    if 0 <= nx < w and 0 <= ny < h and not seen[ny][nx] and px[nx, ny][3] > 0:
                        seen[ny][nx] = True
                        stack.append((nx, ny))
            if len(comp) < min_px:
                for cx, cy in comp:
                    px[cx, cy] = FILL
    return img


def components(img, eight=True):
    w, h = img.size
    px = img.load()
    seen = bytearray(w * h)
    nbr = ((1, 0), (-1, 0), (0, 1), (0, -1))
    if eight:
        nbr += ((1, 1), (1, -1), (-1, 1), (-1, -1))
    res = []
    for y in range(h):
        for x in range(w):
            if seen[y * w + x] or px[x, y][3] == 0:
                continue
            st = [(x, y)]
            seen[y * w + x] = 1
            comp = []
            while st:
                cx, cy = st.pop()
                comp.append((cx, cy))
                for dx, dy in nbr:
                    nx, ny = cx + dx, cy + dy
                    if 0 <= nx < w and 0 <= ny < h and not seen[ny * w + nx] and px[nx, ny][3] > 0:
                        seen[ny * w + nx] = 1
                        st.append((nx, ny))
            res.append(comp)
    return res


def kill_small_blocks(img, keep_ratio=0.02):
    """按主体面积比例清孤立块（绝对像素阈值换体型就失效）。"""
    comps = components(img)
    if not comps:
        return 0
    biggest = max(len(c) for c in comps)
    px = img.load()
    removed = 0
    for c in comps:
        if len(c) < biggest * keep_ratio:
            for cx, cy in c:
                px[cx, cy] = FILL
            removed += len(c)
    return removed


def kill_flat_shadow(img, chroma_max=32, dark_min=95, light_max=235, bottom_ratio=0.72):
    """删掉贴着轮廓外侧的「中性灰投影」（边界泛洪法）。

    为什么不用形状判据：投影常被角色的腿切成好几块，实测按"扁长"过滤时
    6 帧里有 3 帧删不干净（剩下半块灰斑）。改成从轮廓外侧泛洪更彻底：
    投影的外侧一定挨着透明区；而角色自身的白脚掌是纯白（> light_max），
    泛洪碰到就停，不会吃进角色。
    只处理画面下部，避免碰到裙摆之类的大面积浅灰。
    """
    w, h = img.size
    px = img.load()
    y_min = int(h * bottom_ratio)

    def is_grey(x, y):
        if y < y_min:
            return False
        r, g, b, a = px[x, y]
        if a == 0:
            return False
        mx, mn = max(r, g, b), min(r, g, b)
        return mx - mn <= chroma_max and dark_min <= mx <= light_max

    nbr = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))
    seen = bytearray(w * h)
    q = deque()
    for y in range(y_min, h):
        for x in range(w):
            if seen[y * w + x] or not is_grey(x, y):
                continue
            touch = False
            for dx, dy in nbr:
                nx, ny = x + dx, y + dy
                if not (0 <= nx < w and 0 <= ny < h) or px[nx, ny][3] == 0:
                    touch = True
                    break
            if touch:
                seen[y * w + x] = 1
                q.append((x, y))

    removed = 0
    while q:
        cx, cy = q.popleft()
        px[cx, cy] = FILL
        removed += 1
        for dx, dy in nbr:
            nx, ny = cx + dx, cy + dy
            if 0 <= nx < w and 0 <= ny < h and not seen[ny * w + nx] and is_grey(nx, ny):
                seen[ny * w + nx] = 1
                q.append((nx, ny))
    return removed


def kill_enclosed_white(img, pure=245, min_px=20, max_ratio=0.06, foot_ratio=0.18):
    """挖掉被身体围死的纯白背景残留（腿间的白底口袋）。

    四条判据缺一不可，尤其第 4 条——角色自身的白（白袜、白爪套）外沿必挨透明区，
    而围死的背景一个透明邻居都碰不到。缺了它会把猫娘的白脚掌当背景挖掉。
    """
    w, h = img.size
    px = img.load()
    ab = img.split()[3].getbbox()
    if not ab:
        return 0
    body_px = sum(1 for y in range(h) for x in range(w) if px[x, y][3] > 0)
    foot_y = ab[3] - (ab[3] - ab[1]) * foot_ratio

    seen = bytearray(w * h)
    nbr = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))
    removed = 0
    for y in range(h):
        for x in range(w):
            if seen[y * w + x]:
                continue
            r, g, b, a = px[x, y]
            if a == 0 or min(r, g, b) < pure:
                continue
            st = [(x, y)]
            seen[y * w + x] = 1
            comp = []
            touches_bg = False
            while st:
                cx, cy = st.pop()
                comp.append((cx, cy))
                for dx, dy in nbr:
                    nx, ny = cx + dx, cy + dy
                    if not (0 <= nx < w and 0 <= ny < h):
                        touches_bg = True
                        continue
                    if seen[ny * w + nx]:
                        continue
                    r2, g2, b2, a2 = px[nx, ny]
                    if a2 == 0:
                        touches_bg = True
                    elif min(r2, g2, b2) >= pure:
                        seen[ny * w + nx] = 1
                        st.append((nx, ny))
            if touches_bg:
                continue
            if len(comp) < min_px or len(comp) > body_px * max_ratio:
                continue
            if max(p[1] for p in comp) < foot_y:
                continue
            for cx, cy in comp:
                px[cx, cy] = FILL
            removed += len(comp)
    return removed


# ---------------------------------------------------------------- 棋盘格抠图（GIF 用）
def strip_checkerboard(img, grey_max=228, chroma=10):
    """抠掉「画进图里的棋盘格背景」。

    GIF 常见问题：导出时把透明区渲染成了灰白棋盘格（而不是真透明），
    而且调色板里的 transparency 索引还指向别的颜色，等于没有透明。
    实测这张图的棋盘格是四种纯灰：236 / 240 / 244 / 252 —— 阈值必须低到 228 才能全覆盖，
    一开始设 246 时只有 252 那格被判成背景，等于没抠。
    角色白裙虽然也白，但带一点暖色（色度差 13），且被深色描边包着、不与画布边缘连通，
    所以用「低色度 + 高亮度」判定候选背景，再从四边泛洪。
    """
    img = img.convert("RGBA")
    w, h = img.size
    px = img.load()

    def is_bg(p):
        r, g, b = p[0], p[1], p[2]
        if max(r, g, b) - min(r, g, b) > chroma:
            return False
        return max(r, g, b) >= grey_max

    seen = bytearray(w * h)
    q = deque()
    for x in range(w):
        for y in (0, h - 1):
            if is_bg(px[x, y]) and not seen[y * w + x]:
                seen[y * w + x] = 1
                q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            if is_bg(px[x, y]) and not seen[y * w + x]:
                seen[y * w + x] = 1
                q.append((x, y))

    while q:
        cx, cy = q.popleft()
        px[cx, cy] = FILL
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = cx + dx, cy + dy
            if 0 <= nx < w and 0 <= ny < h and not seen[ny * w + nx] and is_bg(px[nx, ny]):
                seen[ny * w + nx] = 1
                q.append((nx, ny))
    return img


def sample_edge_bg(img):
    """取画布四边一圈的中位色当背景色。

    **必须在 strip_flat_bg / strip_checkerboard 之前调用**：那两个函数会把边缘像素
    清成 FILL(0,0,0,0)，事后再采样只会拿到纯黑 —— kill_holes 第一版就是这么踩的坑，
    判据变成"接近黑色"，全部块都被严格纯底占比 0.0% 筛掉，一帧删 0 像素。
    """
    w, h = img.size
    px = img.load()
    samples = []
    for x in range(0, w, 2):
        samples.append(px[x, 0][:3]); samples.append(px[x, h - 1][:3])
    for y in range(0, h, 2):
        samples.append(px[0, y][:3]); samples.append(px[w - 1, y][:3])
    return tuple(sorted(s[i] for s in samples)[len(samples) // 2] for i in range(3))


def strip_flat_bg(img, tol=32):
    """抠掉「单一纯色背景」的 GIF（龙娘这类）。

    为什么不复用 strip_checkerboard：那个函数只认「低色度 + 高亮度」的灰白，
    判据是 max-min <= 10。而龙娘的底是暖白 (254,246,236)，R-B 差 18，
    整张会被当成前景，一个像素都抠不掉。
    这里改成「与画布四边的主色曼哈顿距离 < tol」，仍然从四边泛洪，
    所以角色身上的浅色（白裙、白袜）只要被深色描边包住就安全。
    """
    img = img.convert("RGBA")
    w, h = img.size
    px = img.load()

    # 采样边框一圈取各通道中位数当底色（比取角落更稳，角落偶尔有压缩噪点）
    bg = sample_edge_bg(img)

    def is_bg(p):
        return (abs(p[0] - bg[0]) + abs(p[1] - bg[1]) + abs(p[2] - bg[2])) < tol

    seen = bytearray(w * h)
    q = deque()
    for x in range(w):
        for y in (0, h - 1):
            if is_bg(px[x, y]) and not seen[y * w + x]:
                seen[y * w + x] = 1; q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            if is_bg(px[x, y]) and not seen[y * w + x]:
                seen[y * w + x] = 1; q.append((x, y))
    while q:
        cx, cy = q.popleft()
        px[cx, cy] = FILL
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = cx + dx, cy + dy
            if 0 <= nx < w and 0 <= ny < h and not seen[ny * w + nx] and is_bg(px[nx, ny]):
                seen[ny * w + nx] = 1
                q.append((nx, ny))
    return img


def kill_holes(img, tol=32, bg=None, area_min=150, strict_ratio=0.60, grow=1, grow_tol=120, protect_torso=False):
    """删掉被角色轮廓围住的「背景色空洞」——两腿之间、腋下、裙摆内侧这类地方。

    为什么 strip_flat_bg 管不到：它从画布四边泛洪，只能删**与边缘连通**的背景。
    两腿之间的空隙被腿和身体围成封闭区域，泛洪走不进去，缩图后就是一块米白，
    在深绿草地上就是"两腿间莫名多了一块白布"。

    为什么不能简单地"删掉所有封闭同色块"：角色身上本来就有大量接近底色的浅色
    （白色高光、浅色鳞片花纹），它们同样落在 tol 内。实测（蓝龙娘帧9、红龙娘帧15）
    两者可以靠两件事分开：
      · 面积：真空洞 368~2016，身上花纹 <=299
      · 严格纯底占比（每通道差 <=4）：真空洞 67~88%，花纹 0~25%
    两个条件同时满足才删 —— 单看面积会误删大块花纹，单看颜色会误删小片花纹。

    最后向外扩 grow 圈，只删"浅色"像素（距底色 < grow_tol）：空洞边缘有抗锯齿
    过渡，只删纯色会留一圈米白描边；而角色自己的深色描边距底色很远，保得住。
    """
    w, h = img.size
    px = img.load()

    # 底色必须由调用方在 strip 之前采样后传进来（见 sample_edge_bg 的说明）
    if bg is None:
        bg = (0, 0, 0)

    def near_bg(p, t):
        return p[3] > 0 and (abs(p[0] - bg[0]) + abs(p[1] - bg[1]) + abs(p[2] - bg[2])) < t

    seen = bytearray(w * h)
    ab_all = img.getchannel("A").getbbox() if protect_torso else None
    removed = 0
    for sy in range(h):
        for sx in range(w):
            if seen[sy * w + sx] or not near_bg(px[sx, sy], tol):
                continue
            q = deque([(sx, sy)])
            seen[sy * w + sx] = 1
            cells = []
            edge = False
            while q:
                cx, cy = q.popleft()
                cells.append((cx, cy))
                if cx in (0, w - 1) or cy in (0, h - 1):
                    edge = True
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = cx + dx, cy + dy
                    if 0 <= nx < w and 0 <= ny < h and not seen[ny * w + nx] and near_bg(px[nx, ny], tol):
                        seen[ny * w + nx] = 1
                        q.append((nx, ny))
            if edge or len(cells) < area_min:
                continue
            if protect_torso and ab_all:
                # 保护躯干/胸腹/前臂的浅肤色与白衣：只允许清理腿缝区（底 24%）或背后翅尾区（左侧 56%）
                bx0, by0, bx1, by1 = ab_all
                bh = max(1, by1 - by0)
                bw = max(1, bx1 - bx0)
                min_cy = min(c[1] for c in cells)
                max_cx = max(c[0] for c in cells)
                in_leg_gap = min_cy >= by0 + bh * 0.76
                in_back_wing = max_cx <= bx0 + bw * 0.56 and min_cy >= by0 + bh * 0.45
                if not (in_leg_gap or in_back_wing):
                    continue
            strict = sum(1 for (cx, cy) in cells
                         if max(abs(px[cx, cy][0] - bg[0]),
                                abs(px[cx, cy][1] - bg[1]),
                                abs(px[cx, cy][2] - bg[2])) <= 4)
            if strict < len(cells) * strict_ratio:
                continue

            for (cx, cy) in cells:
                px[cx, cy] = FILL
                removed += 1
            if grow:
                ring = set(cells)
                for _ in range(grow):
                    nxt = set()
                    for (cx, cy) in ring:
                        for dx in (-1, 0, 1):
                            for dy in (-1, 0, 1):
                                nx, ny = cx + dx, cy + dy
                                if 0 <= nx < w and 0 <= ny < h:
                                    nxt.add((nx, ny))
                    ring |= nxt
                for (cx, cy) in ring:
                    if near_bg(px[cx, cy], grow_tol):
                        px[cx, cy] = FILL
    return removed


def kill_ground_line(img, max_val=205, chroma=26, min_run=24, bottom_ratio=0.70,
                     max_thick=10, bg=None, bottom_band=True):
    """删掉 AI 生成素材里那条「脚底水平地面线」。

    龙娘的 GIF 在原画阶段被画了一条水平黑线当"地面"，横穿角色脚下并左右伸出
    到空白区。缩到 128 画布后它还有 80px 宽、2px 厚，游戏里就是角色脚下一根黑杠。

    判据：在画面下部找**低饱和 + 偏暗**的 8 邻域连通块，形状满足
    「宽 >= 内容宽 × min_w_ratio」「高 <= max_thick」「宽/高 >= flat_ratio」
    就整块删掉。也就是"水平细长的灰黑条"。

    为什么最后落到形状判据（前面四版都失败，逐条记下来免得重走）：
      · 只看"很黑"→ 线是黑芯 + 灰色抗锯齿边，删完剩一条更显眼的灰线。
        → 判据放宽到"低饱和 + 偏暗"（max<205, chroma<=26），彩色靴子天然排除。
      · 只看"段长"→ 线被靴子从中间切断，两截各自都短于阈值，一帧擦 0 像素。
        → 改成看整行跨度。
      · 看整行跨度 + 竖直厚度 → 把角色自己的**黑色描边**也删了，
        靴子底部被削平、尾巴缺一块。
        → 加"附近有彩色像素就跳过"来保描边。
      · 加描边保护后 → 靴子正下方那段线紧挨靴子，又被保护住，删不掉。
      · 最终：不看位置、不看邻接，只看**形状**。
        地面线是 105×6 的横条（宽高比 17），靴子的描边是 30×60 的竖条（比 0.5），
        两者形状差异极大，一个判据就能分开，而且天然兼容"线被靴子切断"的情况
        （靴子下方那截是 40×5，宽高比 8，照样命中）。
    """
    w, h = img.size
    px = img.load()
    alpha_bb = img.split()[3].getbbox()
    if not alpha_bb:
        return 0
    content_w = alpha_bb[2] - alpha_bb[0]
    min_run = max(22, int(content_w * 0.09), min_run)
    y_min = int(h * bottom_ratio)
    # 内容最底部这几行无条件清：地面线一定贴着脚底，
    # 被靴子切断的短段（十几像素）够不到 min_run，只能靠"位置"兜底。
    # 代价是脚底最下沿的描边会被一起削掉 1~2px，肉眼看不出来。
    band_y = alpha_bb[3] - 5

    def dark(x, y):
        """判定"可能是这条地面线"的像素：**低饱和 + 偏暗**。

        不能只按"很黑"来判：这条线是黑色芯 + 一圈灰色抗锯齿边，
        只删黑芯会留下一条更显眼的灰线（放大后仍然一眼看见）。
        而靴子、尾巴、翅膀这些是**彩色**的（饱和度高），用 chroma 上限天然排除。
        """
        if not (0 <= x < w and 0 <= y < h):
            return False
        p = px[x, y]
        if p[3] == 0:
            return False
        mx, mn = max(p[0], p[1], p[2]), min(p[0], p[1], p[2])
        return mx < max_val and (mx - mn) <= chroma

    # 第一阶段只读取原始像素。水平连续段和向上连续厚度都先算好，
    # 不能在扫描期间清像素，否则同一行右侧和下一行都会把已清空区域当成断点。
    dark_mask = [bytearray(w) for _ in range(h)]
    run_lengths = [[0] * w for _ in range(h)]
    thickness = [[0] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            if dark(x, y):
                dark_mask[y][x] = 1
    for y in range(y_min, h):
        x = 0
        while x < w:
            if not dark(x, y):
                x += 1
                continue
            start = x
            while x < w and dark(x, y):
                x += 1
            run_len = x - start
            for cx in range(start, x):
                run_lengths[y][cx] = run_len

    for x in range(w):
        run = 0
        for y in range(h):
            if dark_mask[y][x]:
                run += 1
                thickness[y][x] = run
            else:
                run = 0

    to_clear = set()
    for y in range(y_min, h):
        for x in range(w):
            if not dark_mask[y][x]:
                continue
            in_band = bottom_band and y >= band_y
            if (run_lengths[y][x] >= min_run or in_band) and thickness[y][x] <= max_thick:
                to_clear.add((x, y))

    # 第二阶段统一清除，所有判定已经完成，不受写入顺序影响。
    removed = 0
    for x, y in to_clear:
        if px[x, y][3] > 0:
            px[x, y] = FILL
            removed += 1

    # 地面线和暖白底之间常有 1~2px 浅灰/米白抗锯齿边。只清理紧邻
    # to_clear 的两圈，并用暖白距离或低色度浅灰兜底，不动蓝/红靴子。
    ring = set(to_clear)
    for _ in range(2):
        expanded = set()
        for cx, cy in ring:
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    nx, ny = cx + dx, cy + dy
                    if 0 <= nx < w and 0 <= ny < h:
                        expanded.add((nx, ny))
        ring |= expanded

    for x, y in ring:
        p = px[x, y]
        if p[3] == 0:
            continue
        mx, mn = max(p[0], p[1], p[2]), min(p[0], p[1], p[2])
        near_bg = bg is not None and (
            abs(p[0] - bg[0]) + abs(p[1] - bg[1]) + abs(p[2] - bg[2]) < 72)
        pale_edge = mx - mn <= 28 and mx >= 180
        if near_bg or pale_edge:
            px[x, y] = FILL
            removed += 1

    # 最后清掉内容最底部仍未连到主体的 1~3px 暖白碎点。
    bottom_start = max(y_min, alpha_bb[3] - 4)
    seen = bytearray(w * h)
    for y in range(bottom_start, h):
        for x in range(w):
            if seen[y * w + x]:
                continue
            p = px[x, y]
            if p[3] == 0:
                continue
            mx, mn = max(p[0], p[1], p[2]), min(p[0], p[1], p[2])
            near_bg = bg is not None and (
                abs(p[0] - bg[0]) + abs(p[1] - bg[1]) + abs(p[2] - bg[2]) < 72)
            if not (near_bg or (mx - mn <= 28 and mx >= 180)):
                continue
            stack = [(x, y)]
            seen[y * w + x] = 1
            cells = []
            while stack:
                cx, cy = stack.pop()
                cells.append((cx, cy))
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        nx, ny = cx + dx, cy + dy
                        if not (0 <= nx < w and bottom_start <= ny < h):
                            continue
                        if seen[ny * w + nx]:
                            continue
                        q = px[nx, ny]
                        if q[3] == 0:
                            continue
                        qmx, qmn = max(q[0], q[1], q[2]), min(q[0], q[1], q[2])
                        q_near_bg = bg is not None and (
                            abs(q[0] - bg[0]) + abs(q[1] - bg[1]) + abs(q[2] - bg[2]) < 72)
                        if q_near_bg or (qmx - qmn <= 28 and qmx >= 180):
                            seen[ny * w + nx] = 1
                            stack.append((nx, ny))
            if len(cells) <= 3:
                for cx, cy in cells:
                    px[cx, cy] = FILL
                    removed += 1
    return removed


def kill_baked_oval_shadow(img, bottom_ratio=0.86, max_val=190, chroma=22,
                           min_run=16, max_thick=26):
    """删除原画自带的纯黑椭圆底影，同时保留彩色靴子。"""
    w, h = img.size
    px = img.load()
    alpha_bb = img.split()[3].getbbox()
    if not alpha_bb:
        return 0
    y_min = int(h * bottom_ratio)
    if y_min >= h:
        return 0
    # 内容最底 4 行用位置兜底，避免椭圆两端被靴子切断后短段漏删。
    bottom_start = max(y_min, alpha_bb[3] - 4)

    def is_neutral_dark(x, y):
        if not (y_min <= y < h):
            return False
        p = px[x, y]
        if p[3] == 0:
            return False
        mx, mn = max(p[0], p[1], p[2]), min(p[0], p[1], p[2])
        return mx <= max_val and mx - mn <= chroma

    # 与地面线相同，扫描阶段只读原始 px，先收集完整候选集合。
    neutral = [bytearray(w) for _ in range(h)]
    run_lengths = [[0] * w for _ in range(h)]
    thickness = [[0] * w for _ in range(h)]
    for y in range(y_min, h):
        x = 0
        while x < w:
            if not is_neutral_dark(x, y):
                x += 1
                continue
            start = x
            while x < w and is_neutral_dark(x, y):
                neutral[y][x] = 1
                x += 1
            run_len = x - start
            for cx in range(start, x):
                run_lengths[y][cx] = run_len

    for x in range(w):
        run = 0
        for y in range(h):
            if neutral[y][x]:
                run += 1
                thickness[y][x] = run
            else:
                run = 0

    to_clear = set()
    for y in range(y_min, h):
        for x in range(w):
            if not neutral[y][x]:
                continue
            if ((run_lengths[y][x] >= min_run or y >= bottom_start)
                    and thickness[y][x] <= max_thick):
                to_clear.add((x, y))

    removed = 0
    for x, y in to_clear:
        if px[x, y][3] > 0:
            px[x, y] = FILL
            removed += 1

    # 清理椭圆外圈的 1~2px 灰边；低色度条件不会碰到蓝/红靴身。
    ring = set(to_clear)
    for _ in range(2):
        expanded = set()
        for cx, cy in ring:
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    nx, ny = cx + dx, cy + dy
                    if 0 <= nx < w and y_min <= ny < h:
                        expanded.add((nx, ny))
        ring |= expanded
    for x, y in ring:
        p = px[x, y]
        if p[3] == 0:
            continue
        if max(p[0], p[1], p[2]) - min(p[0], p[1], p[2]) <= 24:
            px[x, y] = FILL
            removed += 1
    return removed


# ---------------------------------------------------------------- 主构建
def build_frame_set(cfg):
    key, out = cfg["key"], cfg["out"]
    dirpath = os.path.join(ROOT, "素材", *cfg["src"])
    if not os.path.isdir(dirpath):
        print("  [跳过] 找不到目录", dirpath)
        return False
    files = list_frames(dirpath)
    if not files:
        print("  [跳过] 目录里没有图片", dirpath)
        return False

    frames = [Image.open(f).convert("RGBA") for f in files]
    W = frames[0].size[0]
    n = len(frames)

    boxes = []
    for i, f in enumerate(frames):
        bb = frame_bbox(f)
        if not bb:
            print("  [错误] 第 %d 帧全透明" % (i + 1))
            return False
        boxes.append(bb)

    # 统一垂直窗口（脚底对齐的基础）
    y0 = min(b[1] for b in boxes)
    y1 = max(b[3] for b in boxes)
    win_h = y1 - y0

    # 帧中心：若原图集不等宽或两侧留白不对称（如猫娘、主角侧跑帧0），按头胸（上部 55%）alpha 重心对齐，
    # 彻底消除播完一轮弹回起点的"短格瞬移"，同时保留下半身迈腿与尾巴摆动。
    if cfg.get("align_head"):
        centers = []
        y_head_end = y0 + int(win_h * 0.55)
        for f, b in zip(frames, boxes):
            sub_a = f.getchannel("A").crop((b[0], y0, b[2], min(f.height, y_head_end)))
            apx = sub_a.load()
            sw, sh = sub_a.size
            wsum = 0
            xsum = 0
            for yy in range(sh):
                for xx in range(sw):
                    al = apx[xx, yy]
                    if al > 60:
                        wsum += al
                        xsum += (b[0] + xx) * al
            centers.append((xsum / wsum) if wsum > 0 else (b[0] + b[2]) * 0.5)
    else:
        centers = [W * (i + 0.5) / n for i in range(n)]
    max_dist = 0
    for c, b in zip(centers, boxes):
        max_dist = max(max_dist, abs(b[0] - c), abs(b[2] - c))
    crop_w = int(round(max_dist * 2)) + 8    # 两侧各留 4px

    fixed = cfg.get("fixed_scale")
    scale = fixed if fixed else (OUT_SIZE * CONTENT_RATIO) / win_h
    if win_h * scale > OUT_SIZE * 0.99:      # 兜底：任何情况下不许超出画布
        scale = (OUT_SIZE * CONTENT_RATIO) / win_h

    print("  %s: %d 帧  W=%d  窗口 y=[%d,%d] h=%d  裁切宽=%d  scale=%.5f%s"
          % (key, n, W, y0, y1, win_h, crop_w, scale, "（锁死，与背面一致）" if fixed else ""))

    for i, (f, c) in enumerate(zip(frames, centers)):
        box = (c - crop_w / 2, y0, c + crop_w / 2, y1)
        cell = crop_pad(f, box)
        nw = max(1, round(cell.width * scale))
        nh = max(1, round(cell.height * scale))
        cell = cell.resize((nw, nh), Image.LANCZOS)

        canvas = Image.new("RGBA", (OUT_SIZE, OUT_SIZE), FILL)
        # 水平居中 = 帧中心对齐；垂直底部对齐 = 脚底对齐
        canvas.paste(cell, ((OUT_SIZE - nw) // 2, OUT_SIZE - nh - 1), cell)

        despeckle(canvas)
        grey = kill_flat_shadow(canvas) if cfg.get("kill_flat_shadow") else 0
        white = kill_enclosed_white(canvas) if cfg.get("kill_white", True) else 0
        small = kill_small_blocks(canvas, keep_ratio=0.02)
        canvas.save(os.path.join(OUT, "%s_%d.png" % (out, i)))
        if grey or white or small:
            print("    帧%d: 剔灰投影 %dpx / 挖白底 %dpx / 清碎块 %dpx" % (i, grey, white, small))
    return True


def build_gif_set(cfg):
    key, out = cfg["key"], cfg["out"]
    path = os.path.join(ROOT, "素材", *cfg["src"])
    if not os.path.exists(path):
        print("  [跳过] 找不到", path)
        return False

    gif = Image.open(path)
    total = getattr(gif, "n_frames", 1)
    rng = cfg.get("frames")
    if rng:
        lo, hi = rng
        idxs = list(range(lo, min(hi + 1, total)))
        if len(idxs) < 2:
            print("  [错误] %s 帧区间 %s 无效（共 %d 帧）" % (key, rng, total))
            return False
    else:
        idxs = list(range(total))
    frames = []
    bg = cfg.get("bg", "checker")
    tol = cfg.get("bg_tol", 32)
    line_hits = 0
    hole_hits = 0
    oval_hits = 0
    scaled_line_hits = 0
    for i in idxs:
        gif.seek(i)
        f = gif.copy()
        # 底色在 strip 之前采样：strip 会把边框清成透明黑，事后再采只会拿到 (0,0,0)
        f_bg = sample_edge_bg(f) if bg == "flat" else None
        f = strip_flat_bg(f, tol) if bg == "flat" else strip_checkerboard(f)
        if cfg.get("kill_oval_shadow"):
            oval_hits += kill_baked_oval_shadow(f)
        if cfg.get("kill_ground_line"):
            line_hits += kill_ground_line(f, bg=f_bg)
        # 放在最后：先擦掉脚底那条横线，腿间的封闭空隙才会完整暴露成"封闭块"
        # （线本身是深色，不会挡泛洪；但先删线能避免空隙被线切成两块、各自都不够面积）
        if bg == "flat":
            hole_hits += kill_holes(f, tol, bg=f_bg, protect_torso=cfg.get("protect_torso_holes", False))
        frames.append(f)
    n = len(frames)
    if cfg.get("kill_ground_line"):
        print("    脚底横线共擦除 %d 像素（%d 帧）" % (line_hits, n))
    if cfg.get("kill_oval_shadow"):
        print("    原画椭圆底影共擦除 %d 像素（%d 帧）" % (oval_hits, n))
    if bg == "flat":
        print("    封闭背景空洞共删除 %d 像素（%d 帧，平均 %.0f）"
              % (hole_hits, n, hole_hits / float(n)))

    boxes = []
    for f in frames:
        despeckle(f, min_px=30)
        big = kill_small_blocks(f, keep_ratio=0.02)
        bb = frame_bbox(f)
        if not bb:
            print("  [错误] %s 某帧抠完是空的" % key)
            return False
        boxes.append(bb)

    y0 = min(b[1] for b in boxes)
    y1 = max(b[3] for b in boxes)
    win_h = y1 - y0

    head_ratio = cfg.get("align_head")
    if head_ratio:
        hr = float(head_ratio) if isinstance(head_ratio, (int, float)) and not isinstance(head_ratio, bool) else 0.50
        centers = []
        y_head_end = y0 + int(win_h * hr)
        for f, bb in zip(frames, boxes):
            sub_a = f.getchannel("A").crop((bb[0], y0, bb[2], min(f.height, y_head_end)))
            apx = sub_a.load()
            uw, uh = sub_a.size
            wsum, xsum = 0, 0
            for yy in range(uh):
                for xx in range(uw):
                    al = apx[xx, yy]
                    if al > 60:
                        wsum += al
                        xsum += (bb[0] + xx) * al
            centers.append((xsum / wsum) if wsum > 0 else (bb[0] + bb[2]) * 0.5)
        max_dist = max(max(abs(bb[0] - c), abs(bb[2] - c)) for c, bb in zip(centers, boxes))
        win_w = int(round(max_dist * 2)) + 8
    else:
        x0 = min(b[0] for b in boxes)
        x1 = max(b[2] for b in boxes)
        win_w = x1 - x0
        centers = [(x0 + x1) * 0.5] * n

    scale = (OUT_SIZE * CONTENT_RATIO) / win_h
    if win_w * scale > OUT_SIZE * 0.98:
        scale = (OUT_SIZE * CONTENT_RATIO) / win_w
    print("  %s: %d 帧%s  h=%d  crop_w=%d  scale=%.5f%s"
          % (key, n, ("（原 GIF 第 %d~%d 帧）" % (idxs[0], idxs[-1])) if rng else "（来自 GIF）",
             win_h, win_w, scale, "（头部重心锁定）" if head_ratio else ""))

    for i, (f, c) in enumerate(zip(frames, centers)):
        cell = crop_pad(f, (c - win_w / 2, y0, c + win_w / 2, y1))
        nw = max(1, round(cell.width * scale))
        nh = max(1, round(cell.height * scale))
        cell = cell.resize((nw, nh), Image.LANCZOS)
        canvas = Image.new("RGBA", (OUT_SIZE, OUT_SIZE), FILL)
        canvas.paste(cell, ((OUT_SIZE - nw) // 2, OUT_SIZE - nh - 1), cell)
        # 龙娘缩到 128px 时，透明黑背景会与脚底边缘重新混出 1~2px 暗边。
        # 最终画布只按宽横段判据清一次，不再按底 5 行兜底，避免削掉靴底。
        if cfg.get("kill_ground_line"):
            scaled_line_hits += kill_ground_line(canvas, bg=f_bg, bottom_band=False)
        despeckle(canvas)
        canvas.save(os.path.join(OUT, "%s_%d.png" % (out, i)))
    if cfg.get("kill_ground_line"):
        print("    缩放后脚底残边共擦除 %d 像素（%d 帧）" % (scaled_line_hits, n))
    return True


def build_idle():
    path = os.path.join(ROOT, "素材", *IDLE_SRC)
    if not os.path.exists(path):
        print("  [跳过] 找不到待机图", path)
        return
    idle = Image.open(path).convert("RGBA")
    bb = idle.split()[3].getbbox()
    if bb:
        idle = idle.crop(bb)
    # 待机是独立小立绘（96×96 一类），不跟跑步帧共用缩放——它没有"和背面一致"的问题
    s = (OUT_SIZE * CONTENT_RATIO) / idle.height
    idle = idle.resize((max(1, round(idle.width * s)), max(1, round(idle.height * s))), Image.LANCZOS)
    canvas = Image.new("RGBA", (OUT_SIZE, OUT_SIZE), FILL)
    canvas.paste(idle, ((OUT_SIZE - idle.width) // 2, OUT_SIZE - idle.height - 1), idle)
    canvas.save(os.path.join(OUT, "hero_idle.png"))
    print("  hero_idle: %dx%d" % (idle.width, idle.height))


def build_sheet_set(cfg):
    """处理白底横向多帧手绘条图（如新版小恶魔 6 帧奔跑）：自动寻谷切分 + 反预乘无白边精抠 + 头胸重心对齐。"""
    key, out, cols = cfg["key"], cfg["out"], cfg["cols"]
    path = os.path.join(ROOT, "素材", *cfg["src"])
    if not os.path.exists(path):
        print("  [跳过] 找不到", path)
        return False

    sheet = Image.open(path).convert("RGB")
    sw, sh = sheet.size
    spx = sheet.load()
    # 沿 x 轴统计非白像素密度，找 cols-1 条最干净的纵向分割谷
    col_counts = []
    for x in range(sw):
        c = 0
        for y in range(0, sh, 2):
            r, g, b = spx[x, y]
            if min(r, g, b) < 238 or (max(r, g, b) - min(r, g, b)) > 14:
                c += 1
        col_counts.append(c)

    cuts = [0]
    for k in range(1, cols):
        guess = int(sw * k / cols)
        win = int(sw * 0.08)
        lo, hi = max(1, guess - win), min(sw - 2, guess + win)
        best = min(range(lo, hi + 1), key=lambda idx: (col_counts[idx], abs(idx - guess)))
        cuts.append(best)
    cuts.append(sw)

    skip_cols = set(cfg.get("skip_cols") or ())
    frames = []
    for i in range(cols):
        if i in skip_cols:
            continue
        cell = sheet.crop((cuts[i], 0, cuts[i + 1], sh)).convert("RGBA")
        cw, ch = cell.size
        px = cell.load()
        # 1) 四边白底泛洪
        seen = bytearray(cw * ch)
        q = deque()
        for x in range(cw):
            for y in (0, ch - 1):
                r, g, b, _ = px[x, y]
                if min(r, g, b) >= 234 and (max(r, g, b) - min(r, g, b)) <= 18 and not seen[y * cw + x]:
                    seen[y * cw + x] = 1
                    q.append((x, y))
        for y in range(ch):
            for x in (0, cw - 1):
                r, g, b, _ = px[x, y]
                if min(r, g, b) >= 234 and (max(r, g, b) - min(r, g, b)) <= 18 and not seen[y * cw + x]:
                    seen[y * cw + x] = 1
                    q.append((x, y))
        while q:
            cx, cy = q.popleft()
            px[cx, cy] = FILL
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = cx + dx, cy + dy
                if 0 <= nx < cw and 0 <= ny < ch and not seen[ny * cw + nx]:
                    rn, gn, bn, an = px[nx, ny]
                    if an > 0 and min(rn, gn, bn) >= 234 and (max(rn, gn, bn) - min(rn, gn, bn)) <= 18:
                        seen[ny * cw + nx] = 1
                        q.append((nx, ny))
        # 2) 封闭纯白背景空洞：对白衣角色（leg_holes_only=True，如白露肩衣蜘蛛娘），仅清理蜘蛛腿部区间 (>=0.64) 的纯白背景洞，100% 保护白色上衣与腹部高光点
        seen2 = bytearray(cw * ch)
        bb_tmp = cell.getchannel("A").getbbox()
        bh_tmp = (bb_tmp[3] - bb_tmp[1]) if bb_tmp else ch
        by0_tmp = bb_tmp[1] if bb_tmp else 0
        eye_protect_y = by0_tmp + int(bh_tmp * 0.48)
        leg_zone_y = by0_tmp + int(bh_tmp * 0.64)
        leg_only = bool(cfg.get("leg_holes_only"))
        for sy in range(ch):
            for sx in range(cw):
                if seen2[sy * cw + sx]:
                    continue
                r, g, b, a = px[sx, sy]
                if a == 0 or min(r, g, b) < 236 or (max(r, g, b) - min(r, g, b)) > 14:
                    continue
                dq = deque([(sx, sy)])
                seen2[sy * cw + sx] = 1
                comp = []
                strict = 0
                while dq:
                    cx, cy = dq.popleft()
                    comp.append((cx, cy))
                    rc, gc, bc, _ = px[cx, cy]
                    if min(rc, gc, bc) >= 248 and (max(rc, gc, bc) - min(rc, gc, bc)) <= 6:
                        strict += 1
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        nx, ny = cx + dx, cy + dy
                        if 0 <= nx < cw and 0 <= ny < ch and not seen2[ny * cw + nx]:
                            rn, gn, bn, an = px[nx, ny]
                            if an > 0 and min(rn, gn, bn) >= 228 and (max(rn, gn, bn) - min(rn, gn, bn)) <= 16:
                                seen2[ny * cw + nx] = 1
                                dq.append((nx, ny))
                min_cy = min(p[1] for p in comp)
                if leg_only:
                    if min_cy >= leg_zone_y and len(comp) >= 6 and strict >= len(comp) * 0.50:
                        for cx, cy in comp:
                            px[cx, cy] = FILL
                else:
                    is_eye_zone = min_cy < eye_protect_y and len(comp) < 90
                    if not is_eye_zone and len(comp) >= 8 and strict >= len(comp) * 0.35:
                        for cx, cy in comp:
                            px[cx, cy] = FILL
        # 3) 两遍外轮廓反预乘去白边
        for _ in range(2):
            orig = cell.copy()
            opx = orig.load()
            for y in range(ch):
                for x in range(cw):
                    r, g, b, a = opx[x, y]
                    if a == 0:
                        continue
                    touch = False
                    for dx in (-1, 0, 1):
                        for dy in (-1, 0, 1):
                            nx, ny = x + dx, y + dy
                            if not (0 <= nx < cw and 0 <= ny < ch) or opx[nx, ny][3] == 0:
                                touch = True
                                break
                        if touch:
                            break
                    if not touch:
                        continue
                    mx, mn = max(r, g, b), min(r, g, b)
                    if mn > 92 and (mx - mn) <= 34:
                        cov = max(0.0, min(1.0, (250.0 - mn) / (250.0 - 38.0)))
                        if cov < 0.08:
                            px[x, y] = FILL
                        else:
                            nr = int(max(24, min(255, (r - (1.0 - cov) * 255.0) / cov)))
                            ng = int(max(20, min(255, (g - (1.0 - cov) * 255.0) / cov)))
                            nb = int(max(28, min(255, (b - (1.0 - cov) * 255.0) / cov)))
                            px[x, y] = (nr, ng, nb, int(round(a * cov)))
        despeckle(cell, min_px=24)
        kill_small_blocks(cell, keep_ratio=0.015)
        frames.append(cell)

    boxes = [frame_bbox(f) for f in frames]
    y0 = min(b[1] for b in boxes)
    y1 = max(b[3] for b in boxes)
    win_h = y1 - y0

    # 按头胸重心水平对齐，使奔跑循环既原地稳定又不抵消前后迈步幅度
    centers = []
    hr = cfg.get("head_ratio", 0.55)
    y_head_end = y0 + int(win_h * hr)
    for f, b in zip(frames, boxes):
        sub_a = f.getchannel("A").crop((b[0], y0, b[2], min(f.height, y_head_end)))
        apx = sub_a.load()
        uw, uh = sub_a.size
        wsum, xsum = 0, 0
        for yy in range(uh):
            for xx in range(uw):
                al = apx[xx, yy]
                if al > 60:
                    wsum += al
                    xsum += (b[0] + xx) * al
        centers.append((xsum / wsum) if wsum > 0 else (b[0] + b[2]) * 0.5)

    max_dist = max(max(abs(b[0] - c), abs(b[2] - c)) for c, b in zip(centers, boxes))
    crop_w = int(round(max_dist * 2)) + 8
    scale = (OUT_SIZE * CONTENT_RATIO) / win_h
    if crop_w * scale > OUT_SIZE * 0.98:
        scale = (OUT_SIZE * CONTENT_RATIO) / crop_w

    # 清理旧帧数可能遗留的多余编号（例如旧 devil 有 6..8 共 9 帧，新版为 0..5 共 6 帧）
    n_out = len(frames)
    for fn in os.listdir(OUT):
        if re.match(r"^%s_\d+\.png$" % re.escape(out), fn):
            idx = int(fn.rsplit("_", 1)[1].split(".")[0])
            if idx >= n_out:
                os.remove(os.path.join(OUT, fn))

    print("  %s: %d 帧（来自横排图集） h=%d  crop_w=%d  scale=%.5f" % (key, n_out, win_h, crop_w, scale))
    for i, (f, c) in enumerate(zip(frames, centers)):
        cell = crop_pad(f, (c - crop_w / 2, y0, c + crop_w / 2, y1))
        nw = max(1, round(cell.width * scale))
        nh = max(1, round(cell.height * scale))
        cell = cell.resize((nw, nh), Image.LANCZOS)
        canvas = Image.new("RGBA", (OUT_SIZE, OUT_SIZE), FILL)
        canvas.paste(cell, ((OUT_SIZE - nw) // 2, OUT_SIZE - nh - 1), cell)
        despeckle(canvas, min_px=8)
        canvas.save(os.path.join(OUT, "%s_%d.png" % (out, i)))
    return True


def main():
    os.makedirs(OUT, exist_ok=True)
    print("逐帧拆分素材 →")
    for cfg in FRAME_SETS:
        build_frame_set(cfg)
    print("待机立绘 →")
    build_idle()
    print("横排手绘图集 →")
    for cfg in SHEET_SETS:
        build_sheet_set(cfg)
    print("GIF 素材 →")
    for cfg in GIF_SETS:
        build_gif_set(cfg)

    # 背面本轮不重新生成（用户明确说不改），沿用既有文件
    backs = sorted(f for f in os.listdir(OUT) if f.startswith("hero_back_"))
    print("\n保留不动的背面帧：%d 张（%s）" % (len(backs), ", ".join(backs) if backs else "无"))
    print("DONE")


if __name__ == "__main__":
    main()
