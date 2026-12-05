#!/usr/bin/env python3
"""Draws the app icon (a table lamp) -> icon.png (AppImage, window) and icon.ico (Windows). Needs Pillow."""
import os
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
S = 1024
img = Image.new('RGBA', (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle((40, 40, S - 40, S - 40), radius=200, fill='#15201e')
gold, dark, sea = '#eac54f', '#a8851f', '#5cbcb2'
d.ellipse((280, 790, 744, 880), fill=sea)                      # table top
d.polygon([(300, 560), (724, 560), (630, 220), (394, 220)], fill=gold)   # shade
d.rectangle((300, 540, 724, 580), fill=dark)
d.rectangle((490, 580, 534, 790), fill=gold)                    # stem
d.rounded_rectangle((380, 780, 644, 830), radius=24, fill=gold)  # base
img = img.resize((256, 256), Image.LANCZOS)
img.save(os.path.join(HERE, 'icon.png'))
img.save(os.path.join(HERE, 'icon.ico'), sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print('icon.png, icon.ico')
