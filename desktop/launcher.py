# -*- coding: utf-8 -*-
"""
桌面版启动器 —— 把打包进 exe 的 HTML 游戏装进 Edge WebView2 原生窗口里跑。

不依赖外部浏览器、不联网、不需要用户装 Python。

两个刻意的设计决定：

1) 用本机 127.0.0.1 临时端口起一个只读 HTTP 服务，而不是直接 file:// 打开。
   file:// 是个"不透明来源"(opaque origin)，localStorage、fetch 之类的 API 会被
   浏览器当成跨域直接拒掉；以后要加存档/排行榜就会踩。起个本地 http 服务后
   origin 正常，行为和开发时（8990 端口）完全一致。

2) print 一律不要用。PyInstaller 的 --windowed 模式下 sys.stdout/stderr 是 None，
   任何 print() 都会抛 AttributeError 并让进程静默退出——曾经这么坑过一次。
   所有输出走日志文件 + MessageBox。
"""

import functools
import http.server
import os
import socketserver
import sys
import threading
import time
import traceback

APP_TITLE = "幸存者原型"

# 打包后的 HTML 用 ASCII 文件名，避免 PyInstaller 数据路径里的中文在某些环境下出岔子；
# 同时也允许用户在 exe 旁边放一个同名文件来覆盖内置版本（方便改完直接试）。
HTML_NAMES = ("game.html", "幸存者原型.html", "index.html")
BUNDLE_SUBDIR = "web"


# ---------------------------------------------------------------- 路径与日志

