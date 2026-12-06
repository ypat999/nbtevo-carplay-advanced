#!/usr/bin/env python3
"""Render the single-maneuver information scenarios in docs/hud-single-step-scenarios.png.

    python3 tools/hud_scenario_previews.py

The maneuver and lane polygons are exactly those in src/hudshapes.h (through hud_previews.py's host harness). Text placement is an
information-hierarchy illustration, not measured HUD geometry: the production plugin still uses the cluster's street/distance/unit
handles. Requires clang++ and Pillow; the font is looked up through fontconfig, with common Linux/Windows fallbacks.
"""
import importlib.util
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('hud_previews', ROOT / 'tools' / 'hud_previews.py')
hp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hp)

CARDS = [
    ('01  普通转弯', '2:0:0', None, '450', 'm', '中山路', '当前箭头 + 距离 + 当前道路'),
    ('02  高速出口', '23:45', None, '1.2', 'km', 'G4 京港澳高速', '只描述当前这一个出口'),
    ('03  环岛出口', '30:-90', None, '300', 'm', '盘龙路', '保留当前环岛图形，不预告后续'),
    ('04  车道指引 · 调整后', '2:0:0', '0/1000/-90;0/1000/0;1/90/0,90', '80', 'm', None, '车道优先：隐藏路名，不加第二步'),
    ('05  接近当前路口', '2:0:0', None, '80', 'm', '中山路', '仍是同一步操作，不切换成下一转弯'),
    ('06  车道消失 · 自动恢复', '14:30', None, '2.0', 'km', '机场高速', '恢复当前道路名；距离始终保留'),
]


def font_path():
    candidates = []
    if shutil.which('fc-match'):
        for family in ('Microsoft YaHei', 'Noto Sans CJK SC', 'Droid Sans Fallback'):
            p = subprocess.run(['fc-match', '-f', '%{file}', family], capture_output=True, text=True).stdout.strip()
            if p:
                candidates.append(p)
    candidates += ['/mnt/c/Windows/Fonts/msyh.ttc', '/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf']
    for p in candidates:
        if Path(p).is_file():
            return p
    raise SystemExit('need a font with Chinese and Latin glyphs (e.g. fonts-droid-fallback)')


def main():
    exe = hp.preview.harness()
    fp = font_path()

    def font(n):
        return ImageFont.truetype(fp, n)

    w, h = 1688, 1120
    img = Image.new('RGB', (w, h), '#0b1016')
    d = ImageDraw.Draw(img)
    d.text((44, 28), 'HUD 单步指引 · 场景预览', font=font(40), fill='#f2f6fa')
    d.text((46, 84), '只显示当前 maneuver；不加入下一转弯或第二步距离。箭头/车道来自 hudshapes.h，文字位置仅为信息层级示意。',
           font=font(20), fill='#8fa1b3')
    cw, ch, gx, gy, x0, y0 = 520, 430, 24, 24, 40, 140

    def draw_polys(pieces, box):
        xmin, ymin, xmax, ymax = 15, 12, 175, 150
        bx0, by0, bx1, by1 = box
        sc = min((bx1 - bx0) / (xmax - xmin), (by1 - by0) / (ymax - ymin))
        ox = bx0 + ((bx1 - bx0) - (xmax - xmin) * sc) / 2
        oy = by0 + ((by1 - by0) - (ymax - ymin) * sc) / 2
        for tone, pts in pieces:
            col = {0: '#f5f8fb', 1: '#71808d', 2: '#ff9f1a'}.get(tone, '#ff00ff')
            pp = [(ox + (x - xmin) * sc, oy + (y - ymin) * sc) for x, y in pts]
            if len(pp) >= 3:
                d.polygon(pp, fill=col)
                d.line(pp + [pp[0]], fill=col, width=1)

    for i, (title, man, lanes, num, unit, road, note) in enumerate(CARDS):
        col, row = i % 3, i // 3
        x, y = x0 + col * (cw + gx), y0 + row * (ch + gy)
        d.rounded_rectangle((x, y, x + cw, y + ch), radius=18, fill='#141c25', outline='#2a3745', width=2)
        d.text((x + 24, y + 18), title, font=font(24), fill='#e7eef5')
        sx0, sy0, sx1, sy1 = x + 20, y + 62, x + cw - 20, y + 278
        d.rounded_rectangle((sx0, sy0, sx1, sy1), radius=12, fill='#05080c')
        d.text((sx1 - 58, sy0 + 10), 'HUD', font=font(14), fill='#3d4d5c')
        draw_polys(hp.preview.shape(exe, man, lanes, False), (sx0 + 18, sy0 + 18, sx0 + 190, sy1 - 18))
        tx = sx0 + 205
        d.text((tx, sy0 + 42), num, font=font(58), fill='#ffffff')
        nw = d.textlength(num, font=font(58))
        d.text((tx + nw + 12, sy0 + 76), unit, font=font(25), fill='#c5d0da')
        if road:
            d.text((tx, sy0 + 132), road, font=font(22), fill='#93a4b4')
        else:
            d.rounded_rectangle((tx, sy0 + 145, tx + 174, sy0 + 181), radius=8, fill='#101a23', outline='#294154')
            d.text((tx + 12, sy0 + 149), '路名暂时隐藏', font=font(17), fill='#7fc7ef')
        d.text((x + 24, y + 302), note, font=font(20), fill='#b7c4d0')
        d.text((x + 24, y + 348), '仅当前一步', font=font(17), fill='#66d19e')
        d.text((x + 24, y + 380), '无后续转弯图标 / 无 +距离', font=font(17), fill='#718395')

    d.text((44, h - 48), '注：实际距离、单位、路名由车机原厂文本句柄定位；字体、字号、截断和可用宽度以实车为准。',
           font=font(18), fill='#718395')
    out = ROOT / 'docs' / 'hud-single-step-scenarios.png'
    img.save(out, optimize=True)
    print(out.relative_to(ROOT))


if __name__ == '__main__':
    main()
