# Data sources

## Area and district names

Region and neighbourhood labels are placed at the median position of the landmarks of gtadb.org
("gtadb.org and all contributors", CC BY 4.0), as compiled in [NoManPlay/gta6-map](https://github.com/NoManPlay/gta6-map)
(`public/data/landmarks-cn.json`). Change: only names and median positions are kept.

## Collectible progress sync

- **Collectible keys**: `data/gta6-hash-database/collectibles.tsv` from
  [NotHGM/gta6-hash-database](https://github.com/NotHGM/gta6-hash-database) (MIT, notice in
  `data/gta6-hash-database/LICENSE` and in the installed `LICENSES/`). 1,012 keys: cards, cocaine flamingos, Ahol
  street art, basketball hoops, gold doubloons, magazine styles, luxury watches, magazines, book swaps, Wyman's cars.
- **Verified positions**: `data/gtavimap/verified-collectibles.tsv`, a snapshot (2026-12-14) of
  [GTAVIMap](https://jeanropke.github.io/GTAVIMap/) by jeanropke, keeping only the 432 markers whose own data
  (marker key or screenshot name) contains one of those key hashes. GTAVIMap's terms: "You may reuse the data
  collected by GTAVIMap, subject to the rights of the game's owners." Only data is used, no GTAVIMap code or icons;
  its pictures go only into the HD photo pack (see Location photos).
- `tools/build_sync.py` ties each verified marker to the nearest Open GTA 6 Map point of the same category within
  40 m (one point per key) or adds the GTAVIMap position as a new point. No key is matched by number or order.
- In game the plugin only *reads* `_COLLECTABLE_GET_NUM_FOUND(key)` (ScriptHook VI native table). It never opens,
  decrypts or writes save files. Keys learned in play go to `mods\shvi\TekilaMap\learned.txt`.
- Studied but not used: LootGoblin Tracker (no licence, so none of its code or data is copied) and Save Garage
  (GPL-3.0 with extra terms; its save reader needs the game's AES key, which Tekila Map does not use).

## More keys linked (0.5.0 and 0.5.1)

- **Cards by name** (`tools/card_keys.py`): a card's key is `joaat("collectiblecards" + set + player + colour)`, the
  scheme documented by Save Garage (NotHGM, GPL-3.0; only the documented fact is used, none of its code). It was
  checked against the 240 cards whose key GTAVIMap's data carries (165 rebuilt right, none wrong, the rest not
  resolvable from the name alone) before being applied to the other card points, including the alternative spots
  Open GTA 6 Map lists for the same card.
- **Gang hideout watches**: Save Garage documents, from 115 game-written saves, which luxury-watch key each of eight
  gang hideouts gives (`HIDEOUT_WATCHES` in its collectibles2.py); the hideout names are in gta6-hash-database's
  `gang_operations.tsv`. Each key is tied to the watch point within 60 m of that hideout, skipping points that name
  another watch brand.
- **Cards by entry id (0.5.3)**: LeonidaPedia's collectibles download (https://www.leonidapedia.wiki/downloads/game-data,
  build 1.0.2.1) lists the game's own entry id of each of the 480 cards; every id was checked (joaat(id) == key).
  `tools/card_ids.py` ties a map point to a card only when the point gives the same set, name and variant
  (Standard/Rookie = the regular card; with no variant only if the card has a single entry). Checked first against
  the cards GTAVIMap's data already tied: 276 agree, 2 differ, and both were wrong pairings by distance (two cards
  a few metres apart), now fixed: a card marker is never tied to a point naming another card. LeonidaPedia states
  no licence, so its file stays local (`data/leonidapedia/`, ignored by git) and only the resulting links ship.
  Its placements give positions only for Kenton's treasures; flamingos, hoops, street art, watches and book swaps
  appear there only as menu totals, with no position.
- **Heights**: a point tied to the marker that carries its own key takes that item's z from the game's data.
- **Searched without result** (2026-12-15): gta6help.com map data / gta6-leonida-data (its keys are its own ids,
  not game keys), GTAVIMap (live data, nothing beyond the 432 keyed markers), Save Garage (its map is GTAVIMap's
  data; it marks flamingos as unproven) and gta6-hash-database. None ties the cocaine flamingos, the other hoops,
  street art, watches, magazines or book swaps to a position, so those stay manual or are learned in play.

## Location photos

