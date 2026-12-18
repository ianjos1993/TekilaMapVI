"""Build the HD photo pack (1280x720) from two sources:

1. GTAVIMap's screenshots (2560x1440); then Open GTA 6 Map's own screenshots that are 1280 px wide or more
   (the local packs keep them at 640 px at most). A marker's screenshot goes to the Tekila point it is tied to:
   - a point added from GTAVIMap (id "gtavimap-<marker key>") takes its own marker's picture;
   - any other point takes the picture of the nearest GTAVIMap marker of the same kind of thing
     (enrich_catalog.ZMAP) within RADIUS metres; each marker gives its picture to one point only.
2. GTADB.ORG's in-game landmark photos (rolux/gtadb.org, CC BY 4.0, "GTADB.ORG and contributors"), for the
   points of PLACE_KINDS still without a GTAVIMap picture: the nearest landmark with a photo within RADIUS
   metres. Those photos show buildings and businesses, so they are used only where the point is the place
   itself. They are cropped to 16:9 around the centre and resized (a change, as CC BY asks to state).

The pictures are in-game footage owned by Rockstar Games. The pack is ignored by git; make-release.bat puts it,
with the 320x180 packs, into the release (see DATA-SOURCES.md).

Writes assets/TekilaMap-fotos-hd.zip: shots/<point id>.jpg, shots/hd.txt ("<point id> <source>" per line,
so the plugin knows which pictures are full size and credits them) and shots/CREDITS-fotos.txt.
Downloads are cached in build/shots-hd-cache/.

usage: python tools/build_shots_hd.py
"""
import io
import json
import math
import re
import sys
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from enrich_catalog import ZMAP  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SITE = 'https://jeanropke.github.io/GTAVIMap/'
MEDIA = 'https://map-tiles.b-cdn.net/'  # GTAVIMap's media host for paths under media/
RADIUS = 30.0
SIZE = (1280, 720)
GTADB = 'https://raw.githubusercontent.com/rolux/gtadb.org/main/map/'
PLACE_KINDS = {'shop', 'food', 'hotel', 'transport', 'civic', 'leisure', 'building', 'safehouse', 'bank', 'store',
               'smash', 'payday', 'fence'}
CACHE = ROOT / 'build' / 'shots-hd-cache'
OUT = ROOT / 'assets' / 'TekilaMap-fotos-hd.zip'


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'TekilaMap-build', 'Referer': SITE})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def gv_markers():
    """(category, marker key, x, y, screenshot path) for every GTAVIMap marker with a picture."""
    found = []

    def walk(o, cat):
        if isinstance(o, dict):
            if isinstance(o.get('markers'), list):
                cat = o.get('key', cat)
            if 'x' in o and 'y' in o and o.get('screenshot'):
                shot = o['screenshot']
                if isinstance(shot, str) and shot.strip().startswith('['):
                    shot = json.loads(shot)
                if isinstance(shot, list):
                    shot = next((s for s in shot if isinstance(s, str) and s.strip()), '')
                if shot:
                    found.append((cat, o.get('key', ''), float(o['x']), float(o['y']), shot.strip()))
            for v in o.values():
                walk(v, cat)
        elif isinstance(o, list):
            for v in o:
                walk(v, cat)

    for ds in json.loads(get(SITE + 'data/datasets.json'))['datasets']:
        try:
            walk(json.loads(get(SITE + ds['path'])), ds['id'])
        except Exception as e:  # one broken dataset must not stop the rest
            print('skip', ds['path'], e)
    return found


