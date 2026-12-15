"""Card keys from the game's own card entry ids (data/leonidapedia/card-ids.tsv, local file).

Each row is a card entry id whose joaat is the card's key (checked when the file was made), with the
card's set and name. A map point "<Set> card: <Name> (<Variant>)" is matched to an id when:
  * the set and the name are the same (letters and digits only, case ignored), and
  * the variant names the id's own variant: Standard / Rookie / Hotshot Rookie = the regular card ("...reg"),
    a colour or metal = the id ending in it; with no variant, only when that card has a single entry.
Anything else (typos, "Underdog", "Premium", a card the map names differently) stays unmatched.
"""
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / 'data' / 'leonidapedia' / 'card-ids.tsv'
REGULAR = {'standard', 'rookie', 'hotshotrookie', 'regular', 'base'}


def norm(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]', '', s)


def set_norm(s):
    s = norm(s)
    for word in ('the', ):
        if s.startswith(word):
            s = s[len(word):]
    for tail in ('dancers', 'card'):
        if s.endswith(tail):
            s = s[:-len(tail)]
    return s


def load():
    if not FILE.exists():
        return None
    out = []
    for line in FILE.read_text(encoding='utf-8').splitlines():
        if not line or line.startswith('#') or line.startswith('key_hash'):
            continue
        h, cid, cset, name = line.split('\t')
        out.append((int(h, 16), cid, set_norm(cset), norm(name)))
    return out


def parse_point(name, type_):
    """'<Set> card: <Name> (<Variant>)' or '<Name> (<Variant>) · <Set> card' -> (set, name, variant or '')."""
    m = re.match(r'^(.+?) card: (.+?)(?: \(([^)]+)\))?$', name)
    if m:
        return set_norm(m.group(1)), norm(m.group(2)), norm(m.group(3) or '')
    m = re.match(r'^(.+?)(?: \(([^)]+)\))? · (.+?) card$', name)
    if m:
        return set_norm(m.group(3)), norm(m.group(1)), norm(m.group(2) or '')
    return None


def match(rows, point_name, point_type):
    p = parse_point(point_name, point_type)
    if not p:
        return None
    pset, pname, var = p
    cands = [r for r in rows if r[3] == pname and (r[2] == pset or r[2].startswith(pset) or pset.startswith(r[2]))]
    if not cands:
        return None
    if not var:
        return cands[0][0] if len(cands) == 1 else None
    if var in REGULAR:
        hit = [r for r in cands if r[1].endswith('reg')]
    else:
        hit = [r for r in cands if r[1].endswith(var)]
    return hit[0][0] if len(hit) == 1 else None
