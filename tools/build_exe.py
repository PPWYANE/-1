# -*- coding: utf-8 -*-
"""
把游戏打包成 Windows 原生 exe（onedir 形态：一个文件夹 + 里面的 exe）。

为什么走 PyInstaller + pywebview 而不是 Electron：
    Electron 光运行时就要 150 MB 起步，而这个游戏是单文件 HTML，只需要一个能跑
    Chromium 内核的窗口壳。Windows 10/11 自带 Edge WebView2 运行时，pywebview 直接
    复用它，最终产物 40 MB 左右，启动也快。

几个必须遵守的约束（都踩过）：
  1. --workpath / --specpath / --distpath 必须与入口脚本同盘。
     指到 C 盘 %TEMP% 而脚本在 E 盘时，makespec 内部 os.path.relpath 会直接抛
     ValueError: path is on mount 'E:', start on mount 'C:'。
  2. 不能只看"exe 文件存在"就认为成功。PyInstaller 的返回码、_internal 目录、
     内置 html、webview 的 DLL 全都要逐个回读确认，否则会误报成功。
  3. 中间目录里会出现一个能双击的 exe（但没有 _internal），用户点错会报
     "Failed to load Python DLL"。构建完成后必须把 _build 删干净。

用法：
    python tools/build_exe.py            # 打包
    python tools/build_exe.py --zip      # 顺便打一个 zip 方便传给别的机器
"""

import os
import shutil
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_HTML = os.path.join(ROOT, "dist", "幸存者原型.html")
LAUNCHER = os.path.join(ROOT, "desktop", "launcher.py")
HERO = os.path.join(ROOT, "game", "assets", "hero_idle.png")

BUILD = os.path.join(ROOT, "_build")            # 中间产物，构建完删掉
STAGE = os.path.join(BUILD, "stage")
ICON = os.path.join(BUILD, "icon.ico")
APP_NAME = "SurvivorProto"                       # 内部用 ASCII 名，最后再改成中文
OUT_DIR = os.path.join(ROOT, "dist", "pc")
OUT_NAME = "幸存者原型"


def step(msg):
    print("\n=== %s ===" % msg, flush=True)


def die(msg):
    print("\n[失败] " + msg, file=sys.stderr, flush=True)
    sys.exit(1)


