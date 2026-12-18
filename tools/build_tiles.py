"""Put Open GTA 6 Map's zoom 3 base map tiles at their full 1024 px into assets/TekilaMap-assets.zip.

Source: fbritoferreira/gta6 ("Open GTA 6 Map"), CC BY 4.0, public/tiles/<theme>/3/3,<y>,<x>.webp.
Change: re-encoded as JPEG (tiles/<theme>/3/<y>_<x>.jpg), same size. Zoom 2 stays at 256 px.

ScriptHook VI cannot free a texture, so deeper zoom levels (4, 5) are not shipped: panning would keep
loading tiles until the overlay's texture limit. Zoom 3 keeps the tile count and only grows each tile.

usage: python tools/build_tiles.py
"""
import io
import json
import shutil
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
REPO = 'fbritoferreira/gta6'
ZIP = ROOT / 'assets' / 'TekilaMap-assets.zip'
CACHE = ROOT / 'build' / 'tiles-cache'
QUALITY = 82  # the release zip must stay under Tekila Launcher's 256 MB limit


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'TekilaMap-build'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def tile(theme, name):
    f = CACHE / theme / name
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(get('https://raw.githubusercontent.com/%s/HEAD/public/tiles/%s/3/%s' % (REPO, theme, name)))
    _, y, x = Path(name).stem.split(',')
    buf = io.BytesIO()
    Image.open(f).convert('RGB').save(buf, 'JPEG', quality=QUALITY, optimize=True)
    return 'tiles/%s/3/%s_%s.jpg' % (theme, y, x), buf.getvalue()


def main():
    jobs = []
    for theme in ('night', 'day'):
        tree = json.loads(get('https://api.github.com/repos/%s/git/trees/HEAD:public/tiles/%s/3' % (REPO, theme)))
        jobs += [(theme, e['path']) for e in tree['tree'] if e['path'].endswith('.webp')]
    with ThreadPoolExecutor(8) as pool:
        tiles = dict(pool.map(lambda j: tile(*j), jobs))
    tmp = ZIP.with_suffix('.tmp')
    with zipfile.ZipFile(ZIP) as src, zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as out:
        for info in src.infolist():
            if info.filename not in tiles:
                out.writestr(info, src.read(info))
        for name, data in sorted(tiles.items()):
            out.writestr(name, data, zipfile.ZIP_STORED)
    shutil.move(tmp, ZIP)
    print('%d zoom 3 tiles at 1024 px, %.0f MB; %s is %.0f MB' % (
        len(tiles), sum(map(len, tiles.values())) / 2**20, ZIP.name, ZIP.stat().st_size / 2**20))


if __name__ == '__main__':
    main()
