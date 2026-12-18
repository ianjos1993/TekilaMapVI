"""Build Tekila Map's catalog and map assets from an Open GTA 6 Map checkout.

Source: fbritoferreira/gta6 ("Open GTA 6 Map"), CC BY 4.0.
  https://github.com/fbritoferreira/gta6

Area and district labels: gtadb.org landmarks (CC BY 4.0, "gtadb.org and all contributors"),
as compiled in NoManPlay/gta6-map (public/data/landmarks-cn.json).
Category icons: Lucide (ISC), as shipped in the Open GTA 6 Map checkout (public/icons/*.svg).

Usage:
  python tools/build_catalog.py <path-to-gta6-checkout> <path-to-gta6-map-checkout>

Writes:
  data/catalog-source.inc    kinds, pins and points as C++ initialisers (English; tools/enrich_catalog.py
                             makes src/catalog.inc from it)
  assets/TekilaMap/tiles/... base map tiles as JPEG (zoom 2 at 256 px, zoom 3 at 1024 px, its own size)
  assets/TekilaMap/pins/...  pins as PNG (own badge PNGs for kinds without a pin)
  assets/TekilaMap/CREDITS.txt

Changes from the source: kind names translated to Portuguese, map units converted
to game coordinates, tiles re-encoded and downscaled, badges drawn for kinds
that have no pin image.
"""
import io
import json
import re
import statistics
import sys
from pathlib import Path

import cairosvg

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
GROUPS = ["Collectibles", "Activities", "Crime", "Places", "Other"]
GROUP_PT = ["Colecionáveis", "Atividades", "Crime", "Locais", "Outros"]

KIND_PT = {
    "flamingo": "Flamingos de cocaína", "card": "Cartas colecionáveis", "scoop": "Contêineres SCOOP",
    "waink": "Scans WAiNK", "magazine": "Revistas, livros e HQs", "meditation": "Pontos de meditação",
    "underwater": "Descobertas subaquáticas", "kenton": "Conjuntos Kenton", "playlist": "Playlists únicas",
    "hoop": "Cestas de basquete", "bret": "Alvos do Bret", "stunt": "Acrobacias e saltos",
    "race": "Corridas", "drone": "Contra-relógio de drone", "range": "Estandes de tiro",
    "arcade": "Fliperama, sinuca e minigolfe", "gang": "Operações de gangue", "bank": "Bancos e cofres",
    "smash": "Smash 'n' Grab", "store": "Lojas para assaltar", "fence": "Receptadores e Pay n Spray",
    "kittylab": "Laboratórios Kitty Litter", "loot": "Caixas amarelas", "doubloon": "Dobrões",
    "watch": "Relógios de luxo", "clothing": "Roupas coletáveis", "easteregg": "Segredos e easter eggs",
    "other": "Outros", "package": "Pacotes escondidos", "meteorite": "Meteoritos", "treasure": "Tesouros",
    "bottle": "Mensagens na garrafa", "bookswap": "Trocas de livros", "mural": "Murais 1010",
    "streetart": "Arte de rua Ahol", "vehicle": "Veículos raros", "bridge": "Sob a ponte",
    "knife": "Voos rasantes", "basejump": "Saltos BASE e paraquedas", "fishing": "Pontos de pesca",
    "hunting": "Caça", "event": "Eventos aleatórios", "safe": "Cofres", "towatm": "Caixas eletrônicos rebocáveis",
    "payday": "Empréstimos", "weapon": "Armas", "safehouse": "Esconderijos", "shop": "Lojas e serviços",
    "food": "Comida, bares e clubes", "hotel": "Hotéis", "transport": "Transporte",
    "civic": "Polícia, hospitais e governo", "leisure": "Lazer e esporte", "nature": "Natureza",
    "building": "Prédios e pontos turísticos",
}

# Same pin choice as the source map (src/data.ts, pinFor): a location's type is its id
# without the number; types without a pin borrow a close one, then the kind's pin.
PIN_ALIASES = {
    "comics": "magazine", "cafe-takeout": "street-food", "food-and-drink": "bar",
    "phone-store": "electronics", "parachuting": "base-jump", "gang-compound": "gang-operation",
    "vehicle-mod-shop": "pay-n-spray",
}
KIND_PINS = {
    "card": "collectible-card", "magazine": "magazine", "bookswap": "book-swap", "waink": "waink-curiosity",
    "food": "bar", "transport": "bus-stop", "safehouse": "safehouse", "fence": "fence",
    "loot": "yellow-loot-box", "watch": "luxury-watch", "easteregg": "easter-egg",
    # Tekila Map additions: these kinds have their own hand-drawn pin in the source.
    "scoop": "scoop-container", "kittylab": "kitty-litter-lab", "clothing": "clothing", "streetart": "ahol-street-art",
}


