# Tradução pt-BR do catálogo

`translate.py` gera `data/i18n/pt-BR.json` a partir de `data/catalog-source.inc`:

1. Tipos, padrões de nomes e termos do jogo: regras próprias em `i18n_rules.py`
   (nomes próprios, marcas, veículos, lugares, hashes e IDs não são traduzidos).
2. Descrições e notas: tradução automática **offline** com o modelo en→pt do Firefox Translations
   (Bergamot, Mozilla, MPL-2.0), via `tr.mjs`. Nomes próprios são protegidos antes e devolvidos depois.
3. Correções de vocabulário pt-BR (glossário em `i18n_rules.py`).

`mt-cache.json` guarda as traduções já feitas, então rodar de novo só traduz o que mudou.

```
cd tools/i18n && mkdir -p mt && cp tr.mjs mt/ && cd mt
npm i @langle/mt-en-pt @browsermt/bergamot-translator
echo {"type":"commonjs"} > node_modules/@browsermt/bergamot-translator/worker/package.json
cd ../../.. && python tools/i18n/translate.py && python tools/enrich_catalog.py && python tools/build_sync.py
```
