"""Translate Tekila Map catalog texts to pt-BR.  Writes data/i18n/pt-BR.json:
{"type": {en: pt}, "name": {en: pt}, "desc": {en: pt}}  (keys are the C-escaped catalog strings)."""
import json, re, subprocess, sys, collections
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
MT_DIR = HERE / 'mt'   # npm i @langle/mt-en-pt @browsermt/bergamot-translator here, plus tr.mjs
from i18n_rules import *

exec(open(HERE / 'catalog_reader.py', encoding='utf-8').read())
txt, kinds, P = load_catalog(ROOT / 'data' / 'catalog-source.inc')
kk = [k[0] for k in kinds]


def unesc(s): return s.replace('\\"', '"').replace('\\\\', '\\')


# ---- proper-noun lexicon (protected from machine translation)
labels = re.findall(r'^\{"((?:[^"\\]|\\.)*)", -?[\d.]+f', txt.split('#ifdef TEKILA_LABELS')[1].split('#endif')[0], re.M)
lex = set(unesc(l) for l in labels) | set(unesc(p['area']) for p in P if p['area'])
generic = set(t.lower() for t in TYPE_PT) | {"bar", "cafe", "atm", "police station", "safe", "garage", "hospital", "gym",
                                             "golf", "marina", "station", "airport", "cinema", "pool", "arcade"}
NOUN_KINDS = KEEP_NAME_KINDS | {"weapon", "waink", "other", "underwater"}
for p in P:
    if kk[p['kind']] in NOUN_KINDS:
        n = unesc(p['name'])
        n = re.sub(r' (Stunt Jump|Knife Flight|Base Jump)$', '', n)
        n = re.sub(r'^(Under the Bridge|Hotspot|Kitty Litter Lab|1010 Mural|Robbery Opportunity)\s*[-:]\s*', '', n)
        for part in re.split(r' - |: ', n):
            part = re.sub(r'\s*\(.*\)$', '', part).strip()
            if len(part) >= 4 and part[0].isupper() and part.lower() not in generic and ' ' in part:
                lex.add(part)
lex |= {"WAiNK", "SCOOP", "Kitty Litter", "Vice City", "Leonida", "#NoFlushers", "NoFlushers", "Ahol Sniffs Glue",
        "Albany DriveShaft Devanity", "Ammu-Nation", "Pay 'n' Spray", "Smash 'n' Grab", "BuckMe", "Top Fun Drones",
        "Jason", "Lucia", "Cal", "Boobie", "Raul", "Kenton", "Wyman", "Bret", "Dre'Quan", "Real Dimez", "Brian",
        "Thrillbilly Mud Club", "Sahara Arena", "Domestobot"}
alltext = ' '.join(unesc(p['desc']) + ' ' + unesc(p['name']) for p in P)
lower_words = set(re.findall(r"\b[a-z][a-z'-]+\b", alltext))
for p in P:
    if kk[p['kind']] in ('vehicle', 'weapon'):
        for w in re.findall(r"[A-Z][A-Za-z0-9'-]{3,}", unesc(p['name'])):
            if w.lower() not in lower_words: lex.add(w)
lex = sorted((l for l in lex if l and len(l) >= 3), key=len, reverse=True)
LEX_RX = re.compile(r'(?<![\w#])(' + '|'.join(re.escape(l) for l in lex) + r')(?![\w])')
print('lexicon', len(lex), file=sys.stderr)


def protect(s):
    found = []
    def rep(m):
        found.append(m.group(1)); return 'ZZQ%d' % (len(found) - 1)
    return LEX_RX.sub(rep, s), found


# ---- collect segments
segments = set()
def want(s):
    s = s.strip()
    if s: segments.add(s)

types = sorted(set(p['type'] for p in P))
names = {}
for p in P:
    names.setdefault(p['name'], kk[p['kind']])
descs = sorted(set(p['desc'] for p in P if p['desc']))

def mtg(v, mt):
    v = v.strip()
    if mt is None:
        want(v); return v
    return mt.get(v) or v