def catalog_points():
    src = (ROOT / 'src' / 'catalog.inc').read_text(encoding='utf-8')
    kinds_sec = src.split('#ifdef TEKILA_KINDS')[1].split('#endif')[0]
    kind_keys = re.findall(r'^\{"([a-z0-9-]+)", ', kinds_sec, re.M)
    body = src.split('#ifdef TEKILA_POINTS\n')[1].split('#endif')[0]
    rx = re.compile(r'^\{"([^"]+)", "(?:[^"\\]|\\.)*", (\d+), (?:"(?:[^"\\]|\\.)*", ){3}(-?[\d.]+)f, (-?[\d.]+)f,', re.M)
    return [(pid, kind_keys[int(k)], float(x), float(y)) for pid, k, x, y in rx.findall(body)]


def assign(markers, points):
    """point id -> screenshot path."""
    ids = {p[0] for p in points}
    out, used = {}, set()
    for cat, key, x, y, shot in markers:
        if 'gtavimap-' + key in ids:
            out['gtavimap-' + key] = shot
            used.add(shot)
    pairs = []
    for cat, key, x, y, shot in markers:
        if shot in used:
            continue
        for pid, kind, px, py in points:
            if pid in out or kind not in ZMAP or not re.fullmatch(ZMAP[kind], cat):
                continue
            d = math.hypot(px - x, py - y)
            if d <= RADIUS:
                pairs.append((d, pid, shot))
    for d, pid, shot in sorted(pairs):
        if pid not in out and shot not in used:
            out[pid] = shot
            used.add(shot)
    return out


def gtadb_landmarks():
    """(landmark id, x, y) for every GTA VI landmark that has an in-game photo; same units as the game."""
    data = json.loads(get(GTADB + 'data/6/landmarks.json'))
    # The photo folder is too big for the contents API (1000 entries max): list it through the git tree.
    tree = json.loads(get('https://api.github.com/repos/rolux/gtadb.org/git/trees/main:map/photos/6'))
    photos = {e['path'].split(',')[0] for e in tree['tree'] if e['path'].endswith(',ig.jpg')}
    return [(k, float(v[1][0]), float(v[1][1])) for k, v in data.items()
            if k in photos and isinstance(v, list) and len(v) > 1 and v[1]]


def big_local_shots():
    """Ids whose own picture in the local Open GTA 6 Map packs is larger than the usual 320x180."""
    big = set()
    for pack in sorted((ROOT / 'assets').glob('TekilaMap-fotos-[0-9]*.zip')):
        with zipfile.ZipFile(pack) as z:
            for name in z.namelist():
                if name.endswith('.jpg') and Image.open(io.BytesIO(z.read(name))).size[0] > 320:
                    big.add(Path(name).stem)
    return big


def opengta6_big(points):
    """point id -> Open GTA 6 Map screenshot path, for its pictures stored larger than 320x180 (CC BY 4.0).
    The local packs keep them at 640 px at most; the originals are fetched again here."""
    ids = {p[0] for p in points}
    tree = json.loads(get('https://api.github.com/repos/fbritoferreira/gta6/git/trees/HEAD:public/screenshots'))
    out = {}
    for e in tree['tree']:
        stem = Path(e['path']).stem
        pid = stem[5:] if stem.startswith('gta6-') else stem
        if e.get('size', 0) > 40000 and pid in ids:
            out[pid] = 'screenshots/' + e['path']
    return out


def assign_gtadb(landmarks, points, taken):
    """point id -> landmark photo path, for place points without a picture yet."""
    out = {}
    taken = set(taken) | big_local_shots()  # the spot's own picture beats a nearby building's
    for pid, kind, px, py in points:
        if pid in taken or kind not in PLACE_KINDS or pid.startswith('bus-stop'):  # a stop is not a building
            continue
        best = None
        for lid, x, y in landmarks:
            d = math.hypot(px - x, py - y)
            if d <= RADIUS and (best is None or d < best[0]):
                best = (d, lid)
        if best:
            out[pid] = f'photos/6/{best[1]},ig.jpg'
    return out


