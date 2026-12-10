# 灾厄 Boss「血月冥镰·莉莉丝」二阶段 —— Google Flow 重绘与接入教程

> 入口地址：`https://labs.google/flow`（或 `https://labs.google/fx/tools/flow`）
> 本目录已为你准备好高清放大（不模糊、保留清晰轮廓）的送图参考包；重绘完成后直接把成果丢进同级目录 **`二阶段_Flow回传成品/`**，告诉我即可全自动扣底、切帧并接入二阶段变身！

---

## 本送图包文件说明

| 文件名 | 分辨率 / 底色 | 推荐用途 |
|---|---|---|
| `01_一阶段参考_白底高清_1024x1024.png` | 1024×1024 纯白 `#FFFFFF` | Flow **Create Image**（生二阶段定妆立绘 / 换形态参考） |
| `02_一阶段参考_白底16比9_1280x720.png` | 1280×720 纯白 `#FFFFFF` | Flow **Create Image**（直接生 16:9 的 2×4 八帧精灵图集） |
| `03_一阶段参考_绿幕16比9_1280x720.png` | 1280×720 纯绿 `#00FF00` | Flow **Frames to Video / Ingredients to Video**（生成视频再抽帧时绿幕扣底最干净！） |
| `04_一阶段_8帧全动作参考条.png` | 2112×296 纯白 | 作为风格/动作参考图辅助上传 |

---

## 推荐路线（两条路线任选其一，推荐路线 A 最省积分、最稳！）

### 路线 A：先出二阶段定妆图 → 首尾同帧做完美循环动画（**最推荐！动画丝滑且零穿帮**）

#### 第一步：在 Flow 里用 `Create Image` 重绘二阶段定妆图
1. 打开 Google Flow → 新建项目 → 切换到 **Create Image（生成图像）**。
2. 点击素材/参考图上传按钮（Add Asset / Ingredients），上传 **`01_一阶段参考_白底高清_1024x1024.png`**（如要直接用于下一步绿幕视频，优先选 16:9 比例并提示纯绿幕 `#00FF00` 或纯白底 `#FFFFFF`）。
3. 复制下方英文提示词（Flow 对英文提示词遵循度最高）：

> **二阶段「血月真祖觉醒」单张高清定妆图提示词（推荐绿幕底，方便下一步做视频）：**
> `Keep the exact 2-head-tall chibi anime pixel-art monster girl identity from the reference image (long dark-purple hair, red glowing eyes, gold-black horned crown, crimson-black gothic dress, giant blood-red scythe), but awaken her into a terrifying Phase 2 Blood Moon Boss form: huge unfolded tattered crimson-and-black bat-demon wings glowing with blood-moon energy, floating mid-air off the ground, giant ornate flaming blood-moon scythe radiating crimson aura, dark crimson mist trailing from her tattered dress hem, glowing blood-red halo behind her head. Crisp dark ink pixel-art outlines, clean cel-shading, facing slightly right in 3/4 view, centered with generous empty space around wings. Pure flat solid #00FF00 chroma-key green background ONLY, zero ground shadow, no text, no floor, no particles on background.`

*(如果你不打算做视频、只想让我帮你用单张图做分层骨架动画，把最后一句里的 `#00FF00 chroma-key green` 改成 `#FFFFFF pure white` 即可！)*

#### 第二步：在 Flow 里用 `Frames to Video` 做完美无缝循环动作
1. 选出最满意的那张二阶段定妆图，下载保存（也顺手存一份到 `二阶段_Flow回传成品/`）。
2. 在 Flow 中切换模式为 **Frames to Video（首尾帧生视频）**。
3. **关键神技巧**：把**同一张**二阶段定妆图**同时上传到 `Start Frame（首帧）` 和 `End Frame（尾帧）`**！
   - 这样 Veo 生成的视频首尾像素完全对齐，抽帧进游戏是 **100% 丝滑无缝循环**！
4. 输入以下循环动作提示词：

> **二阶段无缝循环浮空振翅提示词：**
> `Locked static 2D game camera, ZERO camera zoom or pan. The chibi Blood Moon Boss hovers smoothly in place in mid-air: her huge crimson demon wings beat slowly and powerfully up and down in a seamless loop, her long purple hair and tattered gothic dress hem billow gently, and her glowing crimson scythe bobs menacingly. Keep the exact crisp 2D pixel-art style and pure flat solid #00FF00 green background completely unchanged, no lighting flicker, no floor shadow.`

5. 导出下载 `.mp4` 视频，放进 **`E:\workbuddy\素材\怪物素材\Boss素材\血月冥镰莉莉丝\二阶段_Flow回传成品\`**！

---

### 路线 B：直接用 Flow `Create Image` 出 2×4 八帧精灵图集（无需视频）
1. 在 Flow 切换 **Create Image**，画面比例选 **16:9**，上传 **`02_一阶段参考_白底16比9_1280x720.png`** 作为参考图。
2. 复制下方提示词：

> `Create a clean 2D game character sprite sheet (2 rows x 4 columns = 8 evenly spaced frames, 16:9) of the Phase 2 Awakened Blood Moon Boss form of the character in the reference image. Keep her exact 2-head-tall chibi pixel-art style (dark purple hair, horned gold crown, gothic crimson-black dress, giant crimson scythe), upgraded with huge spread glowing blood-demon wings, hovering mid-air with tattered billowing dress and blazing blood scythe. Top row: 4-frame hovering wing-flap loop; Bottom row: 4-frame scythe slash / blood-moon cast attack. Pure flat solid #FFFFFF white background ONLY, generous margins between every frame so wings never overlap, NO grid lines, NO borders, NO text, NO ground shadows.`

3. 下载满意的 2×4 图片，放进 **`二阶段_Flow回传成品/`**！

---

## 回传后交给我做什么？
你把 Flow 生成的 **视频 `.mp4`** 或 **图片 `.png/.jpg`（单张立绘或 2×4 精灵表均可）** 放进 `二阶段_Flow回传成品/` 并喊我一声即可，我会自动完成：
1. 绿幕 / 白底精准抠图去杂边（0 绿边、0 白边）；
2. 视频自动抽取 8~16 帧最佳循环帧（或切分 2×4 精灵表 / 单张分层做 24 帧振翅骨架），统一归一化到 128×128（或 Boss 专属高精 192×192）RGBA；
3. 交给大肥鱼在 `game/index.html` 接入 **一阶段（现有外观）→ 50% 血量狂怒变身特效 → 二阶段（Flow 新外观 + 狂暴弹幕）** 并打包单文件！