def exe_dir():
    """exe 所在目录（打包后）；源码运行时是脚本所在目录。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def bundle_dir():
    """PyInstaller 解包目录。onedir 模式下是 exe 同级的 _internal。"""
    return getattr(sys, "_MEIPASS", exe_dir())


def log_path():
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    d = os.path.join(base, "SurvivorProto")
    try:
        os.makedirs(d, exist_ok=True)
    except OSError:
        return os.path.join(os.environ.get("TEMP", "."), "survivor_launcher.log")
    return os.path.join(d, "launcher.log")


def log(msg):
    try:
        with open(log_path(), "a", encoding="utf-8") as f:
            f.write("[%s] %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except OSError:
        pass


def fatal(msg):
    """启动失败时给用户一个能看懂的弹窗，而不是一闪而过的黑框。"""
    log("FATAL: " + msg)
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, msg, APP_TITLE, 0x10)
    except Exception:
        pass


def locate_html():
    """
    找游戏 HTML。查找顺序有意为之：
      1) 环境变量 SURVIVOR_HTML —— 开发时直接指向源码版，不必先打包
      2) exe 同目录 —— 允许覆盖内置版本（改完不用重新打包就能试）
      3) 打包进 _internal/web/ 的那份 —— 正常发行时的路径
    """
    override = os.environ.get("SURVIVOR_HTML")
    if override and os.path.isfile(override):
        return override
    candidates = [exe_dir(), os.path.join(exe_dir(), BUNDLE_SUBDIR),
                  bundle_dir(), os.path.join(bundle_dir(), BUNDLE_SUBDIR)]
    for root in candidates:
        for name in HTML_NAMES:
            p = os.path.join(root, name)
            if os.path.isfile(p) and os.path.getsize(p) > 1024:
                return p
    return None


# ---------------------------------------------------------------- 本地文件服务

class QuietHandler(http.server.SimpleHTTPRequestHandler):
    """只读静态服务：不打印访问日志（窗口模式下 print 会炸），禁缓存。"""

    def log_message(self, fmt, *args):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def serve(root):
    """后台线程起服务，返回 (server, port)。绑定 127.0.0.1，外网连不上。

    端口交给系统分配（bind 到 0）而不是"先探一个空闲端口再绑"：
    后者的探测和真正绑定之间有竞态，而且反复建/删 socket 在 Windows 上容易踩坑。
    """
    handler = functools.partial(QuietHandler, directory=root)
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
    httpd.daemon_threads = True
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, port


# ---------------------------------------------------------------- JS 侧桥接

class Api:
    """
    暴露给页面 JS 的几个方法。

    **这个类不能有任何实例属性。**
    pywebview 在 start() 时会遍历 js_api 对象的属性来生成 JS 桥，如果属性里存着
    Window 实例，会在持有 GIL 的情况下死锁 —— 窗口能开出来，但整个 Python 侧
    （包括所有后台线程和 loaded 回调）全部冻住，连日志都不再写。
    实测：窗口引用放实例属性 → 必卡；放模块级 _WIN → 正常。
    所以窗口引用走下面的 _WIN，别改成 self.window。
    """

    def toggle_fullscreen(self):
        w = _WIN[0]
        if not w:
            return False
        try:
            w.toggle_fullscreen()
            return True
        except Exception:
            log("toggle_fullscreen 失败: " + traceback.format_exc())
            return False

    def quit(self):
        w = _WIN[0]
        if w:
            try:
                w.destroy()
                return True
            except Exception:
                pass
        os._exit(0)


_WIN = [None]


# 注入到页面的小补丁：屏蔽右键菜单、F11 全屏、滚轮别翻页。
# 这些不该写进游戏本体——开发时还需要右键开控制台、需要滚轮看长页面。
INJECT_JS = r"""
(function () {
  document.documentElement.style.overflow = 'hidden';
  document.body && (document.body.style.overflow = 'hidden');
  document.addEventListener('contextmenu', function (e) { e.preventDefault(); }, true);
  window.addEventListener('keydown', function (e) {
    if (e.key === 'F11') {
      e.preventDefault();
      if (window.pywebview && window.pywebview.api) window.pywebview.api.toggle_fullscreen();
    }
  }, true);
})();
"""


SELFTEST_JS = r"""
(function () {
  var o = { vw: innerWidth, vh: innerHeight,
            dpr: +((window.devicePixelRatio || 1).toFixed(2)) };
  var c = document.getElementById('gameCanvas');
  if (c) { o.cw = c.width; o.ch = c.height; } else { o.cw = 0; o.ch = 0; }
  try {
    o.hasGame = (typeof game !== 'undefined');
    o.api = (window.pywebview && window.pywebview.api &&
             typeof window.pywebview.api.toggle_fullscreen === 'function') ? 'ok' : 'missing';
    if (o.hasGame && game) {
      o.state   = game.state;
      o.chunks  = game.map ? game.map.chunks.length : 0;
      o.baked   = game.map ? game.map.chunks.filter(function (k) { return !!k.canvas; }).length : 0;
      o.enemies = game.enemies ? game.enemies.length : 0;
      o.px = game.player ? Math.round(game.player.x) : 0;
      o.py = game.player ? Math.round(game.player.y) : 0;
    }
  } catch (e) { o.err = String(e); }
  return JSON.stringify(o);
})()
"""


LOADED_FLAG = [False]


def _selftest_probe(window):
    """
    无人值守自检：隔 2 秒取两次快照，比对敌人数量/地形烘焙块数是否在变化，
    以此判断"窗口里跑的不只是一张静态图"。结果写日志，供打包脚本断言。
    """
    samples = []
    for i in range(2):
        time.sleep(2.0 if i == 0 else 2.0)
        try:
            samples.append(window.evaluate_js(SELFTEST_JS))
            log("SELFTEST[%d] %s" % (i, samples[-1]))
        except Exception:
            log("SELFTEST[%d] 探测失败 %s" % (i, traceback.format_exc()))
            samples.append("{}")
    try:
        import json
        a, b = json.loads(samples[0] or "{}"), json.loads(samples[1] or "{}")
        log("SELFTEST 结论: game=%s state=%s 地形块=%s/%s(已烘焙) 敌人 %s->%s"
            % (a.get("hasGame"), a.get("state"), a.get("baked"), a.get("chunks"),
               a.get("enemies"), b.get("enemies")))
    except Exception:
        log("SELFTEST 结论解析失败: " + traceback.format_exc())

    if os.environ.get("SURVIVOR_SELFTEST_HOLD") != "1":
        try:
            window.destroy()
        except Exception:
            pass


def main():
    log("启动；exe_dir=%s bundle=%s" % (exe_dir(), bundle_dir()))

    if os.environ.get("GAME_TRACE") == "1":
        import logging
        try:
            logging.basicConfig(
                filename=os.path.join(os.path.dirname(log_path()), "trace.log"),
                filemode="w", level=logging.DEBUG,
                format="%(asctime)s %(levelname)s %(name)s: %(message)s")
            log("内部日志 -> trace.log")
        except Exception:
            pass

    html = locate_html()
    if not html:
        fatal("找不到游戏文件 game.html。\n\n请把整个文件夹一起拷贝，"
              "不要只复制 exe 单独一个文件。\n\n查找目录：\n" + exe_dir()
              + "\n" + os.path.join(bundle_dir(), BUNDLE_SUBDIR))
        return 1

    root, name = os.path.dirname(html), os.path.basename(html)
    log("HTML=%s (%.1f KB)" % (html, os.path.getsize(html) / 1024.0))

    httpd, port = serve(root)
    query = os.environ.get("SURVIVOR_QUERY", "")
    url = "http://127.0.0.1:%d/%s%s" % (port, name, ("?" + query) if query else "")
    log("serve %s -> %s" % (root, url))

    try:
        import webview
    except Exception:
        fatal("缺少 webview 组件，这个 exe 打包不完整。\n\n" + traceback.format_exc())
        return 1

    api = Api()
    log("create_window …")
    window = webview.create_window(
        APP_TITLE,
        url,
        width=1280,
        height=800,
        min_size=(960, 600),
        maximized=True,
        background_color="#0b0b12",
        text_select=False,
        zoomable=False,
        confirm_close=False,
        js_api=api,
    )
    _WIN[0] = window
    log("window ok; attach loaded …")

    def on_loaded():
        LOADED_FLAG[0] = True
        log("EVENT loaded")
        if os.environ.get("SURVIVOR_NOINJECT") == "1":
            log("跳过注入（调试用）")
        else:
            try:
                window.evaluate_js(INJECT_JS)
                log("注入完成")
            except Exception:
                log("注入脚本失败: " + traceback.format_exc())
        if os.environ.get("SURVIVOR_SELFTEST") == "1":
            threading.Thread(target=_selftest_probe, args=(window,), daemon=True).start()

    window.events.loaded += on_loaded
    log("start …")

    # 心跳：主线程被卡住 vs 事件没触发，这两种情况的排查方向完全不同，
    # 靠一条"每 3 秒报一次"的日志能立刻分清。
    def heartbeat():
        for i in range(1, 7):
            time.sleep(3)
            msg = "HB %ds loaded=%s threads=%d" % (i * 3, LOADED_FLAG[0], threading.active_count())
            log(msg)
            try:
                f = sys.__stderr__
                if f:
                    f.write(msg + "\n")
                    f.flush()
            except Exception:
                pass

    if os.environ.get("GAME_TRACE") == "1":
        threading.Thread(target=heartbeat, daemon=True).start()

    debug = os.environ.get("GAME_DEBUG") == "1"
    t0 = time.time()
    try:
        webview.start(gui="edgechromium", debug=debug)
    except Exception:
        fatal("窗口启动失败（通常是系统的 WebView2 运行时不可用）。\n\n"
              "可以装一下微软的 WebView2 Runtime 再试：\n"
              "https://developer.microsoft.com/microsoft-edge/webview2/\n\n"
              + traceback.format_exc())
        return 1
    finally:
        log("窗口关闭，运行 %.1f 秒" % (time.time() - t0))

    try:
        httpd.shutdown()
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
