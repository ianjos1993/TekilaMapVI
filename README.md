# Tekila Map VI

Mapa completo de Leonida dentro do GTA VI (VODKA + ScriptHook VI). A tecla **Home** abre um mapa em tela cheia com
mais de 8.800 pontos em 55 categorias, nomes de regiões e bairros, busca, marcas e GPS no mapa do jogo, e controle
do que você já coletou.

**Sincronização com o jogo (0.3.0):** o mod lê do jogo em execução quais coletáveis o save carregado já tem
(`_COLLECTABLE_GET_NUM_FOUND`, só leitura, a cada ~5 s), inclusive os coletados antes de instalar o mod. Pontos com
vínculo verificado são marcados sozinhos; os outros são aprendidos quando você os coleta, ou marcados à mão.

## Para jogadores

Baixe o `TekilaMap-Setup-<versão>.exe` (ou o `.zip` manual) da página de releases e siga o instalador.
O guia de uso está em [`assets/TekilaMap/LEIA-ME.txt`](assets/) (também instalado junto com o mod).

Requisitos: GTA VI com VODKA e ScriptHook VI. Só modo história.

## Para desenvolver

| Arquivo | O que faz |
| --- | --- |
| `src/main.cpp` | O plugin (`tekila_map.asi`) |
| `src/catalog.inc` | Pontos, categorias, pinos e nomes de regiões (gerado) |
| `data/catalog-source.inc` | Catálogo em inglês, saída de `build_catalog.py` |
| `tools/enrich_catalog.py` | Gera `src/catalog.inc`: textos pt-BR, alturas (z) e locais que faltam, do GTAVIMap |
| `tools/i18n/` | Tradução pt-BR (regras + modelo offline da Mozilla); ver o README da pasta |
| `data/i18n/pt-BR.json` | Traduções usadas pelo `enrich_catalog.py` |
| `data/gtavimap/markers.tsv` | Snapshot dos marcadores do GTAVIMap (posição e altura) |
| `src/sync.inc` | Chaves dos coletáveis do jogo e vínculos verificados chave → ponto (gerado) |
| `tools/build_sync.py` | Gera `sync.inc` a partir de `data/` e de `catalog.inc` |
| `data/gta6-hash-database/` | Chaves dos coletáveis (NotHGM/gta6-hash-database, MIT) |
| `data/gtavimap/` | Marcadores do GTAVIMap cujo próprio dado traz a chave do jogo (snapshot) |
| `tools/build_catalog.py` | Gera `catalog.inc` e as imagens a partir do Open GTA 6 Map e do gtadb.org |
| `assets/TekilaMap-assets.zip` | Imagens do mapa, pinos, guia e licenças (gerado) |
| `installer/` | Instalador `.exe` em português (C++/Win32, sem dependências) |
| `build-and-install.bat` / `build-silent.vbs` | Compila e instala no VODKA local (o `.vbs` roda sem janela) |
| `make-release.bat` / `release-silent.vbs` | Gera `dist/` com instalador, `.zip` manual e `SHA256SUMS.txt` |

Requer Visual Studio 2022 Build Tools (C++ e CMake) e um checkout do ScriptHook VI SDK. O caminho do SDK
fica na variável `SHVI_SDK` (padrão definido nos `.bat`). Na primeira compilação o build é configurado sozinho.

Regenerar o catálogo:

```
pip install pillow cairosvg
python tools/build_catalog.py <checkout de fbritoferreira/gta6> <checkout de NoManPlay/gta6-map>
```

Depois do catálogo, gerar textos pt-BR/alturas e a tabela de sincronização:

```
python tools/i18n/translate.py      # só se o catálogo em inglês mudou (veja tools/i18n/README.md)
python tools/enrich_catalog.py
python tools/build_sync.py
```

## Compatibilidade conhecida

- **Tekila Trainer:** carregue o `ScriptHookVI.dll` depois do `tekila-trainer.dll` (ordem de carga do launcher). Na ordem
  inversa o ScriptHook VI para de desenhar, e o mapa abre sem aparecer.
- **PandaMart (phonemod):** não funciona enquanto o ScriptHook VI estiver rodando qualquer plugin (o Tekila Map ou outro).
  O mapa funciona; para usar o PandaMart, desative o Tekila Map naquela sessão.
- **TrueKeys:** com o jogo aberto fora do launcher do VODKA, o `bindings.ini` do VODKA precisa de `Enabled = 0`, senão
  os cliques nos menus falham.

## Autores

- **Andyz0x (Igor)**, clã UnBroken (UnBK): idealização, desenvolvimento, testes no jogo e direção do projeto.
- **Claude (Anthropic) e Codex (OpenAI)**: assistência no desenvolvimento, pesquisa e ferramentas.

## Créditos


Veja [DATA-SOURCES.md](DATA-SOURCES.md). Mapa, pinos e pontos: Open GTA 6 Map (fbritoferreira), CC BY 4.0.
Nomes de regiões e bairros: gtadb.org and all contributors, CC BY 4.0. Ícones: Lucide (ISC).
Chaves dos coletáveis: NotHGM/gta6-hash-database (MIT). Posições verificadas: GTAVIMap por jeanropke.
Projeto de fã, não afiliado à Rockstar Games ou Take-Two.

---

# English

Tekila Map VI is a full-screen map of Leonida for GTA VI on VODKA with ScriptHook VI. Press **Home** to open it. Explore over 8,800 points in 55 categories, search locations, inspect details, set game-map markers and GPS routes, and track collectibles.

## Game synchronization

The mod reads collectible progress from the currently loaded save approximately every five seconds, including items collected before installation. Verified points are marked automatically. Other points can be learned as you collect them or marked manually.

## For players

Download the installer or manual ZIP from [Releases](https://github.com/ianjos1993/TekilaMapVI/releases). See `assets/TekilaMap/LEIA-ME.txt` for the included guide. Requires VODKA and ScriptHook VI. Use in story mode only.

## For developers

- `src/main.cpp` contains the plugin. `src/catalog.inc` and `src/sync.inc` contain generated catalog and synchronization data.
- `tools/build_catalog.py`, `tools/enrich_catalog.py`, and `tools/build_sync.py` generate the catalog, translations and verified links. See `tools/i18n/README.md` for translation tooling.
- `installer/` contains the Win32 installer. `build-and-install.bat` builds and installs locally. `make-release.bat` generates the release files in `dist/`.

Build requirements are Visual Studio 2022 Build Tools with C++ and CMake, and the ScriptHook VI SDK. Set `SHVI_SDK` to the SDK checkout path.

## Known compatibility issues

- **Tekila Trainer:** load `ScriptHookVI.dll` after `tekila-trainer.dll` to avoid the map becoming invisible.
- **PandaMart:** a crash was reproduced with both mods enabled. Disable one before starting the game.
- **TrueKeys:** when launching outside the VODKA launcher, set `Enabled = 0` in VODKA's `bindings.ini` to avoid conflicting menu clicks.

## Development and credits

Developed by **Andyz0x (Igor)** of UnBroken (UnBK), with assistance from **Claude (Anthropic)** and **Codex (OpenAI)**. See [DATA-SOURCES.md](DATA-SOURCES.md) for data and icon credits. This is a fan project and is not affiliated with Rockstar Games or Take-Two.