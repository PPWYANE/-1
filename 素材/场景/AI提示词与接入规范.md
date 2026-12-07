# 场景素材：AI 生成提示词与接入规范

> 目标：给《幸存者原型》做场景/地面，风格与现有角色素材统一。
> 现状：背景是纯色 `stage.bg` + 30% 网格线，没有贴图。
> 本文所有结论都经过实测，不是推测。失败案例图见 `试做/`。

---

## 0. 结论先说：不要生成"整张可平铺地面"

我按三条不同提示词生成了三张整图地面贴图，**全部不合格**（详见第 7 节）。

原因是"可平铺的地面纹理"要同时满足三件互相冲突的事：
细节够、对比度低、分布均匀。AI 只能顾一头。

**正确做法是拆成两层**（这也是幸存者类游戏的标准做法）：

| 层 | 谁做 | 内容 |
|---|---|---|
| 底层 | 代码 | 纯色填充（就是现在的 `stage.bg`，不用改） |
| 装饰层 | **AI 画单个元素** + 代码撒点 | 草丛、石子、落叶、骸骨，每个元素一张独立 PNG |

优势：
- 密度、大小、明度**全部由代码控制**，不用跟 AI 反复博弈
- 不会出现平铺重复（每个元素随机旋转/缩放/透明度）
- 没有接缝问题（底层是纯色）
- AI 画"单个物体"比画"无缝纹理"擅长得多，一次就能出可用的
- 你的抠图管线（`tools/build_sprites.py` 的边缘泛洪）直接能复用

`试做/05_元素撒点_游戏内效果.png` 是这条路线在游戏里的实际截图。

---

## 1. 必须先接受的 6 条硬约束

| 约束 | 要求 | 依据 |
|---|---|---|
| **视角** | 正俯视 90°，垂直向下看地面。**不能有地平线、不能有 45° 透视** | 游戏是俯视移动，角色是正面立绘贴在正俯视地面上（Vampire Survivors 那套）。带地平线的图没法当行走地面 |
| **明度** | 地面整体亮度 26~42（0~255）。元素**比地面亮 8~12 级**，不能更多 | 角色是高亮高饱和（史莱姆荧光青、主角白裙）。地面一亮、元素一白，角色就糊了 |
| **饱和度** | 地面低饱和偏灰；元素允许略高但仍属暗部 | 同屏几百个怪 + 子弹 + 经验球，背景一花就分不清 |
| **画法** | 赛璐璐平涂、硬边色块、**粗深色描边**（元素要，地面不要） | 你的角色素材就是"平涂 + 粗描边"。元素带描边才能融进同一套视觉语言 |
| **元素尺寸** | 游戏内绘制 **11~24px**（大簇可到 30px），主体角色 72px | 元素和角色同量级就抢戏。实测 29~64px 时画面像一地雪花 |
| **不要立体物** | 元素本身是"贴地的扁平物"：草丛、石子、落叶、裂纹。**不要树、房子、有高度的石头** | 俯视平面上出现立体物会立刻暴露"这是张插画" |

---

## 2. 提示词 A · 元素（推荐，中文 / 即梦·豆包·可灵）

一次生成 3~4 个不同形态，白底分离排列，抠图后逐个用。

```
{数量}个不同形态的{草丛}，横向排列，彼此之间留大片纯白空隙，
正俯视视角（垂直从上往下看），2D 游戏道具素材，孤立在纯白背景上。

画风：手绘 2D 游戏美术，赛璐璐平涂卡通，纯色块，干净硬边，
深色粗描边（和 Q 版游戏角色同一种描边），暗调低饱和的深绿叶片，
少量略浅的绿色高光。

每个{草丛}由 5 到 9 片叶子从中心向外张开，正俯视看是扁平的放射状。

画面里严格不要别的东西：没有投影、没有地面色块、没有泥土、没有石头、没有花、
没有文字、没有 UI、没有水印、没有边框、没有背景景物。
```

替换表：
- 草原：`{草丛}` / `深绿` / `5~9 片叶子`
- 森林：`苔藓团、落叶堆、裸露细树根` / `蓝绿` 
- 墓地：`枯草茬、碎砾石、骨片` / `暗红褐`