def fetch(shot):
    CACHE.mkdir(parents=True, exist_ok=True)
    if shot.startswith('photos/'):
        f, url = CACHE / ('gtadb-' + Path(shot).name.replace(',', '_')), GTADB + shot
    elif shot.startswith('screenshots/'):
        f, url = CACHE / ('og6-' + Path(shot).name), 'https://gta6.fbritoferreira.com/' + shot
    else:
        f, url = CACHE / Path(shot).name, (MEDIA if shot.startswith('media/') else SITE) + shot
    if not f.exists():
        f.write_bytes(get(url))
    return f


def to_hd(im):
    """Centre crop to 16:9, then 1280x720."""
    w, h = im.size
    if abs(w * 9 - h * 16) > max(w, h) // 100:
        cw, ch = (w, w * 9 // 16) if w * 9 <= h * 16 else (h * 16 // 9, h)
        im = im.crop(((w - cw) // 2, (h - ch) // 2, (w - cw) // 2 + cw, (h - ch) // 2 + ch))
    return im if im.size == SIZE else im.resize(SIZE, Image.LANCZOS)


# Tekila Launcher refuses mod downloads over 256 MB (MAX_MOD_BYTES): the whole release zip must stay below it.
QUALITY = 70


CREDITS = (
    'Fotos dos locais (as demais, 320x180, sao do Open GTA 6 Map):\n'
    '- GTAVIMap (jeanropke), https://jeanropke.github.io/GTAVIMap/ - reduzidas para 1280x720.\n'
    '- Open GTA 6 Map (fbritoferreira), https://gta6.fbritoferreira.com - CC BY 4.0 - '
    'cortadas em 16:9 e redimensionadas para 1280x720.\n'
    '- GTADB.ORG and contributors, https://map.gtadb.org - CC BY 4.0, '
    'https://creativecommons.org/licenses/by/4.0/ - cortadas em 16:9 e redimensionadas para 1280x720.\n'
    'As licencas acima cobrem o trabalho de cada projeto, nao o jogo: as imagens do jogo sao (c) Rockstar Games.\n'
    'Projeto de fa, nao afiliado a Rockstar Games ou Take-Two.\n')


def main():
    points = catalog_points()
    markers = gv_markers()
    chosen = {pid: ('gtavimap', shot) for pid, shot in assign(markers, points).items()}
    print(f'{len(markers)} GTAVIMap pictures, {len(chosen)} tied to Tekila points')
    own = {pid: s for pid, s in opengta6_big(points).items() if pid not in chosen}
    with ThreadPoolExecutor(8) as pool:
        sizes = dict(zip(own, pool.map(lambda s: Image.open(fetch(s)).size[0], own.values())))
    own = {pid: s for pid, s in own.items() if sizes[pid] >= SIZE[0]}
    chosen.update({pid: ('opengta6', s) for pid, s in own.items()})
    print(f'{len(own)} Open GTA 6 Map pictures at 1280 px or more')
    landmarks = gtadb_landmarks()
    extra = assign_gtadb(landmarks, points, chosen)
    chosen.update({pid: ('gtadb', shot) for pid, shot in extra.items()})
    print(f'{len(landmarks)} GTADB.ORG landmark photos, {len(extra)} given to place points')
    with ThreadPoolExecutor(8) as pool:
        files = dict(zip(chosen, pool.map(fetch, (s for _, s in chosen.values()))))
    with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_STORED) as z:
        for pid, f in sorted(files.items()):
            buf = io.BytesIO()
            to_hd(Image.open(f).convert('RGB')).save(buf, 'JPEG', quality=QUALITY, optimize=True, progressive=True)
            z.writestr(f'shots/{pid}.jpg', buf.getvalue())
        z.writestr('shots/hd.txt', ''.join(f'{pid} {chosen[pid][0]}\n' for pid in sorted(files)))
        z.writestr('shots/CREDITS-fotos.txt', CREDITS)
    print(f'wrote {OUT} ({OUT.stat().st_size // 1024 // 1024} MB)')


if __name__ == '__main__':
    main()
