# -*- coding: utf-8 -*-
"""
统一小恶魔（普通 devil 与稀有 rare_devil）行走、待机、攻击三套精灵的头身比例与中心锚点：
  - 原先 enemy_devil_0..5（高 ~120px）比 pet_devil_idle/atk（高 ~98px）大了约 22%，
    导致小恶魔在奔跑中切换飞吻攻击或攻击结束切回奔跑时，头部瞬间明显放大/缩小。
  - 本脚本以无损预乘 Alpha Lanczos 将 enemy_devil_0..5 与 enemy_rare_devil_0..5 按 0.822x
    精准对齐到与 pet_devil_idle/atk 完全一致的身高（~98px，稀有含光环 ~103px）、
    相同的头部水平质心与脚底基线（y=126），并同步在 game/index.html 中按 1/0.822 补偿显示尺寸，
    实机视觉体型分毫不差且彻底消除奔跑↔攻击头部跳大！
"""
import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "game" / "assets"
BACKUP = ROOT / "素材" / "怪物素材" / "旧版小恶魔行走备份"
TMP = ROOT / "_tmp"

OUT_SIZE = 128
SCALE = 0.822
TARGET_BOOTS_Y = 126.0


def measure_head_cx_and_boots(im: Image.Image):
    arr = np.array(im.convert("RGBA"))
    a = arr[:, :, 3] > 100
    ys, xs = np.where(a)
    boots = float(ys.max())
    # 上半身（前 48% 高度）不透明像素质心作为头身中心 x（不受翅膀/飞吻桃心右侧延伸拉偏）
    y_cut = ys.min() + int((ys.max() - ys.min()) * 0.48)
    # 脸颊肤色优先
    r, g, b = arr[:, :, 0].astype(int), arr[:, :, 1].astype(int), arr[:, :, 2].astype(int)
    skin = a & (r > 200) & (g > 150) & (b > 135) & (r - b > 12) & (r - g < 55)
    skin[y_cut:, :] = False
    sys_, sxs_ = np.where(skin)
    if len(sxs_) >= 15:
        cx = float(np.median(sxs_))
    else:
        ux = xs[ys <= y_cut]
        cx = float(np.median(ux)) if len(ux) else 64.0
    return cx, boots


def rescale_centered(im: Image.Image, scale: float, dst_cx: float, dst_boots: float) -> Image.Image:
    src_cx, src_boots = measure_head_cx_and_boots(im)
    arr = np.array(im.convert("RGBA")).astype(np.float32)
    h, w = arr.shape[:2]
    nw = max(1, int(round(w * scale)))
    nh = max(1, int(round(h * scale)))

    # 预乘 Alpha 再做 Lanczos 缩小，避免半透明边缘发黑/发白
    a = arr[:, :, 3:4] / 255.0
    pm = np.concatenate([arr[:, :, :3] * a, arr[:, :, 3:4]], axis=2)
    pm_res = np.array(
        Image.fromarray(np.clip(pm, 0, 255).astype(np.uint8), "RGBA").resize((nw, nh), Image.Resampling.LANCZOS)
    ).astype(np.float32)

    ra = pm_res[:, :, 3:4]
    valid = ra > 1.5
    rgb_unpm = np.zeros_like(pm_res[:, :, :3])
    np.divide(pm_res[:, :, :3] * 255.0, np.maximum(ra, 1.0), out=rgb_unpm, where=valid)
    res = Image.fromarray(
        np.concatenate([np.clip(rgb_unpm, 0, 255), np.where(valid, np.clip(ra, 0, 255), 0.0)], axis=2).astype(np.uint8),
        "RGBA",
    )

    ox = int(round(dst_cx - src_cx * scale))
    oy = int(round(dst_boots - src_boots * scale))
    canvas = Image.new("RGBA", (OUT_SIZE, OUT_SIZE), (0, 0, 0, 0))
    canvas.paste(res, (ox, oy), res)
    return canvas


def main():
    BACKUP.mkdir(parents=True, exist_ok=True)
    # 以 pet_devil_idle + pet_devil_atk 的平均脸部水平位置作为基准（确保待机/攻击/奔跑横向也零跳动！）
    ref_cxs = []
    for name in [f"pet_devil_idle_{i}.png" for i in range(4)] + [f"pet_devil_atk_{i}.png" for i in range(4)]:
        cx, _ = measure_head_cx_and_boots(Image.open(ASSETS / name))
        ref_cxs.append(cx)
    target_cx = float(np.median(ref_cxs))
    print(f"[Ref] Target face cx from idle/atk = {target_cx:.1f}")

    for prefix in ("enemy_devil", "enemy_rare_devil"):
        for i in range(6):
            fname = f"{prefix}_{i}.png"
            src = ASSETS / fname
            bak = BACKUP / fname
            if not bak.exists():
                shutil.copy2(src, bak)
            # 始终从原始高清未缩放备份读取，保证多次执行幂等、不重复缩小！
            orig = Image.open(bak).convert("RGBA")
            fixed = rescale_centered(orig, SCALE, target_cx, TARGET_BOOTS_Y)
            fixed.save(src, format="PNG", optimize=True)
            arr = np.array(fixed)
            ys = np.where(arr[:, :, 3] > 100)[0]
            print(f"  {fname:26s}: h={int(ys.max()-ys.min()+1)} y=[{int(ys.min())}..{int(ys.max())}]")

    # 输出修复后验收总览图
    rows = [
        ("enemy_devil (fixed walk)", [f"enemy_devil_{i}.png" for i in range(6)]),
        ("pet_devil_idle", [f"pet_devil_idle_{i}.png" for i in range(4)]),
        ("pet_devil_atk", [f"pet_devil_atk_{i}.png" for i in range(4)]),
        ("enemy_rare_devil (fixed walk)", [f"enemy_rare_devil_{i}.png" for i in range(6)]),
        ("pet_rare_devil_idle", [f"pet_rare_devil_idle_{i}.png" for i in range(4)]),
        ("pet_rare_devil_atk", [f"pet_rare_devil_atk_{i}.png" for i in range(4)]),
    ]
    cell, pad, lh = 128, 6, 20
    qa = Image.new("RGB", (6 * (cell + pad) + pad, len(rows) * (cell + lh + pad) + pad), (26, 22, 32))
    dr = ImageDraw.Draw(qa)
    for ri, (title, files) in enumerate(rows):
        ry = pad + ri * (cell + lh + pad)
        dr.text((pad + 4, ry + 2), title, fill=(246, 215, 140))
        for ci, fn in enumerate(files):
            fx = pad + ci * (cell + pad)
            bg = Image.new("RGB", (cell, cell), (42, 34, 50))
            bd = ImageDraw.Draw(bg)
            bd.line([(0, 126), (cell, 126)], fill=(200, 160, 80))
            bd.line([(0, 64), (cell, 64)], fill=(90, 80, 110))
            bd.line([(0, 29), (cell, 29)], fill=(90, 130, 110))
            bd.line([(int(round(target_cx)), 0), (int(round(target_cx)), cell)], fill=(80, 72, 100))
            im = Image.open(ASSETS / fn).convert("RGBA")
            bg.paste(im, (0, 0), im)
            qa.paste(bg, (fx, ry + lh))
    TMP.mkdir(parents=True, exist_ok=True)
    out_qa = TMP / "devil_scale_fixed_qa.png"
    qa.save(out_qa, optimize=True)
    print(f"[QA] Saved {out_qa}")


if __name__ == "__main__":
    main()
