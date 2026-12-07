# -*- coding: utf-8 -*-
"""裁剪放大截图，检查阴影对位。"""
import sys
from PIL import Image

src, dst = sys.argv[1], sys.argv[2]
x0, y0, x1, y1 = [int(v) for v in sys.argv[3:7]]
k = int(sys.argv[7]) if len(sys.argv) > 7 else 4
im = Image.open(src).crop((x0, y0, x1, y1))
im = im.resize((im.width * k, im.height * k), Image.NEAREST)
im.save(dst)
print(dst, im.size)