## 3. 提示词 A · 元素（英文 / Midjourney·SD·Flux）

```
Three separate {grass clumps} of different shapes, arranged in a horizontal row with wide pure white gaps between them,
seen from directly above (top-down view), 2D game prop assets, isolated on plain pure white background.

STYLE: hand-painted 2D game art, cel-shaded cartoon, flat matte color blocks, clean hard edges,
thick dark outline of the same kind used on chibi game characters, dark desaturated green.

Each clump is a small cluster of 5 to 9 blades splayed outward from the center, viewed straight down so it reads as a flat rosette.

Strictly nothing else in the frame: no cast shadow, no ground circle, no soil, no rocks, no flowers,
no text, no UI, no watermark, no border, no background scenery.
```

负向词：
```
3d render, isometric, 45 degree angle, horizon, perspective, side view of tall grass,
cast shadow, drop shadow, ground patch, soil, pot, planter, flower, text, watermark, logo, border, frame,
photorealistic, photo, depth of field, bokeh, blur, bright saturated colors, neon
```

---

## 4. 提示词 B · 整张地面贴图（备选，大概率要反复试）

只有在**底层也需要纹理**时才用。用这张的代价是：对比度极难调（见第 7 节）。

```
Top-down 90-degree overhead ground texture, seamless tileable, 2D game background asset
for a top-down survivors game, viewed straight down at a flat ground plane. Square image.

STYLE: hand-painted 2D game art, cel-shaded, flat matte color blocks, clean hard edges from a brush,
no gradient, no airbrush, no noise grain, no 3d render.
PALETTE: one dark desaturated {forest green} ground tone, muted and slightly grey, plus two or three close
neighbouring greens. No bright or saturated color anywhere.
CONTRAST: small details sit only 8 to 12 brightness levels away from the ground tone out of 255.
Clearly visible when looked at, but not competing for attention, no focal point.
DETAIL SIZE AND DENSITY: each detail is about 12 to 18 pixels across in a 1024 pixel image.
Roughly one or two details per 200 by 200 pixel area, scattered unevenly, some areas emptier than others.
EDGE COVERAGE: every part of the frame carries the same amount of detail, including all four edges and corners.
LIGHTING: flat even ambient light, no directional light, no cast shadow, no highlight, no vignette, no depth of field.
EXCLUDE: no characters, no creatures, no animals, no trees, no buildings, no 3D shaded rocks,
no text, no UI, no watermark, no border.
```

**关键**：对比度一定要写成"相差 8~12 级亮度"这种可量的数。
写 `extremely low contrast` / `barely visible` 会被过度执行，直接变纯色（实测踩过，见第 7 节案例 02）。

---

## 5. 出图后必做四步

### 5.1 裁掉水印
即梦/豆包默认在**右下角**打「AI生成」水印。
→ 生成时关掉水印开关；关不掉就取**中心 896×896**（1024 出图），再放大回目标尺寸。
→ 单独生成的元素图也要检查（本次元素图实测无水印，但地面图有）。

### 5.2 抠白（元素图）
用 `tools/build_sprites.py` 里同一套「边缘泛洪」逻辑，不要全局抠白。
元素是深色主体 + 白底，泛洪很安全。

```python
# 核心判据：近白 + 从四边连通
def is_bg(r, g, b, a):
    return a > 0 and min(r, g, b) >= 232
```

### 5.3 压暗（地面图才需要）
AI 出的地面图普遍比要求亮 1.5~2.5 倍（实测 76.6 vs 目标 34）。只依赖 PIL：

```python
from PIL import Image
im = Image.open(src).convert("RGB")
h = im.convert("L").histogram()
mean = sum(i * c for i, c in enumerate(h)) / sum(h)
k = min(1.0, 34 / mean)          # 只压不提
if k < 1.0:
    im = im.point(lambda v: int(v * k))
```

元素图**不要**用这段压暗——元素需要在深色地面上能被看见。元素压暗靠绘制时的 `globalAlpha`。

### 5.4 消接缝（地面图才需要）
AI 说 seamless 是假的。最省事且必成功的做法是**镜像 2×2**：