def make_icon():
    """从主角待机帧生成多尺寸 ico（标题栏 16px 到资源管理器大图标 256px）。"""
    from PIL import Image

    im = Image.open(HERO).convert("RGBA")
    bbox = im.getbbox()
    if bbox:
        im = im.crop(bbox)
    side = max(im.size)
    pad = int(side * 0.10)
    canvas = Image.new("RGBA", (side + pad * 2, side + pad * 2), (0, 0, 0, 0))
    canvas.paste(im, ((canvas.width - im.width) // 2, (canvas.height - im.height) // 2), im)
    big = canvas.resize((256, 256), Image.LANCZOS)
    big.save(ICON, format="ICO",
             sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("图标 %s（源 %s）" % (os.path.relpath(ICON, ROOT), os.path.basename(HERO)))


def stage_html():
    """内置 HTML 用 ASCII 文件名，规避数据路径里的中文在打包/解包环节的潜在问题。"""
    os.makedirs(STAGE, exist_ok=True)
    dst = os.path.join(STAGE, "game.html")
    shutil.copyfile(SRC_HTML, dst)
    size = os.path.getsize(dst)
    if size < 100 * 1024:
        die("severe: 内置 HTML 只有 %.1f KB，像是被截断了" % (size / 1024.0))
    print("内置 HTML -> %s（%.1f KB）" % (os.path.relpath(dst, ROOT), size / 1024.0))


def run_pyinstaller():
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean",
        "--onedir", "--windowed",
        "--name", APP_NAME,
        "--icon", ICON,
        "--add-data", "%s%sweb" % (STAGE, os.pathsep),
        "--hidden-import", "webview.platforms.winforms",
        "--hidden-import", "webview.platforms.edgechromium",
        "--exclude-module", "tkinter",
        "--distpath", os.path.join(BUILD, "dist"),
        "--workpath", os.path.join(BUILD, "work"),
        "--specpath", BUILD,
        LAUNCHER,
    ]
    print(" ".join('"%s"' % c if " " in c else c for c in cmd), flush=True)
    p = subprocess.run(cmd, cwd=ROOT)
    if p.returncode != 0:
        die("PyInstaller 返回码 %d，构建失败" % p.returncode)


def verify_and_install():
    """回读产物 + 搬运到 dist/pc/。任何一项不符就报错，不靠"看起来跑完了"。"""
    built_dir = os.path.join(BUILD, "dist", APP_NAME)
    built_exe = os.path.join(built_dir, APP_NAME + ".exe")
    internal = os.path.join(built_dir, "_internal")

    checks = []

    def check(cond, label, detail=""):
        checks.append((bool(cond), label, detail))

    check(os.path.isfile(built_exe), "主程序存在",
          "%.1f MB" % (os.path.getsize(built_exe) / 1048576.0) if os.path.isfile(built_exe) else "缺失")
    check(os.path.isdir(internal), "_internal 目录存在")
    web_html = os.path.join(internal, "web", "game.html")
    check(os.path.isfile(web_html), "内置游戏 HTML",
          "%.1f KB" % (os.path.getsize(web_html) / 1024.0) if os.path.isfile(web_html) else "缺失")
    check(os.path.isfile(os.path.join(internal, "webview", "lib", "Microsoft.Web.WebView2.Core.dll")),
          "WebView2 Core DLL")
    loader = os.path.join(internal, "webview", "lib", "runtimes", "win-x64", "native", "WebView2Loader.dll")
    check(os.path.isfile(loader), "WebView2Loader.dll (x64)")

    print()
    bad = 0
    for ok, label, detail in checks:
        print("  [%s] %-26s %s" % ("OK" if ok else "!!", label, detail))
        if not ok:
            bad += 1
    if bad:
        die("产物校验未通过（%d 项），不发布" % bad)

    # 搬到最终位置并改成中文名
    final_dir = os.path.join(OUT_DIR, OUT_NAME)
    if os.path.isdir(final_dir):
        shutil.rmtree(final_dir)
    os.makedirs(OUT_DIR, exist_ok=True)
    shutil.move(built_dir, final_dir)
    os.rename(os.path.join(final_dir, APP_NAME + ".exe"),
              os.path.join(final_dir, OUT_NAME + ".exe"))

    total = 0
    for base, _, files in os.walk(final_dir):
        for f in files:
            total += os.path.getsize(os.path.join(base, f))
    print("\n成品：%s（%d 个文件，共 %.1f MB）"
          % (os.path.relpath(final_dir, ROOT), sum(len(fs) for _, _, fs in os.walk(final_dir)),
             total / 1048576.0))
    return final_dir


def make_zip(final_dir):
    z = os.path.join(OUT_DIR, OUT_NAME + "-win64.zip")
    if os.path.exists(z):
        os.remove(z)
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for base, _, files in os.walk(final_dir):
            for f in files:
                p = os.path.join(base, f)
                zf.write(p, os.path.join(OUT_NAME, os.path.relpath(p, final_dir)))
    print("压缩包：%s（%.1f MB）" % (os.path.relpath(z, ROOT), os.path.getsize(z) / 1048576.0))


def cleanup():
    """务必删掉中间目录：里面有个没有 _internal 的 exe，用户点错会报错。"""
    if os.path.isdir(BUILD):
        shutil.rmtree(BUILD, ignore_errors=True)
    print("已清理 %s" % os.path.relpath(BUILD, ROOT))


def main():
    if not os.path.isfile(SRC_HTML):
        die("找不到 %s，先跑 tools/build_single.py" % SRC_HTML)
    if not os.path.isfile(LAUNCHER):
        die("找不到启动器 %s" % LAUNCHER)

    step("准备")
    os.makedirs(BUILD, exist_ok=True)
    make_icon()
    stage_html()

    step("PyInstaller 打包")
    run_pyinstaller()

    step("校验并安装")
    final_dir = verify_and_install()

    if "--zip" in sys.argv:
        step("打包 zip")
        make_zip(final_dir)

    step("清理")
    cleanup()

    print("\n完成：%s" % os.path.join(final_dir, OUT_NAME + ".exe"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