def type_of(item_id: str) -> str:
    return re.sub(r"-\d+$", "", item_id)


def cstr(text: str) -> str:
    text = text.replace("\\", "\\\\").replace('"', '\\"').replace("\r", " ").replace("\n", " ")
    # Split long literals: MSVC limits a single string literal to ~16 KB.
    return '"' + text + '"'


def hex_colour(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def make_badge(path: Path, colour: tuple[int, int, int], letter: str, svg: Path | None = None) -> None:
    """A round badge with a short tail, the same 56x64 footprint as the pins.
    The glyph is the category's Lucide icon when there is one, else its initial."""
    size = (56, 64)
    img = Image.new("RGBA", (size[0] * 4, size[1] * 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx, cy, r = 112, 104, 92
    d.polygon([(cx - 40, cy + 70), (cx + 40, cy + 70), (cx, 250)], fill=(20, 20, 30, 255))
    d.ellipse([cx - r - 8, cy - r - 8, cx + r + 8, cy + r + 8], fill=(20, 20, 30, 255))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=colour + (255,))
    dark = sum(colour) > 450
    ink = "#14141e" if dark else "#ffffff"
    if svg and svg.exists():
        text = re.sub(r"<!--.*?-->", "", svg.read_text(encoding="utf-8"), flags=re.S).replace("currentColor", ink)
        text = text.replace('stroke-width="2"', 'stroke-width="2.4"')
        glyph = Image.open(io.BytesIO(cairosvg.svg2png(bytestring=text.encode(), output_width=118,
                                                       output_height=118))).convert("RGBA")
        img.alpha_composite(glyph, (cx - 59, cy - 59))
    else:
        try:
            font = ImageFont.truetype("DejaVuSans-Bold.ttf", 120)
        except OSError:
            font = ImageFont.load_default(size=120)
        d.text((cx, cy), letter, font=font, anchor="mm", fill=ink)
    img.resize(size, Image.LANCZOS).save(path)


def area_labels(landmarks_path: Path) -> list[tuple[str, float, float, int]]:
    """Area (level 0) and district (level 1) labels at the median of their landmarks."""
    data = json.loads(landmarks_path.read_text(encoding="utf-8"))
    groups: dict[tuple[int, str], list[tuple[float, float]]] = {}
    for l in data["landmarks"]:
        gx, gy = l["coords"]["gx"], l["coords"]["gy"]
        for level, key in ((0, "areaEn"), (1, "districtEn")):
            name = (l.get(key) or "").strip()
            if name and name not in ("Leonida", "Unknown"):
                groups.setdefault((level, name), []).append((gx, gy))
    labels = []
    for (level, name), pts in groups.items():
        if len(pts) < 3:
            continue
        labels.append((name, statistics.median(p[0] for p in pts), statistics.median(p[1] for p in pts), level))
    # A district named like its area would print the same name twice.
    areas = {n for n, _, _, lv in labels if lv == 0}
    return sorted((l for l in labels if not (l[3] == 1 and l[0] in areas)), key=lambda l: (l[3], l[0]))


def main() -> None:
    src = Path(sys.argv[1] if len(sys.argv) > 1 else "../gta6")
    labels_src = Path(sys.argv[2] if len(sys.argv) > 2 else "../gta6-map")
    public = src / "public"
    cats = json.loads((public / "data/categories.json").read_text(encoding="utf-8"))
    locations = json.loads((public / "data/locations.json").read_text(encoding="utf-8"))
    pin_names = set(json.loads((public / "icons/pins/index.json").read_text(encoding="utf-8")))

    assets = ROOT / "assets/TekilaMap"
    (assets / "pins").mkdir(parents=True, exist_ok=True)

    # Which kind most locations of each id type are in (pinFor's "usual").
    tally: dict[str, dict[str, int]] = {}
    for it in locations:
        t = tally.setdefault(type_of(it["id"]), {})
        t[it["kind"]] = t.get(it["kind"], 0) + 1
    usual = {k: max(v, key=v.get) for k, v in tally.items()}

    def pin_for(it) -> str | None:
        t = type_of(it["id"])
        want = PIN_ALIASES.get(t, "collectible-card" if t.startswith("card-") else t)
        if usual.get(t, it["kind"]) == it["kind"] and want in pin_names:
            return want
        fb = KIND_PINS.get(it["kind"])
        return fb if fb in pin_names else None

    kinds = cats["kinds"]
    kind_index = {k["key"]: i for i, k in enumerate(kinds)}
    pins: list[str] = []
    pin_index: dict[str, int] = {}

    def use_pin(name: str) -> int:
        if name not in pin_index:
            pin_index[name] = len(pins)
            pins.append(name)
        return pin_index[name]

    # Every kind gets a default pin: its own pin, else a badge with its Lucide icon.
    kind_pin = []
    for k in kinds:
        own = KIND_PINS.get(k["key"])
        if own in pin_names:
            kind_pin.append(use_pin(own))
        else:
            badge = f"badge-{k['key']}"
            svg = public / "icons" / f"{k['key']}.svg"
            if not svg.exists():
                svg = ROOT / "tools" / "icons" / f"{k['key']}.svg"  # icons drawn for Tekila Map
            make_badge(assets / "pins" / f"{badge}.png", hex_colour(k["colour"]), KIND_PT[k["key"]][0].upper(), svg)
            kind_pin.append(use_pin(badge))

    points = []
    for it in sorted(locations, key=lambda l: (kind_index[l["kind"]], l["name"].lower())):
        p = pin_for(it)
        pin = use_pin(p) if p else kind_pin[kind_index[it["kind"]]]
        gx = it["x"] * 32.0 - 16384.0
        gy = 16384.0 - it["y"] * 32.0
        area = it.get("area") or ""
        points.append((it["id"], it["name"], kind_index[it["kind"]], it.get("type", ""), area,
                       it.get("description", ""), gx, gy, pin))

    for name in pins:
        if name.startswith("badge-"):
            continue
        Image.open(public / "icons/pins" / f"{name}.webp").convert("RGBA").save(assets / "pins" / f"{name}.png")

    out = ["// Generated by tools/build_catalog.py from Open GTA 6 Map (fbritoferreira/gta6), CC BY 4.0.",
           "// Do not edit by hand.", "#ifdef TEKILA_KINDS"]
    for i, k in enumerate(kinds):
        r, g, b = hex_colour(k["colour"])
        out.append(f'{{{cstr(k["key"])}, {cstr(KIND_PT[k["key"]])}, {GROUPS.index(k["group"])}, '
                   f'{{{r}, {g}, {b}, 255}}, {kind_pin[i]}}},')
    out.append("#endif\n#ifdef TEKILA_PINS")
    for name in pins:
        out.append(f'{cstr(name)},')
    out.append("#endif\n#ifdef TEKILA_POINTS")
    for pid, name, kind, typ, area, desc, gx, gy, pin in points:
        out.append(f'{{{cstr(pid)}, {cstr(name)}, {kind}, {cstr(typ)}, {cstr(area)}, {cstr(desc)}, '
                   f'{gx:.1f}f, {gy:.1f}f, {pin}}},')
    out.append("#endif\n#ifdef TEKILA_LABELS")
    labels = area_labels(labels_src / "public/data/landmarks-cn.json")
    for name, gx, gy, level in labels:
        out.append(f'{{{cstr(name)}, {gx:.1f}f, {gy:.1f}f, {level}}},')
    out.append("#endif")
    (ROOT / "data/catalog-source.inc").write_text("\n".join(out) + "\n", encoding="utf-8")

    # Base map tiles: Leaflet CRS.Simple, 4 * 2^z slots across, files <z>,<y>,<x>.webp.
    for theme in ("night", "day"):
        for z, px in ((2, 256), (3, 1024)):
            folder = assets / "tiles" / theme / str(z)
            folder.mkdir(parents=True, exist_ok=True)
            for f in sorted((public / "tiles" / theme / str(z)).glob("*.webp")):
                _, y, x = f.stem.split(",")
                Image.open(f).convert("RGB").resize((px, px), Image.LANCZOS).save(
                    folder / f"{y}_{x}.jpg", quality=86)

    (assets / "CREDITS.txt").write_text(
        "Mapa base, pinos e pontos: Open GTA 6 Map (fbritoferreira/gta6), CC BY 4.0\n"
        "https://github.com/fbritoferreira/gta6  -  https://creativecommons.org/licenses/by/4.0/\n"
        "Nomes de regiões e bairros: gtadb.org and all contributors, CC BY 4.0 (via NoManPlay/gta6-map)\n"
        "Ícones de categoria: Lucide (ISC)\n"
        "Alterações: nomes traduzidos, coordenadas convertidas para o jogo, imagens recodificadas\n"
        "e reduzidas, e ícones próprios para categorias sem pino.\n"
        "Não afiliado à Rockstar Games ou Take-Two.\n", encoding="utf-8")
    print(f"{len(points)} points, {len(kinds)} kinds, {len(pins)} pins, {len(labels)} labels")


if __name__ == "__main__":
    main()