```python
W, H = im.size
out = Image.new("RGB", (W * 2, H * 2))
out.paste(im, (0, 0))
out.paste(im.transpose(Image.FLIP_LEFT_RIGHT), (W, 0))
out.paste(im.transpose(Image.FLIP_TOP_BOTTOM), (0, H))
out.paste(im.transpose(Image.ROTATE_180), (W, H))
```
实测：接缝处相邻列像素差 **0.00**，图内平均相邻列差 0.24 → 完全无接缝。
代价是对称感，但 1792 的 tile 在 1280 视口里铺不满一个周期，日常看不到重复。

---

## 6. 撒点参数（实测可用区间）

| 参数 | 可用值 | 说明 |
|---|---|---|
| 密度 | 每 **34000 px²** 一个（2800×1900 地图约 **157 个**） | 实测每 9000 px²（591 个）时像一地雪花 |
| 尺寸 | 普通 **11~23px**，大簇 **22~32px** | 64px 原图 × 缩放系数 0.16~0.36 |
| 大簇比例 | **12%** | 纯等大显得机械 |
| 透明度 | 普通 **0.18~0.34**，大簇 **0.30~0.48** | 元素本身是亮绿，不压会太跳 |
| 旋转 | 0~2π 随机 | 必须随机，否则能看出同一张图 |
| 位置 | 固定伪随机种子 | 保证每次进图位置一致，避免"地图在动"的错觉 |

---

## 7. 实测记录：三次整图路线为什么全废

| 案例 | 提示词取向 | 实测数据 | 结果 |
|---|---|---|---|
| `01_地面贴图_过亮过花` | 常规写好"暗色草地 + 低对比" | 平均亮度 **76.6**（目标 34，超 2.25 倍），压暗后对比度 sd 3.1 | 铺进游戏像**霉斑**：草丛块约 40px 太大、明暗差太大、分布太规律 |
| `02_地面贴图_过糊纯色` | 加压 `extremely low contrast`、`barely visible` | 原图亮度 **29.3**，中心区 sd **0.6** | 走到反方向：**几乎纯色**，细节全部消失，"画了等于没画" |
| `03_地面贴图_过密碎点` | 改成量化 `8~12 级亮度差`、`12~18px`、`每 200×200 一个` | 亮度 72→压到 33.5，sd 2.1 | 细节**太碎太密**，像一层**噪点/星尘**，AI 忽略了"每 200×200 一个"的密度要求 |

三次都不行，所以才有第 0 节的结论：**换成元素路线**。

元素路线一次成型：白底干净、无水印、3 个连通块（270×255 / 257×247 / 266×239）、
俯视放射状、粗描边与角色风格一致 → 抠白 976123px → 缩放 64px 入库 → 撒点后当场可用。

---

## 8. 验收清单

1. 画面**没有地平线**，四条边细节密度一致（整图路线）
2. 没有人物/怪物/动物/树/房子
3. 没有水印、签名、边框
4. 地面平均亮度 26~42；元素比地面亮 8~12 级
5. 拼 2×2 后接缝看不出线（整图路线）
6. 铺进游戏后：**角色仍然一眼能分辨**，元素不抢眼

第 6 条只能靠游戏内截图判断，不要只看着贴图本身下结论——
案例 01 单独看是张好纹理，铺进去就是霉斑。

---

## 9. 接入方式（等素材定稿后做，改动很小）

现状：`render()` 里 `ctx.fillStyle = stage.bg` + `fillRect(0,0,MAP_W,MAP_H)`，然后画网格线。

装饰层做法（已验证可行）：
1. 元素图加载后，用**固定种子**生成点数组（x, y, 素材索引, 缩放, 旋转, alpha）
2. 在背景与网格线之后、经验球之前插入绘制
3. 世界坐标绘制，跟随相机 `translate`，自动滚动

底层换纹理（可选）：
- `ctx.createPattern(img, "repeat")` 替代 `fillStyle`
- 网格线保留（现在是层级感的一部分，去掉反而更平）

**单文件打包必须同步**：`tools/build_single.py` 目前只内嵌 `assets/*.png`，
新素材要么放进 `game/assets/`（自动被收录），要么改脚本。**不能只丢图进去**，
否则分发版会没有场景。
