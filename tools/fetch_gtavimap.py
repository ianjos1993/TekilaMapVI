"""Snapshot GTAVIMap's (jeanropke) game-data markers into data/gtavimap/:

  - markers.tsv: category, marker key, x, y, z (game metres), every marker with a height;
  - texts-pt.tsv: marker key, name, description, from GTAVIMap's Portuguese locale (safe codes and the like).

Terms: "You may reuse the data collected by GTAVIMap, subject to the rights of the game's owners."
usage: python tools/fetch_gtavimap.py
"""
import datetime
import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = 'https://jeanropke.github.io/GTAVIMap/'
OUT = ROOT / 'data' / 'gtavimap'


def get(path):
    req = urllib.request.Request(SITE + path, headers={'User-Agent': 'TekilaMap-build'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode('utf-8'))


def clean(s):
    return ' '.join(str(s).replace('\t', ' ').split())


def main():
    pt = get('locales/pt.json')
    text = lambda key, part: clean(pt.get('base.%s.%s' % (key, part), '')) if key else ''
    rows, texts, seen = [], [], set()

    def walk(o, cat):
        if isinstance(o, dict):
            if isinstance(o.get('markers'), list):
                cat = o.get('key', cat)
            key = o.get('key', '')
            if 'x' in o and 'y' in o and isinstance(o.get('z'), (int, float)) and key and (cat, key) not in seen:
                seen.add((cat, key))
                rows.append('%s\t%s\t%.1f\t%.1f\t%.1f' % (cat, key, o['x'], o['y'], o['z']))
                # A marker without texts of its own (random encounters) takes its category's.
                name = text(o.get('nameI18nKey') or key, 'name') or text(cat, 'name')
                desc = text(o.get('descriptionI18nKey') or key, 'desc') or text(cat, 'desc')
                if name or desc:
                    texts.append('%s\t%s\t%s' % (key, name, desc))
            for v in o.values():
                walk(v, cat)
        elif isinstance(o, list):
            for v in o:
                walk(v, cat)

    for ds in get('data/datasets.json')['datasets']:
        try:
            walk(get(ds['path']), ds['id'])
        except Exception as e:  # one broken dataset must not stop the rest
            print('skip', ds['path'], e)

    day = datetime.date.today().isoformat()
    terms = ('# Source: https://jeanropke.github.io/GTAVIMap/  Terms: "You may reuse the data collected by GTAVIMap, '
             "subject to the rights of the game's owners.\"\n")
    (OUT / 'markers.tsv').write_text(
        '# GTAVIMap (jeanropke) markers, snapshot fetched %s: category, marker key, x, y, z (game metres).\n' % day +
        terms + '\n'.join(rows) + '\n', encoding='utf-8')
    (OUT / 'texts-pt.tsv').write_text(
        '# GTAVIMap (jeanropke) marker texts in Portuguese, snapshot fetched %s: marker key, name, description.\n' % day +
        terms + '\n'.join(sorted(set(texts))) + '\n', encoding='utf-8')
    print(len(rows), 'markers,', len(texts), 'with texts')


if __name__ == '__main__':
    main()
