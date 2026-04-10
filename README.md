# WebScrappingTool

Pipeline de scraping en **3 capas** para investigación sobre IA + contaduría + percepción/uso + redes sociales. Reutilizable para cualquier otro tema cambiando solo los archivos de `config/`.

## Arquitectura

```
Layer 1 — Discovery      sitemaps · RSS · search (SearXNG) · seeds · social
                                       ↓ SQLite urls (pending)
Layer 2 — Fast extract   Scrapy + Trafilatura (HTTP, sin JS)
                                       ↓
Layer 3 — Fallback       Playwright Chromium + Trafilatura (solo si Layer 2 falla)
                                       ↓
                         JSONL (data/raw/) + SQLite state (data/state/state.db)
```

La clave: **Trafilatura corre siempre primero**. Playwright se activa **solo** cuando la extracción HTTP devuelve vacío o el fetch falló. Esto rinde mucho mejor que abrir un navegador en cada URL.

## Instalación

```bash
cd E:/AppScripts/WebScrappingTool
python -m venv .venv
. .venv/Scripts/activate      # PowerShell: .\.venv\Scripts\Activate.ps1
pip install -e .[dev]
playwright install chromium
cp .env.example .env          # edita si quieres SearXNG propio, Reddit UA, etc.
```

## Uso rápido

```bash
# 1) Descubrir URLs para un topic
wscrap discover --topic ai_accounting --sources seeds,feeds,sitemaps,search,social

# 2) Extracción rápida (Trafilatura)
wscrap extract --topic ai_accounting --limit 500

# 3) Fallback Playwright para las que fallaron
wscrap fallback --topic ai_accounting --concurrency 4

# 4) Todo en uno
wscrap run-all --topic ai_accounting

# Estado e inspección
wscrap stats
wscrap export --topic ai_accounting --out data/exports/ai_accounting.jsonl
```

## Añadir un nuevo topic

No toques `src/`. Solo:

1. `config/seeds/<topic>.yaml` — URLs semilla.
2. (Opcional) añade entradas en `config/feeds.yaml`, `config/sitemaps.yaml`, `config/searches.yaml`, `config/seeds/social.yaml` bajo la clave `<topic>:`.
3. `wscrap run-all --topic <topic>`.

## Estructura del proyecto

Ver `src/wscrap/` — modular por capa:
- `discovery/` — una clase por fuente (`SitemapSource`, `FeedSource`, `SearchSource`, `SeedSource`, `RedditSource`, `MastodonSource`, `BlueskySource`, `XSource`).
- `extract/` — helper Trafilatura puro + subproyecto Scrapy con `queue_spider` que consume la cola SQLite.
- `fallback/` — runner Playwright async con semáforo.
- `pipeline/` — dedupe, clean, classify (stubs extensibles).
- `storage/` — esquema SQLite y escritor JSONL.

## Fuera de alcance (fases futuras)

- NLP real / embeddings / clasificación temática avanzada.
- Análisis de sentimiento para "percepción".
- Dashboards pandas / notebooks.
- Dockerfile y orquestación (cron/Airflow).
- Proxies rotativos, anti-captcha.

## Licencia y cortesía

- `ROBOTSTXT_OBEY = True`, autothrottle activo, UA identificable.
- Respeta los TOS de cada sitio; X queda como stub (requiere bearer y tiene TOS restrictivos).
- Uso previsto: investigación académica.
