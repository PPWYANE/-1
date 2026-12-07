# -*- coding: utf-8 -*-
"""
抓某个窗口自己的画面（PrintWindow），而不是抓屏幕。

为什么不用 ImageGrab.grab(bbox)：
    那抓的是"屏幕上那个矩形"的内容。窗口被别的程序盖住时会抓到别人的画面
    （可能是用户的私密内容），而且还会以为截成功了。
PrintWindow 让窗口把自己的内容渲染到位图里，窗口在后面也照样能抓到。

用法：
    python tools/shot.py list                  # 列出所有可见顶层窗口
    python tools/shot.py <标题关键字> <输出.png>
"""

import ctypes
import os
import sys
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)

PW_RENDERFULLCONTENT = 0x00000002
PW_CLIENTONLY = 0x00000001
SRCCOPY = 0x00CC0020
DIB_RGB_COLORS = 0


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG),
                ("biHeight", wintypes.LONG), ("biPlanes", wintypes.WORD),
                ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD)]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wintypes.DWORD * 3)]


def visible_windows():
    """枚举可见顶层窗口 -> [(hwnd, title, w, h)]"""
    out = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        if user32.GetWindow(hwnd, 4):        # GW_OWNER=4：跳过工具窗口
            return True
        n = user32.GetWindowTextLengthW(hwnd)
        if n <= 0:
            return True
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, buf, n + 1)
        r = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(r))
        w, h = r.right - r.left, r.bottom - r.top
        if w < 40 or h < 40:
            return True
        out.append((hwnd, buf.value, w, h))
        return True

    user32.EnumWindows(cb, 0)
    return out


def grab(hwnd, client_only=False):
    """把窗口内容渲染进 32 位 DIB，转成 PIL Image。"""
    from PIL import Image

    if client_only:
        r = wintypes.RECT()
        user32.GetClientRect(hwnd, ctypes.byref(r))
        w, h = r.right, r.bottom
    else:
        r = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(r))
        w, h = r.right - r.left, r.bottom - r.top
    if w <= 0 or h <= 0:
        raise RuntimeError("窗口尺寸为 0")

    hdc = user32.GetWindowDC(hwnd)
    mdc = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
    gdi32.SelectObject(mdc, bmp)

    flags = PW_CLIENTONLY if client_only else PW_RENDERFULLCONTENT
    ok = user32.PrintWindow(hwnd, mdc, flags)

    bi = BITMAPINFO()
    bi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bi.bmiHeader.biWidth = w
    bi.bmiHeader.biHeight = -h            # 负值 = 自上而下
    bi.bmiHeader.biPlanes = 1
    bi.bmiHeader.biBitCount = 32
    bi.bmiHeader.biCompression = 0

    buf = ctypes.create_string_buffer(w * h * 4)
    gdi32.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bi), DIB_RGB_COLORS)

    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(mdc)
    user32.ReleaseDC(hwnd, hdc)

    img = Image.frombuffer("RGBA", (w, h), buf, "raw", "BGRA", 0, 1).convert("RGB")
    return img, ok


def main():
    if len(sys.argv) < 2 or sys.argv[1] == "list":
        for hwnd, title, w, h in visible_windows():
            print("%-10s %5dx%-5d %s" % (hwnd, w, h, title))
        return 0
    key = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else "shot.png"
    windows = visible_windows()
    if key.isdigit():
        hits = [x for x in windows if x[0] == int(key)]
    else:
        hits = [x for x in windows if key.lower() in x[1].lower()]
        # 同名的僵尸窗口（进程被杀但句柄没释放）会显示"未响应"，优先抓活的
        alive = [x for x in hits if not user32.IsHungAppWindow(x[0])]
        if alive:
            hits = alive
    if not hits:
        print("没有找到标题包含 %r 的窗口" % key)
        return 2
    hwnd, title, w, h = hits[0]
    img, ok = grab(hwnd)
    img.save(out)
    print("saved %s  %dx%d  hwnd=%s  PrintWindow=%s  title=%s"
          % (out, img.width, img.height, hwnd, bool(ok), title))
    return 0


if __name__ == "__main__":
    sys.exit(main())
