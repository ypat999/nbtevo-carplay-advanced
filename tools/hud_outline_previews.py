#!/usr/bin/env python3
"""Render controlled outline-width comparisons for the 6WB HUD geometry.

    python3 tools/hud_outline_previews.py

The polygons come from the real hudshapes.h harness. Two mechanisms are kept separate:
* same-colour closed outlines: growth and filled-in gaps, as the current drawing calls can produce;
* contrasting internal outlines: a schematic of overlapping piece boundaries, NOT a claim about the cluster's actual line colour.

This is a 2D approximation, not a firmware screenshot. Requires clang++ and Pillow.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.test_hud_shapes import HARNESS  # noqa: E402

BG = '#090d12'
PANEL = '#131b23'
BORDER = '#2a3743'
MUTED = '#8294a5'
WHITE = '#f7f7f2'
GREY = '#6e6a64'
GREEN = '#66d19e'
ORANGE = '#ffbd66'
RED = '#ff7b72'
FONT = '/mnt/c/Windows/Fonts/msyh.ttc'


def font(n):
    return ImageFont.truetype(FONT, n)


def text(d, xy, s, size=22, color='#e7eef5'):
    d.text(xy, s, font=font(size), fill=color)


def wide(p):
    x, y = p
    return x - 4, 18 + ((y - 20) * 5 >> 2)


def box2(p):
    x, y = wide(p)
    return 88 + (x - 66) * 56 // 100, 12 + (y - 18) * 70 // 125


def bounds(polys):
    xs = [p[0] for _, pts in polys for p in pts]
    ys = [p[1] for _, pts in polys for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def draw_fit(d, polys, box, width, outline_color=None, merge=True):
    """Fit the actual coordinates into box; outline width is in the same coordinate units before scaling."""
    x0, y0, x1, y1 = bounds(polys)
    bw, bh = max(1, x1 - x0), max(1, y1 - y0)
    bx0, by0, bx1, by1 = box
    sc = min((bx1 - bx0) / bw, (by1 - by0) / bh) * 0.88
    ox = (bx0 + bx1) / 2 - (x0 + x1) * sc / 2
    oy = (by0 + by1) / 2 - (y0 + y1) * sc / 2
    for tone, pts in polys:
        pp = [(ox + x * sc, oy + y * sc) for x, y in pts]
        if len(pp) < 3:
            continue
        fill = WHITE if tone == 0 else GREY
        d.polygon(pp, fill=fill)
        if width:
            col = outline_color or fill
            d.line(pp + [pp[0]], fill=col, width=max(1, round(width * sc)), joint='curve')


def main():
    with tempfile.TemporaryDirectory(prefix='outline-harness-') as td:
        src = Path(td) / 'h.cpp'
        src.write_text(HARNESS)
        exe = Path(td) / 'h'
        subprocess.run(['clang++', '-std=c++11', '-I', str(ROOT / 'src'), '-o', str(exe), str(src)], check=True)

        def polys(merge, spec='2', lanes=None):
            env = dict(os.environ)
            env.pop('HUD_MERGE', None)
            if merge:
                env['HUD_MERGE'] = '1'
            if lanes:
                env['HUD_LANES'] = lanes
            out = subprocess.run([str(exe), spec, '0', '0'], env=env, capture_output=True, text=True, check=True).stdout
            res = []
            for line in out.splitlines():
                f = line.split()
                pts = [wide(tuple(int(v) for v in p.split(','))) for p in f[1:]]
                res.append((int(f[0]), pts))
            return res

        merged = polys(True)
        W, H = 1680, 1110
        img = Image.new('RGB', (W, H), BG)
        d = ImageDraw.Draw(img)
        text(d, (48, 30), '6WB 描边宽度对照 · 当前单步右转', 38)
        text(d, (50, 84), '同色闭合轮廓：主要表现图形膨胀和缝隙被填满。线宽为平面坐标近似值，不是固件像素实测。', 19, MUTED)
        widths = [0, 1, 2, 3, 6, 9]
        for i, lw in enumerate(widths):
            col, row = i % 3, i // 3
            x, y = 42 + col * 538, 140 + row * 398
            d.rounded_rectangle((x, y, x + 500, y + 366), radius=16, fill=PANEL, outline=BORDER, width=2)
            label = {0:('0 · 仅填充', GREEN), 1:('1 · 细轮廓', GREEN), 2:('2 · 当前默认', GREEN), 3:('3', GREEN),
                     6:('6 · 旧默认/手动可选', ORANGE), 9:('9 · 极端对照', RED)}[lw]
            text(d, (x + 22, y + 16), label[0], 23, label[1])
            d.rounded_rectangle((x + 16, y + 56, x + 484, y + 292), radius=10, fill='#05080c')
            draw_fit(d, merged, (x + 62, y + 64, x + 438, y + 284), lw)
            text(d, (x + 22, y + 306), '共享边合并后的外轮廓', 17, MUTED)
            text(d, (x + 22, y + 334), f'线宽 {lw}' + ('（菜单可选）' if lw in (0, 1, 2, 3, 6) else '（测试文件可设到 20）'), 16, MUTED)
        text(d, (48, 960), '风挡复制区：自动线宽约为主宽的 56%（新默认 2 → 1；手动 6 → 3）；强制更粗会更容易糊成块。', 20, MUTED)
        text(d, (48, 1002), '注意：同色轮廓本身不会产生黑色内部遮挡；“箭头被掩盖”还与重叠 pieces 的内描边、绘制顺序和颜色状态有关。', 19, ORANGE)
        text(d, (48, 1044), '实际 join、线宽缩放和颜色由车机固件决定；这张图用于比较几何趋势。', 18, MUTED)
        out = ROOT / 'docs' / 'hud-outline-widths.png'
        img.save(out, optimize=True)
        print(out.relative_to(ROOT))

        # Copy-area comparison with exact box2 mapping, fitted independently (label states logical width).
        img = Image.new('RGB', (1680, 620), BG)
        d = ImageDraw.Draw(img)
        text(d, (48, 30), '风挡复制区 · 同一线宽在小画面中的相对效果', 34)
        text(d, (50, 82), '使用 hud_box_2 的 56×70 映射；为便于观察，各图自适应放大，因此比较的是相对粗细而非屏幕绝对尺寸。', 18, MUTED)
        for i, lw in enumerate((0, 3, 6, 9)):
            x = 42 + i * 405
            y = 142
            d.rounded_rectangle((x, y, x + 378, y + 390), radius=16, fill=PANEL, outline=BORDER, width=2)
            text(d, (x + 20, y + 16), f'复制线宽 {lw}', 23, ORANGE if lw >= 6 else GREEN)
            d.rounded_rectangle((x + 16, y + 58, x + 362, y + 310), radius=10, fill='#05080c')
            cp = [(t, [box2(p) for p in pts]) for t, pts in merged]
            draw_fit(d, cp, (x + 58, y + 66, x + 320, y + 302), lw)
            note = {0:'无轮廓', 3:'主宽 6 时自动为 3', 6:'强制与主端相同', 9:'极端粗线'}[lw]
            text(d, (x + 20, y + 330), note, 17, MUTED)
            text(d, (x + 20, y + 358), '仅当前一步', 16, GREEN)
        out = ROOT / 'docs' / 'hud-outline-copy-widths.png'
        img.save(out, optimize=True)
        print(out.relative_to(ROOT))

        # Internal boundary mechanism: contrasting outline only in the right panel.
        img = Image.new('RGB', (1500, 850), BG)
        d = ImageDraw.Draw(img)
        text(d, (48, 30), '重叠 pieces 的内描边与覆盖（机制示意）', 34)
        text(d, (50, 84), '线宽 6；右侧用红色轮廓高亮每个独立 polygon 的边界。红色不是实测颜色，只用于看清内部交线。', 19, MUTED)
        separate = polys(False)
        for i, (pp, label, color, oc) in enumerate((
                (merged, '共享边合并：内部边界较少', GREEN, None),
                (separate, '独立 pieces：每个部件都描边', RED, '#e5484d'))):
            x = 60 + i * 720
            y = 150
            d.rounded_rectangle((x, y, x + 650, y + 590), radius=18, fill=PANEL, outline=BORDER, width=2)
            text(d, (x + 26, y + 20), label, 23, color)
            d.rounded_rectangle((x + 20, y + 66, x + 630, y + 486), radius=10, fill='#05080c')
            draw_fit(d, pp, (x + 90, y + 78, x + 560, y + 474), 6, outline_color=oc)
            text(d, (x + 26, y + 510), '填充与轮廓按 polygon 顺序交替发送', 17, MUTED)
            text(d, (x + 26, y + 542), '重叠处可能出现内部线、接缝和后续覆盖', 17, MUTED)
        text(d, (60, 772), '这张图不是当前固件颜色/混合模式的证明；它解释为什么“粗描边”在多部件图形上比单纯外扩更容易糊住箭头。', 18, ORANGE)
        out = ROOT / 'docs' / 'hud-outline-internal-overlap.png'
        img.save(out, optimize=True)
        print(out.relative_to(ROOT))


if __name__ == '__main__':
    main()
