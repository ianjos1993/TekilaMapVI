"""Make src/catalog.inc from data/catalog-source.inc (build_catalog.py, English):

  - texts in pt-BR from data/i18n/pt-BR.json (tools/translate_catalog notes in data/i18n/README.md);
  - heights (z) from GTAVIMap's game-data markers (data/gtavimap/markers.tsv): a point takes the z of the
    nearest marker of the same kind of thing within Z_RADIUS metres; otherwise its height stays unknown
    (zsrc 0) and the plugin measures the ground in game;
  - GTAVIMap markers of ADD_ORDER kinds that have no point of the same kind within ADD_RADIUS metres are added
    as points of their own (positions from the game's data), named and described from GTAVIMap's Portuguese
    texts (data/gtavimap/texts-pt.tsv, e.g. safe codes) when it has them;
  - a safe without a description takes the text (its code) of the GTAVIMap marker its height came from.

Refresh the GTAVIMap snapshot first with tools/fetch_gtavimap.py.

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
    'flamingo': r'native_cocaine_flamingos', 'card': r'native_cards_.*', 'scoop': r'native_scoop_containers|native_scoop_crates',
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
                 r'kirk_effigy|animal_crackers|hit_n_run_vc|firewatch_logbooks',
    'other': r'native_wyman_cars|native_vice_city_portal|easter_eggs_ghost_ship|native_kentons_treasures',
    'shop': r'native_world_atms|native_region_electric_chargers|gas_stations|native_classified_.*|native_region_thrift|'
            r'native_hair_beauty|native_tattoos|native_gun_stores|native_mod_shops|native_region_car_washes|native_shops|'
            r'native_region_electronics|native_region_souvenir_swimwear|native_region_formal',
    'food': r'native_region_bars|native_region_cafes_takeout|native_region_food_kiosks|native_region_street_food|'
            r'native_region_fast_food|native_region_clubs|native_region_juice_bars',
    'safehouse': r'garages|purchasable_garages', 'transport': r'native_world_bus_stops|train_stations|ferry_terminals',
    'leisure': r'native_region_gyms|native_golf_courses',
    'loot': r'native_yellow_loot_boxes', 'bottle': r'native_messages_in_bottles', 'weapon': r'native_unique_weapons',
}
# Kinds GTAVIMap's missing markers are added to, the more specific first: a marker goes to the first kind of
# this list whose categories hold it. Not added: vehicle (spawns, not places), other, kenton (no points).
ADD_ORDER = ['flamingo', 'card', 'doubloon', 'streetart', 'hoop', 'watch', 'loot', 'bottle', 'weapon', 'safe',
             'scoop', 'playlist', 'waink', 'magazine', 'meditation', 'underwater', 'meteorite', 'treasure', 'bookswap',
             'mural', 'stunt', 'race', 'drone', 'range', 'arcade', 'bridge', 'knife', 'basejump', 'fishing', 'event',
             'easteregg', 'towatm', 'kittylab', 'gang', 'smash', 'store', 'bank', 'payday', 'fence', 'safehouse',
             'transport', 'leisure', 'food', 'shop']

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
              'streetart': 'Arte de rua Ahol', 'hoop': 'Cesta de basquete', 'watch': 'Relógio de luxo',
              'loot': 'Caixa amarela', 'bottle': 'Mensagem na garrafa', 'weapon': 'Arma', 'safe': 'Cofre',
              'scoop': 'Contêiner SCOOP', 'playlist': 'Playlist única', 'waink': 'Scan WAiNK',
              'magazine': 'Revista, livro ou HQ', 'meditation': 'Ponto de meditação', 'underwater': 'Descoberta subaquática',
              'meteorite': 'Meteorito', 'treasure': 'Tesouro', 'bookswap': 'Troca de livros', 'mural': 'Mural 1010',
              'stunt': 'Acrobacia', 'race': 'Corrida', 'drone': 'Contra-relógio de drone', 'range': 'Estande de tiro',
              'arcade': 'Fliperama, sinuca ou minigolfe', 'bridge': 'Sob a ponte', 'knife': 'Voo rasante',
              'basejump': 'Salto BASE', 'fishing': 'Ponto de pesca', 'event': 'Evento aleatório',
              'easteregg': 'Segredo', 'towatm': 'Caixa eletrônico rebocável', 'kittylab': 'Laboratório Kitty Litter',
              'gang': 'Operação de gangue', 'smash': "Smash 'n' Grab", 'store': 'Loja para assaltar', 'bank': 'Banco',
              'payday': 'Empréstimo', 'fence': 'Receptador', 'safehouse': 'Esconderijo', 'transport': 'Transporte',
              'leisure': 'Lazer e esporte', 'food': 'Comida e bebida', 'shop': 'Loja ou serviço'}
# Safe codes published by several guides for a safe the data sources leave without one (point id -> text).
# Store robbery safes keep these codes during the job that sends you there; robbed on your own they get another
# code each time, written on a note or screen nearby. Only codes that two or more guides give are kept.
_RANDOM = ' Fora desse trabalho o código muda: procure-o num bilhete ou tela por perto.'
SAFE_CODES = {
    # 6815: techwiser.com/richardson-jewelry-diamonds-safe-code-gta-6, keengamer.com (Yasmani's jewelry jobs)
    'safe-111': 'No trabalho do anel de diamante (Yasmani): código 6815.' + _RANDOM,
    # 1680: keengamer.com, gta6.dexo.gg (Yasmani's jewelry jobs)
    'safe-163': 'Casa de Empeño, sala dos fundos. No trabalho da Yasmani: código 1680.' + _RANDOM,
    # 5853: gtaplaybook.com, gta6-life.com (Rococo Rich)
    'safe-166': 'Rococo Rich. No trabalho da Yasmani: código 5853.' + _RANDOM + ' Há outro cofre sem código.',
    # 0104: techwiser.com/donovan-banks-co-safe-code-gta-6, followchain.org/gta-6-donovan-banks-safe-code
    'safe-151': 'Donovan Banks & Co. No trabalho da Yasmani: código 0104 (digite o zero).' + _RANDOM,
    # 0502: keengamer.com, metaforge.app/gta-6/gta-6-steal-the-crowex-watch (one guide gives 7880)
    'safe-156': 'Covgari. No trabalho do relógio Crowex (Yasmani): código 0502.' + _RANDOM,
    # 2532: metaforge.app/gta-6/gta-6-yasmanis-necklace-job, keengamer.com
    'safe-149': 'Icegem. No trabalho do colar Fuego (Yasmani): código 2532, também num bilhete na oficina dos fundos.'
                + _RANDOM,
    # 731997: keengamer.com/articles/guides/gta-6-belpoint-yacht-safe-code-and-location, followchain.org,
    # libertycity.net (dexerto.com and techwiser.com give 4242)
    'safe-045': 'Dentro do iate naufragado; a combinação está atrás do quadro: 731997 (alguns guias dão 4242).',
}
ADDED_DESC = ('Local dos dados do jogo (GTAVIMap). Não existe no Open GTA 6 Map; confira a posição no jogo.')


def c_str(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'


def added_name(kind, cat, key):
    words = lambda s: ' '.join(w.capitalize() for w in s.split('_') if w)
    if kind not in ('watch', 'card'):
        return ADDED_TYPE[kind]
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
    texts = {}
    for line in (ROOT / 'data' / 'gtavimap' / 'texts-pt.tsv').read_text(encoding='utf-8').splitlines():
        if line and not line.startswith('#'):
            key, tname, tdesc = (line.split('\t') + ['', ''])[:3]
            texts[key] = (tname, tdesc)

    out = []
    zfound = described = 0
    for pid, name, kind, typ, area, desc, x, y, pin in pts:
        kk = kind_keys[int(kind)]
        x, y = float(x), float(y)
        z, zsrc = 0.0, 0
        best = None
        for g in by_kind.get(kk, ()):
            d = math.hypot(g[2] - x, g[3] - y)
            if d <= Z_RADIUS and (best is None or d < best[0]):
                best = (d, g)
        desc = SAFE_CODES.get(pid) or tr['desc'].get(desc, desc)
        if best:
            z, zsrc = best[1][4], 1
            zfound += 1
            gdesc = texts.get(best[1][1], ('', ''))[1]
            # A safe takes its GTAVIMap code: alone when it has no text, added when its text has no number.
            # Other kinds' texts are not taken: too often a neighbour's.
            if kk == 'safe' and gdesc and (not desc or (re.search(r'\d{4}', gdesc) and not re.search(r'\d{4}', desc))):
                desc = c_str(gdesc if not desc else desc.rstrip('. ') + '. ' + gdesc.split('. ')[0] + '.')[1:-1]
                described += 1
        out.append('{"%s", "%s", %s, "%s", "%s", "%s", %.1ff, %.1ff, %.1ff, %d, %s},' % (
            pid, tr['name'].get(name, name), kind, tr['type'].get(typ, typ), area, desc,
            x, y, z, zsrc, pin))

    added = {}
    seen = set()
    for kk in ADD_ORDER:
        k = kind_keys.index(kk)
        mine = [(float(p[6]), float(p[7])) for p in pts if int(p[2]) == k]
        for c, key, x, y, z in by_kind[kk]:
            if key in seen:
                continue
            seen.add(key)  # a marker goes to its first kind only, added there or not
            if any(math.hypot(px - x, py - y) <= ADD_RADIUS for px, py in mine):
                continue
            tname, tdesc = texts.get(key, ('', ''))
            name = tname if tname and kk not in ('card', 'watch') else added_name(kk, c, key)
            desc = (tdesc + ' ' if tdesc else '') + ADDED_DESC
            out.append('{%s, %s, %d, %s, "", %s, %.1ff, %.1ff, %.1ff, 1, %d},' % (
                c_str('gtavimap-' + key), c_str(name), k, c_str(ADDED_TYPE[kk]), c_str(desc),
                x, y, z, kind_pin[k]))
            added[kk] = added.get(kk, 0) + 1

    header = head.replace('// Do not edit by hand.',
                          '// Do not edit by hand. Made by tools/enrich_catalog.py from data/catalog-source.inc:\n'
                          '// texts in pt-BR, heights and missing positions from GTAVIMap (jeanropke).')
    (ROOT / 'src' / 'catalog.inc').write_text(header + '#ifdef TEKILA_POINTS\n' + '\n'.join(out) + '\n#endif' + tail,
                                              encoding='utf-8')
    print('points', len(pts), 'with game-data height', zfound, 'described from GTAVIMap', described,
          'added', sum(added.values()), added)


if __name__ == '__main__':
    main()
