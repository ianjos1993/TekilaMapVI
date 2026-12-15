"""Build src/sync.inc: the table Tekila Map uses to read collectible progress from the running game.

Inputs (all in this repository):
  src/catalog.inc                               the map points (Open GTA 6 Map, CC BY 4.0), from build_catalog.py
  data/gta6-hash-database/collectibles.tsv      the game's collectible keys (NotHGM/gta6-hash-database, MIT)
  data/gtavimap/verified-collectibles.tsv       GTAVIMap markers whose own data carries one of those keys

A key is linked to a map point only when the GTAVIMap marker for that point carries the very key hash
(in its marker key or its screenshot name). Nothing is matched by number or order. The marker is tied to the
nearest catalog point of the same kind within LINK_RADIUS metres (one point per key); when there is none, the
GTAVIMap position becomes a new point.

Cards also get their key from their NAME (tools/card_keys.py): the GTAVIMap card markers that carry no key, and
every Open GTA 6 Map card point, including the alternative spots it lists for the same card. Several points can
then share one key. Every other key stays "unknown" until the mod learns it in game.

Eight luxury watches are the loot of a gang hideout. Save Garage (NotHGM, GPL v3; only the facts are used, no code)
documents which watch key each hideout gives, from 115 game-written saves; the hideout names come from
gta6-hash-database's gang_operations.tsv. Those keys are linked to the watch points within HIDEOUT_RADIUS of the
hideout, and only to points whose name does not name another watch brand.

Link sources written to sync.inc: 0 = key in GTAVIMap's data, 1 = GTAVIMap card name, 2 = map card name,
4 = gang hideout watch, 5 = card entry id (3 is the mod's own: learned in game).

Card entry ids (data/leonidapedia/card-ids.tsv, kept local: LeonidaPedia states no licence) are the game's own
ids of the 480 cards, each checked by joaat(id) == key. They name the card a map point shows when the point gives
the set, the name and the variant (tools/card_ids.py), and they keep a GTAVIMap card marker from being tied to a
nearby point that names a different card.

usage: python tools/build_sync.py
"""
import csv
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import card_keys  # noqa: E402
import card_ids  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
LINK_RADIUS = 40.0

# gta6-hash-database category -> (Tekila kind, short Portuguese label)
CATEGORIES = {
    'collectible cards': ('card', 'Cartas colecionáveis'),
    'cocaine flamingos': ('flamingo', 'Flamingos de cocaína'),
    'Ahol street art': ('streetart', 'Arte de rua Ahol'),
    'basketball hoops': ('hoop', 'Cestas de basquete'),
    'gold doubloons': ('doubloon', 'Dobrões de ouro'),
    'magazine styles': ('magazine', 'Revistas de estilo e tatuagem'),
    'luxury watches': ('watch', 'Relógios de luxo'),
    'magazines': ('magazine', 'Revistas'),
    'library book swaps': ('bookswap', 'Trocas de livros'),
}


# (watch key, the hideout's map name, catalog point at the hideout): Save Garage collectibles2.py HIDEOUT_WATCHES
HIDEOUT_WATCHES = (
    ('watchcrowex013', 'Kingpin Bowling', 'gang-operation-004'),
    ('watchcrowex009', 'Palmer Fishing Warehouse', 'gang-operation-011'),
    ('watchcrowex011', 'Leonida Carrier Warehouse', 'gang-operation-028'),
    ('watchblancgiroux011', 'Saber Shipping Facility', 'safe-026'),
    ('watchcrowex005', 'Casa Guardia', 'gang-operation-023'),
    ('watchnovak006', 'Kamar Devon Community Center', 'gang-operation-020'),
    ('watchblancgiroux010', 'Southside Trap House', 'gang-operation-021'),
    ('watchblancgiroux012', 'Watson Bay Safehouse', 'gang-operation-042'),
)
HIDEOUT_RADIUS = 60.0
BRANDS = {'crowex': ('crowex',), 'blancgiroux': ('b&g', 'blanc', 'ark royal'), 'novak': ('novak',)}


