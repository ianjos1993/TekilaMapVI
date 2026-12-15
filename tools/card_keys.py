"""Collectible card keys from card names.

The game keys each of its 480 cards as joaat("collectiblecards" + set + player + colour), all lower case, with
no separators (the scheme was worked out and documented by NotHGM's Save Garage). This module only rebuilds
that string from a card's NAME and accepts the result when it is one of the real keys listed in
data/gta6-hash-database/collectibles.tsv. A name can be spelt differently from the game's own short player
name, so several spellings are tried in order (whole name, then single words, then runs of words) and a
spelling is used only when exactly one real key comes out of it. On the 240 cards whose key GTAVIMap's own
data carries, this gives the right key 165 times and a wrong one never.
"""
import re

# GTAVIMap category -> game set
GV_SET = {
    'native_cards_amhero': 'amhero', 'native_cards_bywrestling': 'bywrestling', 'native_cards_clubfutbol': 'clubfutbol',
    'native_cards_corkers': 'corkers', 'native_cards_delights': 'delights', 'native_cards_eduni': 'eduni',
    'native_cards_flamingos': 'flamingos', 'native_cards_hooker': 'hooker', 'native_cards_jack_of_hearts': 'joh',
    'native_cards_manatees': 'manatees', 'native_cards_nine1nine': 'n1n', 'native_cards_narcos': 'narcos',
    'native_cards_panic': 'panic', 'native_cards_penetrators': 'penetrators', 'native_cards_pounders': 'pounders',
    'native_cards_ratface': 'ratface', 'native_cards_swingers': 'swingers', 'native_cards_wrath': 'wrath',
}
# how GTAVIMap starts its marker keys for each category
GV_PREFIX = {'jack_of_hearts': 'jack_of_hearts', 'clubfutbol': 'futbol', 'bywrestling': 'wrestling', 'hooker': 'top_hooker',
             'amhero': 'americas_hero', 'eduni': 'ed_comics', 'nine1nine': 'nine1nine'}
# Open GTA 6 Map card type -> game set
TYPE_SET = {
    'Legends Of Ratface card': 'ratface', 'Right Wing card': 'amhero', 'Delights card': 'delights',
    'Nine1nine card': 'n1n', 'Ed Comics card': 'eduni', 'Jack Of Hearts card': 'joh',
    'Americas Next Top Hooker card': 'hooker', 'Los Santos Corkers card': 'corkers',
    'Liberty City Penetrators card': 'penetrators', 'Vice City Club De Futbol card': 'clubfutbol',
    'Vice City Flamingos card': 'flamingos', 'Vice City Manatees card': 'manatees', 'Liberty City Wrath card': 'wrath',
    'Vice City Narcos card': 'narcos', 'Liberty City Swingers card': 'swingers', 'Los Santos Panic card': 'panic',
    'Backyard Wrestling card': 'bywrestling',
}
COLOURS = ['light_blue', 'navy_blue', 'deep_red', 'gold', 'silver', 'bronze', 'standard', 'blue', 'red', 'purple',
           'maroon', 'green', 'pink', 'orange', 'yellow', 'black', 'white', 'teal']


def joaat(s):
    h = 0
    for c in s.lower().encode():
        h = (h + c) & 0xffffffff
        h = (h + (h << 10)) & 0xffffffff
        h ^= h >> 6
    h = (h + (h << 3)) & 0xffffffff
    h ^= h >> 11
    return (h + (h << 15)) & 0xffffffff


def from_gtavimap(category, marker):
    """(set, player words, colour) from a GTAVIMap card marker, or None."""
    game_set = GV_SET.get(category)
    if not game_set:
        return None
    sub = category.removeprefix('native_cards_')
    rest = marker.removeprefix('card_')
    for p in {GV_PREFIX.get(sub, sub), sub}:
        if rest.startswith(p + '_'):
            rest = rest[len(p) + 1:]
            break
    colour = ''
    for c in COLOURS:
        if rest.endswith('_' + c):
            rest, colour = rest[:-len(c) - 1], c
            break
    return game_set, [w for w in rest.split('_') if w], colour


def from_catalog(name, card_type):
    """(set, player words, colour) from an Open GTA 6 Map card name, or None.
    Names look like "<Set> card: <Player> (<Colour>)" or "<Player> (<Colour>) · <Set> card"."""
    game_set = TYPE_SET.get(card_type)
    if not game_set:
        return None
    m = re.match(r'.*? card: (.+?)(?: \(([A-Za-z ]+)\))?$', name) or \
        re.match(r'(.+?)(?: \(([A-Za-z ]+)\))? · .+ card$', name)
    if not m:
        return None
    player = re.sub(r'[^a-z0-9 ]', '', m.group(1).lower().replace('-', ' '))
    colour = (m.group(2) or '').strip().lower().replace(' ', '_')
    return game_set, [w for w in player.split() if w], colour


def tiers(parsed, real_keys):
    game_set, words, colour = parsed
    colours = {colour, colour.replace('_', '')} if colour else {''}
    if colour == 'standard':
        colours.add('')
    whole = {''.join(words)}
    single = set(words)
    runs = {''.join(words[i:j]) for i in range(len(words)) for j in range(i + 1, len(words) + 1)} - whole - single
    return [{joaat('collectiblecards' + game_set + p + c) for p in group for c in colours} & real_keys
            for group in (whole, single, runs)]


def resolve(names, real_keys):
    """names: {id: parsed}. Returns {id: key} where one spelling gives exactly one real key and that key is not the
    whole-name key of a different card name."""
    whole_owner = {}
    for i, parsed in names.items():
        for h in tiers(parsed, real_keys)[0]:
            whole_owner.setdefault(h, set()).add(tuple(parsed[1]) + (parsed[0], parsed[2]))
    out = {}
    for i, parsed in names.items():
        me = tuple(parsed[1]) + (parsed[0], parsed[2])
        for level, found in enumerate(tiers(parsed, real_keys)):
            if not found:
                continue
            if level > 0:
                found = {h for h in found if not (whole_owner.get(h, set()) - {me})}
            if len(found) == 1:
                out[i] = next(iter(found))
            break
    return out
