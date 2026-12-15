"""Make src/catalog.inc from data/catalog-source.inc (build_catalog.py, English):

  - texts in pt-BR from data/i18n/pt-BR.json (tools/translate_catalog notes in data/i18n/README.md);
  - heights (z) from GTAVIMap's game-data markers (data/gtavimap/markers.tsv): a point takes the z of the
    nearest marker of the same kind of thing within Z_RADIUS metres; otherwise its height stays unknown
    (zsrc 0) and the plugin measures the ground in game;
  - for the categories the game's progress can be read for, GTAVIMap markers that have no Open GTA 6 Map
    point within ADD_RADIUS metres are added as points of their own (positions from the game's data).

usage: python tools/enrich_catalog.py
"""
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
Z_RADIUS = 30.0
ADD_RADIUS = 30.0

# Tekila kind -> GTAVIMap categories holding the same kind of thing (regular expression).
ZMAP = {
    'flamingo': r'native_cocaine_flamingos', 'card': r'native_cards_.*', 'scoop': r'native_scoop_containers',
    'waink': r'native_waink_.*|native_unique_playlists',
    'magazine': r'native_reading_collectibles|native_tattoo_magazines|native_style_magazines',
    'meditation': r'native_meditations', 'underwater': r'native_underwater_discoveries',
    'kenton': r'native_kenton_relics|native_kentons_treasures', 'playlist': r'native_unique_playlists',
    'hoop': r'native_world_basketball_hoops', 'stunt': r'native_stunt_jumps', 'race': r'racing_.*|native_racing_venue_.*',
    'drone': r'top_fun_drones', 'range': r'native_region_shooting_ranges',
    'arcade': r'native_world_pool_tables|native_world_arcade_machines|native_minigolf_venues',
    'gang': r'native_operation_.*|criminals|additional_illegal_operations', 'bank': r'native_region_banks|big_banks',
    'smash': r'native_.*jewelry_stores.*|native_region_pawn_shops',
    'store': r'native_region_convenience_stores|native_region_liquor_stores',
    'fence': r'native_pay_n_spray|contacts|.*_dropoff', 'kittylab': r'kitty_litter_labs', 'doubloon': r'native_doubloons',
    'watch': r'native_luxury_watches', 'meteorite': r'native_meteorites',
    'treasure': r'native_kentons_treasures|native_kenton_relics|native_doubloons', 'bookswap': r'native_book_swaps',
    'mural': r'native_1010_murals', 'streetart': r'native_ahol_street_art',
    'vehicle': r'standout_vehicles|native_vehicle_spawns|randy_vehicles|moses_vehicles|rental_vehicles',
    'bridge': r'native_under_bridges', 'knife': r'native_knife_flights', 'basejump': r'native_base_jumps',
    'fishing': r'native_fishing_hotspots', 'event': r'random_encounter_.*', 'safe': r'native_keypad_safes',
    'towatm': r'atm_towables', 'payday': r'native_region_payday_loans',
    'easteregg': r'easter_eggs_.*|native_vice_city_portal|native_presidential_bunkers|native_ufo_abduction|'
                 r'native_skunk_ape_mystery|native_moreau_mysteries|grayson_ghost_cat|native_crab_research_station|'
                 r'kirk_effigy|animal_crackers|hit_n_run_vc',
    'other': r'native_wyman_cars|native_vice_city_portal|easter_eggs_ghost_ship|native_kentons_treasures',
    'shop': r'native_world_atms|native_region_electric_chargers|gas_stations|native_classified_.*|native_region_thrift|'
            r'native_hair_beauty|native_tattoos|native_gun_stores|native_mod_shops|native_region_car_washes|native_shops|'
            r'native_region_electronics|native_region_souvenir_swimwear|native_region_formal',
    'food': r'native_region_bars|native_region_cafes_takeout|native_region_food_kiosks|native_region_street_food|'
            r'native_region_fast_food|native_region_clubs|native_region_juice_bars',
    'safehouse': r'garages|purchasable_garages', 'transport': r'native_world_bus_stops|train_stations|ferry_terminals',
    'leisure': r'native_region_gyms|native_golf_courses',
}
ADD_KINDS = {'flamingo', 'card', 'doubloon', 'streetart', 'hoop', 'watch'}

CARD_SETS = {
    'corkers': 'Los Santos Corkers', 'panic': 'Los Santos Panic', 'pounders': 'Los Santos Pounders',
    'narcos': 'Vice City Narcos', 'manatees': 'Vice City Manatees', 'flamingos': 'Vice City Flamingos',
    'clubfutbol': 'Vice City Club de Fútbol', 'wrath': 'Liberty City Wrath', 'swingers': 'Liberty City Swingers',
    'penetrators': 'Liberty City Penetrators', 'jack_of_hearts': 'Jack of Hearts', 'nine1nine': 'Nine1Nine',
    'delights': 'Delights', 'bywrestling': 'Backyard Wrestling', 'hooker': "America's Next Top Hooker",
    'ratface': 'The Legends of Ratface', 'amhero': "Right Wing: America's Hero", 'eduni': 'ED Comics Universe',
}
CARD_PREFIX = {'jack_of_hearts': 'jack_of_hearts', 'clubfutbol': 'futbol', 'bywrestling': 'wrestling', 'hooker': 'top_hooker',
               'amhero': 'americas_hero', 'eduni': 'ed_comics'}