TYPE_PT = {'card': 'Carta colecionável', 'flamingo': 'Flamingo de cocaína', 'streetart': 'Arte de rua Ahol',
           'hoop': 'Cesta de basquete', 'doubloon': 'Dobrão', 'magazine': 'Revista', 'watch': 'Relógio de luxo',
           'bookswap': 'Troca de livros'}


def c_str(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'


def read_catalog():
    text = (ROOT / 'src' / 'catalog.inc').read_text(encoding='utf-8')
    kinds = re.findall(r'^\{"([a-z0-9-]+)", "[^"]*", \d, \{[^}]*\}, (\d+)\},$',
                       text.split('#ifdef TEKILA_KINDS')[1].split('#endif')[0], re.M)
    sec = text.split('#ifdef TEKILA_POINTS')[1].split('#endif')[0]
    pts = []
    for m in re.finditer(r'^\{"([^"]+)", "((?:[^"\\]|\\.)*)", (\d+), .*, (-?[\d.]+)f, (-?[\d.]+)f, -?[\d.]+f, \d, \d+\},$', sec, re.M):
        pts.append({'id': m.group(1), 'name': m.group(2), 'kind': int(m.group(3)), 'x': float(m.group(4)),
                    'y': float(m.group(5))})
    return [k for k, _ in kinds], [int(p) for _, p in kinds], pts


def nice_name(name, cat, marker):
    m = re.search(r'(\d+)\D*$', name or '')
    num = int(m.group(1)) if m else None
    if cat == 'gold doubloons':
        return 'Dobrão de ouro #%d' % num
    if cat == 'basketball hoops':
        return 'Cesta de basquete #%d' % num
    if cat == 'Ahol street art':
        return 'Arte de rua Ahol #%03d' % num
    if cat == 'collectible cards':
        words = marker.removeprefix('card_').replace('_', ' ').split()
        return 'Carta: ' + ' '.join(w.capitalize() for w in words)
    if cat == 'magazine styles':
        kind = 'tatuagem' if 'tattoo' in name else 'maquiagem' if 'makeup' in name else 'cabelo'
        return 'Revista (%s %d)' % (kind, num)
    return marker.replace('_', ' ').capitalize()


def main():
    kinds, kind_pins, pts = read_catalog()
    kind_of = {k: i for i, k in enumerate(kinds)}

    keys = []
    for r in csv.DictReader(open(ROOT / 'data' / 'gta6-hash-database' / 'collectibles.tsv', encoding='utf-8'),
                            delimiter='\t'):
        if r['category'] not in CATEGORIES or not re.fullmatch(r'[0-9a-f]{8}', r['key_hash'] or ''):
            continue
        keys.append((int(r['key_hash'], 16), r['name'] or '', r['category']))
    key_index = {h: i for i, (h, _, _) in enumerate(keys)}
    cats = list(CATEGORIES)

    rows = [r + ['0'] for r in csv.reader(open(ROOT / 'data' / 'gtavimap' / 'verified-collectibles.tsv', encoding='utf-8'),
                                  delimiter='\t') if r and not r[0].startswith('#') and r[0] != 'key_hash']
    # GTAVIMap card markers without a key in their data: key from the card's name
    real_cards = {h for h, _, c in keys if c == 'collectible cards'}
    keyed = {r[2] for r in rows}
    gv_cards = {}
    for line in (ROOT / 'data' / 'gtavimap' / 'markers.tsv').read_text(encoding='utf-8').splitlines():
        if not line or line.startswith('#'):
            continue
        cat, marker, x, y, z = line.split('\t')
        if cat.startswith('native_cards_') and marker not in keyed and marker not in gv_cards:
            parsed = card_keys.from_gtavimap(cat, marker)
            if parsed:
                gv_cards[marker] = (parsed, cat, x, y, z)
    taken = {int(r[0], 16) for r in rows}
    by_name = card_keys.resolve({m: v[0] for m, v in gv_cards.items()}, real_cards - taken)
    for marker, h in by_name.items():
        _, cat, x, y, z = gv_cards[marker]
        rows.append(['%08x' % h, cat, marker, x, y, z, '1'])
    # A card marker is never tied to a point whose name resolves to a different card id.
    english = {m.group(1): (m.group(2).replace('\\"', '"'), m.group(3).replace('\\"', '"')) for m in re.finditer(
        r'^\{"([^"]+)", "((?:[^"\\]|\\.)*)", \d+, "((?:[^"\\]|\\.)*)", ',
        (ROOT / 'data' / 'catalog-source.inc').read_text(encoding='utf-8').split('#ifdef TEKILA_POINTS')[1], re.M)}
    id_rows = card_ids.load() or []
    card_of_key = {r[0]: r for r in id_rows}
    point_card = {}
    for pid, (name, type_) in english.items():
        if type_.lower().endswith('card'):
            point_card[pid] = (card_ids.parse_point(name, type_), card_ids.match(id_rows, name, type_))

    def card_fits(pid, h):
        if pid not in point_card or h not in card_of_key:
            return True
        return point_card[pid][1] in (None, h)

    # one-to-one links, shortest distance first
    pairs = []
    markers = []
    for r in rows:
        h = int(r[0], 16)
        if h not in key_index:
            continue
        _, name, cat = keys[key_index[h]]
        k = kind_of[CATEGORIES[cat][0]]
        x, y = float(r[3]), float(r[4])
        mi = len(markers)
        markers.append((h, name, cat, k, r[2], x, y, float(r[5]) if r[5] else 0.0, int(r[6])))
        for pi, p in enumerate(pts):
            if p['kind'] == k and card_fits(p['id'], h):
                d = math.hypot(p['x'] - x, p['y'] - y)
                if d <= LINK_RADIUS:
                    pairs.append((d, mi, pi))
    pairs.sort()
    used_m, used_p, links = set(), set(), []
    exact_z = {}  # point -> the height of the very item in the game's data (the marker carrying its key)
    for d, mi, pi in pairs:
        if mi in used_m or pi in used_p:
            continue
        used_m.add(mi)
        used_p.add(pi)
        links.append((markers[mi][0], pts[pi]['id'], markers[mi][8]))
        exact_z[pts[pi]['id']] = markers[mi][7]
    extra = []
    for mi, (h, name, cat, k, marker, x, y, z, src) in enumerate(markers):
        if mi in used_m:
            continue
        pid = 'gtavimap-%08x' % h
        extra.append((pid, nice_name(name, cat, marker), k, x, y, z))
        links.append((h, pid, src))

    # Map card points still without a key: key from their own name (also the alternative spots of a card).
    source = (ROOT / 'data' / 'catalog-source.inc').read_text(encoding='utf-8').split('#ifdef TEKILA_POINTS')[1]
    linked_points = {pid for _, pid, _ in links}
    names = {}
    for m in re.finditer(r'^\{"([^"]+)", "((?:[^"\\]|\\.)*)", \d+, "((?:[^"\\]|\\.)*)", ', source, re.M):
        if m.group(1) in linked_points:
            continue
        parsed = card_keys.from_catalog(m.group(2).replace('\\"', '"'), m.group(3))
        if parsed:
            names[m.group(1)] = parsed
    for pid, h in card_keys.resolve(names, real_cards).items():
        links.append((h, pid, 2))

    # Card points still without a key: the game's own card entry ids (tools/card_ids.py).
    linked_points = {pid for _, pid, _ in links}
    for pid, (parsed, key) in point_card.items():
        if key is not None and pid not in linked_points and pid in {p['id'] for p in pts}:
            links.append((key, pid, 5))
            linked_points.add(pid)

    # Luxury watches kept in gang hideouts.
    by_id = {p['id']: p for p in pts}
    linked_points = {pid for _, pid, _ in links}
    watch_kind = kind_of['watch']
    for key_name, hideout, anchor in HIDEOUT_WATCHES:
        h = card_keys.joaat(key_name)
        if h not in key_index:
            sys.exit('unknown watch key ' + key_name)
        a = by_id[anchor]
        if hideout.lower() not in a['name'].lower():
            sys.exit('hideout point %s is not %s' % (anchor, hideout))
        brand = next(b for b in BRANDS if key_name.startswith('watch' + b))
        others = [w for b, ws in BRANDS.items() if b != brand for w in ws]
        found = [p for p in pts if p['kind'] == watch_kind and p['id'] not in linked_points
                 and math.hypot(p['x'] - a['x'], p['y'] - a['y']) <= HIDEOUT_RADIUS
                 and not any(w in p['name'].lower() for w in others)]
        if not found:
            print('  no watch point at', hideout)
        for p in found:
            links.append((h, p['id'], 4))
            linked_points.add(p['id'])

    out = ['// Generated by tools/build_sync.py. Do not edit by hand.',
           '// Keys: NotHGM/gta6-hash-database (MIT). Verified positions: GTAVIMap by jeanropke (data reuse terms).']
    out.append('#ifdef TEKILA_SYNC_CATS')
    for c in cats:
        out.append('{%s, %s, %d},' % (c_str(c), c_str(CATEGORIES[c][1]), kind_of[CATEGORIES[c][0]]))
    out.append('#endif')
    out.append('#ifdef TEKILA_SYNC_KEYS')
    for h, name, cat in keys:
        out.append('{0x%08Xu, %s, %d},' % (h, c_str(name), cats.index(cat)))
    out.append('#endif')
    out.append('#ifdef TEKILA_EXTRA_POINTS')
    for pid, name, k, x, y, z in extra:
        out.append('{%s, %s, %d, %s, "", %s, %.1ff, %.1ff, %.1ff, 1, %d},' % (
            c_str(pid), c_str(name), k, c_str(TYPE_PT.get(kinds[k], kinds[k])),
            c_str('Posição: GTAVIMap (jeanropke). Sincroniza com o progresso do jogo.'), x, y, z, kind_pins[k]))
    out.append('#endif')
    out.append('#ifdef TEKILA_SYNC_LINKS')
    for h, pid, src in sorted(links):
        out.append('{0x%08Xu, %s, %d},' % (h, c_str(pid), src))
    out.append('#endif')
    (ROOT / 'src' / 'sync.inc').write_text('\n'.join(out) + '\n', encoding='utf-8')

    # Heights: a point tied to the marker of its own item takes that item's height from the game's data.
    cat_path = ROOT / 'src' / 'catalog.inc'
    text = cat_path.read_text(encoding='utf-8')
    changed = 0

    def fix_z(m):
        nonlocal changed
        z = exact_z.get(m.group(1))
        if z is None or (m.group(4) == '1' and abs(float(m.group(3)) - z) < 0.05):
            return m.group(0)
        changed += 1
        return '%s%.1ff, 1%s' % (m.group(2), z, m.group(5))
    text = re.sub(r'^(?=\{"([^"]+)")(.*, -?[\d.]+f, -?[\d.]+f, )(-?[\d.]+)f, (\d)(, \d+\},)$', fix_z, text, flags=re.M)
    cat_path.write_text(text, encoding='utf-8')
    print('heights from the item itself:', changed, 'points changed')

    by_cat = {}
    for h in {h for h, _, _ in links}:
        c = keys[key_index[h]][2]
        by_cat[c] = by_cat.get(c, 0) + 1
    total = {}
    for _, _, c in keys:
        total[c] = total.get(c, 0) + 1
    print('keys', len(keys), 'point links', len(links), 'new points', len(extra),
          'by source', {s: sum(1 for l in links if l[2] == s) for s in (0, 1, 2, 4, 5)})
    for c in cats:
        print('  %-22s %3d / %3d keys with a map point' % (c, by_cat.get(c, 0), total.get(c, 0)))


if __name__ == '__main__':
    main()
