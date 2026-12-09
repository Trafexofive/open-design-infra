# atelier

Self-hosted infinite-canvas design workspace and agent harness for a bespoke clothing brand. Sketch, generate, curate, then ship a spec to the sewer.

No cloud, no framework, no build step. Stdlib Python backend, vanilla JS frontend. Server-authoritative state: every mutation is a typed command appended to a SQLite event log; the UI, the agent, and curl all speak the same HTTP/JSON API.

> Status: P0–P5 implemented and verified (47 unit tests + Playwright browser QA). Image generation verified live against OpenRouter (chat-modalities mode). See docs/plan/AGENDA.md and docs/architecture/.

## The loop

reference / prompt → variants → curate → garment spec → tech pack → sewer

Generated images drive taste decisions. They are never the spec. The structured garment spec card is the source of truth.

## Run

    make run            # python3 server.py → http://127.0.0.1:8787
    make test           # unit tests
    make check          # tests + import + JS syntax

Or with Docker: make setup (creates infra/env/.dev.env from the template — fill in keys), then make up.

Python 3 stdlib only. No venv or dependencies needed. Keys come from the environment only; set them in your shell or an env file (mode 600). Never commit them.

| Env | Default | Purpose |
|---|---|---|
| `AGENT_BASE_URL` / `AGENT_API_KEY` / `AGENT_MODEL` | opencode.ai go endpoint / `OPENCODE_GO_API_KEY` / `deepseek-v4.1-flash` | Agent loop chat model |
| `VISION_BASE_URL` / `VISION_API_KEY` / `VISION_MODEL` | opencode.ai go endpoint / `OPENCODE_GO_API_KEY` / `gemini-4-argon` | Image describe/critique |
| `IMAGEGEN_BASE_URL` / `IMAGEGEN_API_KEY` / `IMAGEGEN_MODEL` | openrouter.ai / `OPENROUTER_API_KEY` / `google/gemini-3.1-flash-image` | Image generation |
| `IMAGEGEN_MODE` | `chat` | `chat` (chat/completions + modalities) or `images` (/images/generations) |
| `GEN_MAX_PER_RUN` / `GEN_MAX_CALLS_PER_DAY` / `GEN_MAX_SPEND_PER_DAY` | 4 / 120 / 0 (off) | Spend caps |
| `ATELIER_HOST` / `ATELIER_PORT` | 127.0.0.1 / 8787 | Bind |
| `ATELIER_DATA` | ./data | Board and asset storage |
| `ATELIER_TOKEN` | empty | Bearer token gate for /api/* (empty = open, localhost only) |

Each endpoint group also accepts `_TIMEOUT` and `_EXTRA_HEADERS` (JSON). opencode.ai hosts get an automatic `x-opencode-session` header.

## Data layout

    data/
      atelier.db          event log (source of truth) + runs + counters
      board.json          materialized snapshot of the main board
      boards.json         workspace display names
      boards/<id>/        extra workspaces (own atelier.db + board.json)
      assets/<id>.<ext>   uploaded and generated images (+ <id>.json provenance sidecars)
      gen_cache/<sha>.json  generation hash cache (identical calls are free)

Back up `data/` (or `make backup`). That is the whole workspace.

## Using it

| Key / gesture | Action |
|---|---|
| G / N / F / S / P / I | Generate card / Note / Garment flat / Sketch / Palette / Image (also paste or drop) |
| Ctrl+K | Command palette (incl. Ask agent…, Boards…, Batch generate…, Export tech pack) |
| Ctrl+Z / Ctrl+Shift+Z | Undo / redo (server-side, per actor) |
| Ctrl+D / Del | Duplicate selected / Delete selected |
| Ctrl+F | Search (dims non-matching cards) |
| M | Toggle minimap |
| Shift+click | Multi-select; drag a selected header moves the group |
| Right-click card / canvas | Card actions (duplicate, pin, kill, fork, re-roll) / create note or spec at that point |
| Double-click empty canvas | New note there |
| Wheel / drag empty space | Zoom (anchored at cursor) / pan. Cards snap to edges |

**Workspaces:** switch in the toolbar (top center) or manage (⚙): create, rename, duplicate, export (self-contained JSON archive), import, delete. Each board is isolated; assets are shared.

**Reference workflow:** mark image cards **ref**, then run a Generate card — refs are sent to the image model as vision input. Generated images land right of the gen card with provenance (prompt/model/refs/run) stored; **fork** prefills a new gen card from provenance, **re-roll** re-runs it.

**Agent:** Ctrl+K → "Ask agent…" → describe the goal. Cheap board ops apply immediately (undoable, cards marked ⚙ and grouped in a collapsed frame); image generation is proposed as a gen card with an estimated cost — a human clicks Generate to spend. Cancel anytime; "Agent runs…" shows the full tool log per run.

**Sketch → img** and **Garment flat → img** render a card to a real image usable as a reference. This is the path for "I draw it, the model renders it."

**Tech pack:** fill a garment spec card (measurements with grading, BOM, trims, construction notes, panel callouts), pin the chosen flats, then Ctrl+K → "Export tech pack" for a print-clean HTML page to hand to the sewer.

## HTTP API

JSON over HTTP. The UI, the agent, and curl share these endpoints. Board selection: `X-Atelier-Board` header or `?board=<id>`.

| Method | Path | Returns |
|---|---|---|
| GET | / | index.html |
| GET | /api/config | public endpoint config (no secrets) |
| GET | /api/board | board snapshot {items, view, rev} |
| GET | /api/scene | compact scene graph (agent board.read) |
| GET | /api/commands | command registry with JSON schemas |
| GET | /api/tools | commands + board tools as OpenAI tool schemas |
| POST | /api/cmd {type, payload} | apply command → {rev, result} |
| POST | /api/undo · /api/redo | {ok} |
| GET | /api/events?rev=N | SSE event stream |
| POST | /api/upload (raw image) | {url} |
| POST | /api/gen {prompt, refs[], n, model} | synchronous generate (curl/testing) |
| POST | /api/vision {assets[], prompt} | {text, usage} |
| GET | /api/runs · /api/runs/<id> | generation runs |
| POST | /api/agent/run {goal} | {run, queued}; GET /api/agent/runs[/<id>] for status/log; POST .../<id>/cancel |
| GET/POST/PATCH/DELETE | /api/boards[/<id>[/duplicate|/export|/archive]] · POST /api/boards/import | workspace CRUD |
| GET | /api/techpack?board= | print-clean HTML tech pack |
| GET | /assets/<name> | image bytes |

Commands: `card.create/update/move/resize/delete`, `board.clear`, `view.set`, `gen.run`, `gen.batch`.

    curl -s localhost:8787/api/cmd -H 'Content-Type: application/json' \
      -d '{"type":"card.create","payload":{"card":{"type":"note","title":"hi"}}}'
    curl -s localhost:8787/api/gen -H 'Content-Type: application/json' \
      -d '{"prompt":"oversized charcoal boxy tee, flat lay, studio light","n":2}'

Generation verified live with `google/gemini-3.1-flash-lite-image` via OpenRouter chat-modalities (~$0.03/image). Identical (prompt, refs, model, n) calls hit the hash cache and cost nothing.

## Deploy (Arch)

systemd unit and SSE-safe Nginx snippet live in infra/systemd/ and infra/nginx/. Keep the token empty only on localhost/WireGuard. Docker: `make setup && make up` (compose in infra/, env from infra/env/.env.template).

## Docs

- docs/architecture/ARCHITECTURE.md — data model, commands, event schema, config, endpoints
- docs/architecture/DECISIONS.md — what was decided and why
- docs/plan/AGENDA.md — roadmap status
- docs/process/GITFLOW.md — branch/commit discipline
- infra/ — compose stacks, env templates, nginx, systemd

## License

TBD (FOSS).