def apply_rules(en, kind, mt=None):
    """pt name. With mt=None only collects the segments that need machine translation."""
    for rx, tpl in NAME_RULES:
        m = re.fullmatch(rx, en)
        if not m:
            continue
        out = tpl
        for tag, g in re.findall(r'\{(mt|g|color|obj|sp):(\d)\}', tpl):
            v = m.group(int(g)) or ''
            if tag == 'mt': r = mtg(v, mt)
            elif tag == 'color': r = COLORS.get(v.strip(), v)
            elif tag == 'obj': r = STREETART_OBJ.get(v.strip(), v)
            elif tag == 'sp': r = (' ' + v) if v else ''
            else: r = v
            out = out.replace('{%s:%s}' % (tag, g), r)
        return out
    for pfx in sorted(PREFIXES, key=len, reverse=True):
        m = re.fullmatch(re.escape(pfx) + r'\s*[:\-]\s*(.+)', en)
        if m:
            return PREFIXES[pfx] + ': ' + m.group(1)
    m = re.fullmatch(r'(.+?)(?:\s*\((.+)\))?(\s*#\d+)?', en)
    head, note, num = m.group(1), m.group(2), m.group(3) or ''
    out = HEADS.get(head, head)
    if note:
        # notes are descriptive ("garage", "roof of the gun store"); names in them are protected
        out += ' (' + (NOTES.get(note) or (mtg(note, mt) if re.search(r'\b[a-z]{3,}', note) else note)) + ')'
    return out + num

for en, kind in names.items():
    apply_rules(unesc(en), kind)
for d in descs:
    want(unesc(d))

seg = sorted(segments)
import html, os
def hesc(t): return t.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
prot = [protect(s) for s in seg]
CACHE = str(HERE / 'mt-cache.json')
cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
todo = sorted(set(hesc(p[0]) for p in prot) - set(cache))
print('segments', len(seg), 'to translate', len(todo), file=sys.stderr)
if todo:
    json.dump(todo, open(str(MT_DIR / 'in.json'), 'w'))
    subprocess.run(['node', 'tr.mjs', 'in.json', 'out.json'], cwd=str(MT_DIR), check=True)
    cache.update(json.load(open(str(MT_DIR / 'out.json'))))
    json.dump(cache, open(CACHE, 'w'), ensure_ascii=False)
def clean(src, t):
    t = html.unescape(t)
    # the model sometimes echoes a short input and appends junk ("Tradução", "(tradução)")
    if t.startswith(src) and len(t) > len(src):
        return src
    return re.sub(r'\s*\(?[Tt]radu[çc][ãa]o\)?\s*$', '', t)
raw = {p[0]: clean(p[0], cache.get(hesc(p[0]), p[0])) for p in prot}

def fix(s):
    for rx, rep in GLOSSARY:
        s = re.sub(rx, rep, s)
    return s

MT = {}
failed = 0
for s, (ps, found) in zip(seg, prot):
    t = raw.get(ps, ps)
    ok = True
    for i, f in enumerate(found):
        if ('ZZQ%d' % i) not in t: ok = False; break
    if ok:
        for i in reversed(range(len(found))):
            t = t.replace('ZZQ%d' % i, found[i])
    else:
        failed += 1
        t = None
    MT[s] = fix(t) if t else None
print('placeholder failures', failed, file=sys.stderr)
# retranslate failures without protection
retry = [s for s, t in MT.items() if t is None]
if retry:
    todo2 = [hesc(x) for x in retry if hesc(x) not in cache]
    if todo2:
        json.dump(todo2, open(str(MT_DIR / 'in2.json'), 'w'))
        subprocess.run(['node', 'tr.mjs', 'in2.json', 'out2.json'], cwd=str(MT_DIR), check=True)
        cache.update(json.load(open(str(MT_DIR / 'out2.json'))))
        json.dump(cache, open(CACHE, 'w'), ensure_ascii=False)
    for x in retry: MT[x] = fix(clean(x, cache.get(hesc(x), x)))

def esc(s): return s.replace('\\', '\\\\').replace('"', '\\"')
out = {'type': {}, 'name': {}, 'desc': {}}
for t in types:
    u = unesc(t)
    out['type'][t] = esc(TYPE_PT.get(u) or card_type_pt(u) or u)
for en, kind in names.items():
    pt = apply_rules(unesc(en), kind, MT)
    out['name'][en] = esc(pt if pt else unesc(en))
for d in descs:
    out['desc'][d] = esc(MT.get(unesc(d).strip()) or unesc(d))
json.dump(out, open(ROOT / 'data' / 'i18n' / 'pt-BR.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
print('done', {k: len(v) for k, v in out.items()}, file=sys.stderr)
