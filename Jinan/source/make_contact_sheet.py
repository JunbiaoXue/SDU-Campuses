#!/usr/bin/env python3
"""Compose renders/00_contact_sheet.jpg from the 8 final preview PNGs (Pillow)."""
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
R = os.path.join(ROOT, 'renders')
FILES = [
    ('01_overview_校园航拍总览.png', '01 · 校园航拍总览 overview'),
    ('02_hero_知新楼.png', '02 · 知新楼 139.1m hero'),
    ('03_图书馆_大成广场.png', '03 · 文理图书馆 / 大成广场'),
    ('04_ground_大成广场人视.png', '04 · 大成广场 · 人视 ground'),
    ('05_文渊林_法桐隧道.png', '05 · 文渊林 · 法桐隧道'),
    ('06_体育场与体育馆.png', '06 · 田径场 / 体育馆刀片立面'),
    ('07_稷下广场.png', '07 · 稷下广场 · 叠水与智泉'),
    ('08_邵逸夫科学馆.png', '08 · 邵逸夫科学馆'),
]
W, H = 480, 270
PAD = 18
COLS = 4
TITLE_H = 118
FOOT_H = 70
sheet_w = COLS * W + (COLS + 1) * PAD
sheet_h = TITLE_H + 2 * H + 3 * PAD + FOOT_H
bg = (244, 241, 234)
sheet = Image.new('RGB', (sheet_w, sheet_h), bg)
d = ImageDraw.Draw(sheet)
font_path = '/System/Library/Fonts/Supplemental/Songti.ttc'
try:
    f_title = ImageFont.truetype(font_path, 46)
    f_sub = ImageFont.truetype(font_path, 19)
    f_lab = ImageFont.truetype(font_path, 20)
except Exception:
    f_title = f_sub = f_lab = ImageFont.load_default()
d.text((PAD, 16), '山东大学 · 济南中心校区', font=f_title, fill=(34, 40, 46))
d.text((PAD + 2, 78), 'SHANDONG UNIVERSITY  ·  JINAN CENTRAL CAMPUS   |   1 BU = 1 m   |   OSM ODbL   |   Blender 5.2 EEVEE',
       font=f_sub, fill=(88, 88, 84))
# thin red accent
d.rectangle([PAD, 104, PAD + 70, 108], fill=(140, 30, 26))

for i, (fn, label) in enumerate(FILES):
    r, c = divmod(i, COLS)
    x = PAD + c * (W + PAD); y = TITLE_H + r * (H + PAD + 26)
    p = os.path.join(R, fn)
    if not os.path.exists(p):
        continue
    im = Image.open(p).convert('RGB').resize((W, H), Image.LANCZOS)
    sheet.paste(im, (x, y))
    d.rectangle([x, y, x + W - 1, y + H - 1], outline=(210, 205, 195), width=1)
    d.text((x + 2, y + H + 4), label, font=f_lab, fill=(48, 49, 50))

d.text((PAD, sheet_h - 34), '© OpenStreetMap contributors · ODbL 1.0   |   not a survey — heights without OSM tags are estimates   |   procedural materials, no external textures',
       font=f_sub, fill=(120, 117, 110))
out = os.path.join(R, '00_contact_sheet.jpg')
sheet.save(out, quality=92)
print('wrote', out, sheet.size)