Pictures of the spots come from the screenshots of Open GTA 6 Map. They are in-game footage owned by Rockstar
Games, which no project's licence covers (Open GTA 6 Map's LICENSE says so). They are kept out of this repository:
`assets/TekilaMap-fotos-*.zip` are packs ignored by git. Since 0.5.6 `make-release.bat` puts them in the installer
and the manual zip, and `build-and-install.bat` extracts them when present.

Those pictures are 320x180. `tools/build_shots_hd.py` makes `assets/TekilaMap-fotos-hd.zip`
from GTAVIMap's own screenshots (2560x1440, kept at 1280x720): a point added from GTAVIMap takes its marker's
picture, any other point the picture of the nearest GTAVIMap marker of the same kind within 30 m. It replaces about
900 of the pictures above (cards, WAiNK scans, flamingos, magazines, Ahol street art, book swaps, murals). This is the
only use of GTAVIMap pictures; they are in-game footage like the others. Open GTA 6 Map's own screenshots that are
1280 px wide or more (82) are taken again at full size, since the packs above keep them at 640 px at most.

The same script adds in-game landmark photos from [GTADB.ORG](https://map.gtadb.org) (`rolux/gtadb.org`,
`map/photos/6/*,ig.jpg`, CC BY 4.0, "GTADB.ORG and contributors") to the points of place categories (shops, food,
hotels, stores, banks, civic buildings and the like; not bus stops) that have no GTAVIMap picture: the nearest
landmark with a photo within 30 m. Changes: cropped to 16:9 around the centre and resized to 1280x720. Landmark
photos show buildings, so they are not used for collectibles. Credit is in the pack (`shots/CREDITS-fotos.txt`), on
the map's credit line and under the enlarged picture.

UI images (`tools/build_ui_assets.py`, in `TekilaMap-assets.zip` under `ui/`): corner pieces and line icons drawn
for Tekila Map, and the Tekila GTA VI logo (the author's own, `assets/brand/tekila-logo.png`).

## Heights, missing positions and translation (0.4.0)

- `data/gtavimap/markers.tsv`: a snapshot of all GTAVIMap markers with position and height (z), and
  `data/gtavimap/texts-pt.tsv` their names and descriptions from GTAVIMap's Portuguese locale, both from
  GTAVIMap's own data files (`tools/fetch_gtavimap.py`; refreshed 2026-12-18) under the same reuse terms as above.
- `tools/enrich_catalog.py` gives a point the z of the nearest GTAVIMap marker of the same kind within 30 m
  (about 5,500 points); the others get their height from the game's ground at run time. GTAVIMap markers
  with no point of the same kind within 30 m are added as points of their own (about 1,400 since 0.5.9: yellow
  boxes, random events, under-the-bridge flights, SCOOP containers, unique weapons, safes and more), with
  GTAVIMap's Portuguese name and description and marked as such on their card. Safes without a description
  take the code text of their GTAVIMap marker. Vehicle spawns are not added.
- Texts are translated to pt-BR by rules (`tools/i18n/i18n_rules.py`) and, for free text, by Mozilla's
  offline English-to-Portuguese Firefox Translations model (Bergamot, MPL-2.0; only its output is shipped).
  Proper names, hashes and ids are kept as they are.

## Category icons

Badges for categories without a hand-drawn pin use [Lucide](https://lucide.dev) icons (ISC), as shipped with Open GTA 6 Map.

## Map, pins and points

Tekila Map's base map tiles, map pins and location records come from **Open GTA 6 Map** by fbritoferreira
([github.com/fbritoferreira/gta6](https://github.com/fbritoferreira/gta6)), licensed
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

Changes made for Tekila Map (`tools/build_catalog.py`): category names translated to Portuguese, map units
converted to game coordinates (`x * 32 - 16384`, `16384 - y * 32`), tiles re-encoded as JPEG and downscaled
(zoom 2 to 256 px; zoom 3 kept at 1024 px since 0.5.9, `tools/build_tiles.py`), pins converted to PNG, and round badges drawn for categories without a pin.
Pin selection follows the source map's own rule (a location's id type, then its category's pin).

The in-game map shows the credit a credit line naming Open GTA 6 Map, gtadb.org, GTAVIMap and gta6-hash-database while it is open,
as the license requires. Locations can be estimates; Tekila Map keeps that caveat on every details card.

Tekila Map is an unofficial fan project, not affiliated with Rockstar Games or Take-Two. It does not copy code
from LeonidaMap, HiddenMapBlips or any other mod.
