"""Draw the overlay's UI images and put them in assets/TekilaMap-assets.zip under ui/.

The overlay draws only rectangles, text and whole images (tinted), so:
  - ui/corner_tl|tr|bl|br.png: a white quarter disc; four of them round a rectangle's corners;
  - ui/icon_<name>.png: white line icons (tinted when drawn);
  - ui/logo.png: the Tekila GTA VI logo (assets/brand/tekila-logo.png).

usage: python tools/build_ui_assets.py
"""
import io
import math
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
ZIP = ROOT / 'assets' / 'TekilaMap-assets.zip'
S = 256          # drawing size (4x supersampling)
OUT = 64         # icon size in the pack
W = 18           # stroke width at S


def canvas():
    im = Image.new('RGBA', (S, S), (255, 255, 255, 0))
    return im, ImageDraw.Draw(im)


def line(d, pts, w=W):
    d.line(pts, fill='white', width=w, joint='curve')
    for p in (pts[0], pts[-1]):
        d.ellipse((p[0] - w / 2, p[1] - w / 2, p[0] + w / 2, p[1] + w / 2), fill='white')


def ring(d, cx, cy, r, w=W):
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline='white', width=w)


def icon_moon():
    im, d = canvas()
    d.ellipse((40, 40, 216, 216), fill='white')
    d.ellipse((100, 10, 260, 170), fill=(0, 0, 0, 0))
    return im


def icon_sun():
    im, d = canvas()
    ring(d, 128, 128, 44)
    for i in range(8):
        a = i * math.pi / 4
        line(d, [(128 + 78 * math.cos(a), 128 + 78 * math.sin(a)), (128 + 104 * math.cos(a), 128 + 104 * math.sin(a))])
    return im


def icon_target():
    im, d = canvas()
    ring(d, 128, 128, 72)
    d.ellipse((112, 112, 144, 144), fill='white')
    for a, b in (((128, 20), (128, 52)), ((128, 204), (128, 236)), ((20, 128), (52, 128)), ((204, 128), (236, 128))):
        line(d, [a, b])
    return im


def icon_trash():
    im, d = canvas()
    line(d, [(40, 70), (216, 70)])
    line(d, [(100, 70), (100, 40), (156, 40), (156, 70)])
    line(d, [(64, 70), (78, 220), (178, 220), (192, 70)])
    return im


def icon_arrow(up):
    im, d = canvas()
    if up:
        line(d, [(128, 160), (128, 30)]); line(d, [(76, 82), (128, 30), (180, 82)])
    else:
        line(d, [(128, 30), (128, 160)]); line(d, [(76, 108), (128, 160), (180, 108)])
    line(d, [(50, 220), (206, 220)])
    return im


def icon_close():
    im, d = canvas()
    line(d, [(64, 64), (192, 192)], 22); line(d, [(192, 64), (64, 192)], 22)
    return im


def icon_check():
    im, d = canvas()
    line(d, [(46, 132), (104, 190), (214, 70)], 26)
    return im


def icon_pin():
    im, d = canvas()
    d.pieslice((52, 24, 204, 176), 150, 390, outline='white', width=W)
    line(d, [(60, 128), (128, 232), (196, 128)])
    ring(d, 128, 100, 26)
    return im


def icon_gps():
    im, d = canvas()
    d.polygon([(30, 118), (226, 30), (138, 226), (116, 140)], fill='white')
    return im


def icon_search():
    im, d = canvas()
    ring(d, 108, 108, 64, 20)
    line(d, [(156, 156), (220, 220)], 22)
    return im


def icon_expand():
    im, d = canvas()
    line(d, [(150, 40), (216, 40), (216, 106)]); line(d, [(216, 40), (144, 112)])
    line(d, [(106, 216), (40, 216), (40, 150)]); line(d, [(40, 216), (112, 144)])
    return im


def chevron(points):
    im, d = canvas()
    line(d, points, 24)
    return im


def corner(which):
    """White quarter disc whose round side faces the corner `which` (tl, tr, bl, br)."""
    big = Image.new('L', (S, S), 0)
    d = ImageDraw.Draw(big)
    cx = S if which[1] == 'l' else 0
    cy = S if which[0] == 't' else 0
    d.ellipse((cx - S, cy - S, cx + S, cy + S), fill=255)
    a = big.resize((OUT, OUT), Image.LANCZOS)
    im = Image.new('RGBA', (OUT, OUT), (255, 255, 255, 0))
    im.putalpha(a)
    return im


def png(im, size=OUT):
    if im.size != (size, size):
        im = im.resize((size, size), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, 'PNG', optimize=True)
    return buf.getvalue()


def main():
    files = {f'ui/corner_{w}.png': png(corner(w)) for w in ('tl', 'tr', 'bl', 'br')}
    icons = {
        'moon': icon_moon(), 'sun': icon_sun(), 'target': icon_target(), 'trash': icon_trash(),
        'export': icon_arrow(True), 'import': icon_arrow(False), 'close': icon_close(), 'check': icon_check(),
        'pin': icon_pin(), 'gps': icon_gps(), 'search': icon_search(), 'expand': icon_expand(),
        'chev_down': chevron([(64, 100), (128, 164), (192, 100)]),
        'chev_right': chevron([(100, 64), (164, 128), (100, 192)]),
        'prev': chevron([(160, 56), (88, 128), (160, 200)]),
        'next': chevron([(96, 56), (168, 128), (96, 200)]),
    }
    files.update({f'ui/icon_{n}.png': png(im) for n, im in icons.items()})
    logo = Image.open(ROOT / 'assets' / 'brand' / 'tekila-logo.png').convert('RGBA')
    files['ui/logo.png'] = png(logo, 256)

    old = zipfile.ZipFile(ZIP)
    keep = [(i, old.read(i)) for i in old.infolist() if not i.filename.startswith('ui/')]
    old.close()
    with zipfile.ZipFile(ZIP, 'w', zipfile.ZIP_DEFLATED) as z:
        for info, data in keep:
            z.writestr(info, data)
        for name, data in sorted(files.items()):
            z.writestr(name, data)
    print(f'{len(files)} UI images written to {ZIP.relative_to(ROOT)}')


if __name__ == '__main__':
    main()