COLORS = [('light_blue', 'Azul-claro'), ('navy_blue', 'Azul-marinho'), ('deep_red', 'Vermelho-escuro'), ('gold', 'Ouro'),
          ('silver', 'Prata'), ('bronze', 'Bronze'), ('standard', 'Padrão'), ('blue', 'Azul'), ('red', 'Vermelho'),
          ('purple', 'Roxo'), ('maroon', 'Bordô'), ('green', 'Verde'), ('pink', 'Rosa'), ('orange', 'Laranja'),
          ('yellow', 'Amarelo'), ('black', 'Preto'), ('white', 'Branco'), ('teal', 'Azul-petróleo')]
ADDED_TYPE = {'flamingo': 'Flamingo de cocaína', 'card': 'Carta colecionável', 'doubloon': 'Dobrão',
              'streetart': 'Arte de rua Ahol', 'hoop': 'Cesta de basquete', 'watch': 'Relógio de luxo'}
ADDED_DESC = ('Local dos dados do jogo (GTAVIMap). Não existe no Open GTA 6 Map; confira a posição no jogo.')


def c_str(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'


def added_name(kind, cat, key):
    words = lambda s: ' '.join(w.capitalize() for w in s.split('_') if w)
    if kind == 'flamingo':
        return 'Flamingo de cocaína'
    if kind == 'doubloon':
        return 'Dobrão de ouro'
    if kind == 'hoop':
        return 'Cesta de basquete'
    if kind == 'streetart':
        return 'Arte de rua Ahol'
    if kind == 'watch':
        return 'Relógio de luxo: ' + words(key.removeprefix('watch_'))
    if kind == 'card':
        team = cat.removeprefix('native_cards_')
        rest = key.removeprefix('card_').removeprefix(CARD_PREFIX.get(team, team) + '_')
        colour = ''
        for en, pt in COLORS:
            if rest.endswith('_' + en):
                rest, colour = rest[:-len(en) - 1], pt
                break
        return 'Carta %s: %s%s' % (CARD_SETS.get(team, words(team)), words(rest), ' (%s)' % colour if colour else '')
    return words(key)


def main():
    src = (ROOT / 'data' / 'catalog-source.inc').read_text(encoding='utf-8')
    kinds_sec = src.split('#ifdef TEKILA_KINDS')[1].split('#endif')[0]
    kinds = re.findall(r'^\{"([a-z0-9-]+)", "(?:[^"\\]|\\.)*", \d, \{[^}]*\}, (\d+)\},$', kinds_sec, re.M)
    kind_keys = [k for k, _ in kinds]
    kind_pin = [int(p) for _, p in kinds]
    head, rest = src.split('#ifdef TEKILA_POINTS\n')
    body, tail = rest.split('#endif', 1)
    rx = re.compile(r'^\{"([^"]+)", "((?:[^"\\]|\\.)*)", (\d+), "((?:[^"\\]|\\.)*)", "((?:[^"\\]|\\.)*)", '
                    r'"((?:[^"\\]|\\.)*)", (-?[\d.]+)f, (-?[\d.]+)f, (\d+)\},$', re.M)
    pts = [list(m) for m in rx.findall(body)]
    tr = json.loads((ROOT / 'data' / 'i18n' / 'pt-BR.json').read_text(encoding='utf-8'))

    gv = []
    for line in (ROOT / 'data' / 'gtavimap' / 'markers.tsv').read_text(encoding='utf-8').splitlines():
        if not line or line.startswith('#'):
            continue
        c, k, x, y, z = line.split('\t')
        if z:
            gv.append((c, k, float(x), float(y), float(z)))
    by_kind = {k: [g for g in gv if re.fullmatch(rx_, g[0])] for k, rx_ in ZMAP.items()}

    out = []
    zfound = 0
    for pid, name, kind, typ, area, desc, x, y, pin in pts:
        kk = kind_keys[int(kind)]
        x, y = float(x), float(y)
        z, zsrc = 0.0, 0
        best = None
        for g in by_kind.get(kk, ()):
            d = math.hypot(g[2] - x, g[3] - y)
            if d <= Z_RADIUS and (best is None or d < best[0]):
                best = (d, g)
        if best:
            z, zsrc = best[1][4], 1
            zfound += 1
        out.append('{"%s", "%s", %s, "%s", "%s", "%s", %.1ff, %.1ff, %.1ff, %d, %s},' % (
            pid, tr['name'].get(name, name), kind, tr['type'].get(typ, typ), area, tr['desc'].get(desc, desc),
            x, y, z, zsrc, pin))

    added = {}
    for kk in sorted(ADD_KINDS):
        k = kind_keys.index(kk)
        mine = [(float(p[6]), float(p[7])) for p in pts if int(p[2]) == k]
        seen = set()
        for c, key, x, y, z in by_kind[kk]:
            if key in seen or any(math.hypot(px - x, py - y) <= ADD_RADIUS for px, py in mine):
                continue
            seen.add(key)
            out.append('{%s, %s, %d, %s, "", %s, %.1ff, %.1ff, %.1ff, 1, %d},' % (
                c_str('gtavimap-' + key), c_str(added_name(kk, c, key)), k, c_str(ADDED_TYPE[kk]), c_str(ADDED_DESC),
                x, y, z, kind_pin[k]))
            added[kk] = added.get(kk, 0) + 1

    header = head.replace('// Do not edit by hand.',
                          '// Do not edit by hand. Made by tools/enrich_catalog.py from data/catalog-source.inc:\n'
                          '// texts in pt-BR, heights and missing positions from GTAVIMap (jeanropke).')
    (ROOT / 'src' / 'catalog.inc').write_text(header + '#ifdef TEKILA_POINTS\n' + '\n'.join(out) + '\n#endif' + tail,
                                              encoding='utf-8')
    print('points', len(pts), 'with game-data height', zfound, 'added', added)


if __name__ == '__main__':
    main()
