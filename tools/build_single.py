# -*- coding: utf-8 -*-
"""
把 game/ 打包成「一个 html 双击即玩」的单文件版本，方便直接发给朋友。

原理
----
game/index.html 里所有图片都通过 ASSET_URL(name) 取地址：
  - 本地开发：ASSET_URL 返回 "assets/xxx.png"，走文件路径（和以前完全一样）
  - 单文件版：本脚本把 assets/*.png 全部转成 base64 data URI，
    以 window.__ASSETS = {name: "data:image/png;base64,..."} 的形式
    注入到 </head> 之前，ASSET_URL 优先查这张表

为什么不用 zip / 本地服务器
--------------------------
浏览器打开 file:// 页面时，加载同目录 png 在部分环境会被 CORS 拦，
而 data URI 不跨域，canvas 也不会被污染（受击闪白的剪影生成依赖这点）。

用法
----
    python tools/build_single.py

产物
----
    dist/幸存者原型.html    （双击即可玩，也可直接微信/QQ 发送）
"""
import base64
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GAME = ROOT / "game"
ASSETS = GAME / "assets"
SRC = GAME / "index.html"
DIST = ROOT / "dist"
OUT = DIST / "幸存者原型.html"

try:  # Windows 控制台默认 GBK，打印中文别崩
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def die(msg):
    print("[失败] " + msg)
    sys.exit(1)


def encode_png(path):
    """返回 (base64 字符串, 采用的字节数, 是否被无损重压缩)"""
    raw = path.read_bytes()
    shrink = False
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(raw))
        im.load()
        buf = io.BytesIO()
        im.save(buf, format="PNG", optimize=True)
        opt = buf.getvalue()
        if len(opt) < len(raw):
            raw, shrink = opt, True
    except Exception:
        pass  # 没装 PIL 也能跑，只是不重压缩
    return base64.b64encode(raw).decode("ascii"), len(raw), shrink


def main():
    if not SRC.exists():
        die("找不到 %s" % SRC)
    if not ASSETS.is_dir():
        die("找不到素材目录 %s" % ASSETS)

    files = sorted(ASSETS.glob("*.png"))
    if not files:
        die("assets/ 里没有 png")

    html = SRC.read_text(encoding="utf-8")
    if "</head>" not in html:
        die("index.html 里没有 </head>，无法注入素材表")
    if "ASSET_URL" not in html:
        die("index.html 里没有 ASSET_URL()，请先改造成查表取素材")

    pairs, raw_total, packed_total, shrunk = [], 0, 0, 0
    for p in files:
        b64, n, sh = encode_png(p)
        pairs.append('"%s":"data:image/png;base64,%s"' % (p.stem, b64))
        raw_total += p.stat().st_size
        packed_total += n
        shrunk += 1 if sh else 0

    inject = "<script>window.__ASSETS={" + ",".join(pairs) + "};</script>\n"
    out_html = html.replace("</head>", inject + "</head>", 1)

    # ---- 自检 ----
    n_uri = out_html.count("data:image/png;base64,")
    if n_uri != len(files):
        die("内嵌数量不符：文件 %d 张，产出 %d 条 data URI" % (len(files), n_uri))
    if "window.__ASSETS={" not in out_html:
        die("素材表没注入成功")
    for bad in ('im.src = "assets/', 'idle.src = "assets/'):
        if bad in out_html:
            die("仍有硬编码素材路径未改造：%s" % bad)

    DIST.mkdir(parents=True, exist_ok=True)
    OUT.write_text(out_html, encoding="utf-8")

    kb = OUT.stat().st_size / 1024
    print("[完成] %s" % OUT)
    print("  素材 %d 张，原始 %.0f KB -> 重压缩后 %.0f KB（%d 张变小）"
          % (len(files), raw_total / 1024, packed_total / 1024, shrunk))
    print("  产物 %.0f KB（含 HTML 与 base64 膨胀约 33%%）" % kb)
    print("  内嵌 data URI %d 条，自检通过" % n_uri)
    return 0


if __name__ == "__main__":
    sys.exit(main())
