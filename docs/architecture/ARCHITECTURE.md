# ARCHITECTURE

atelier: a self-hosted infinite-canvas design workspace that is also an agent
harness. HTTP/JSON only (no MCP), stdlib-first Python backend, vanilla JS
frontend. This file is the source of truth for the data model, commands, event
schema, config, and endpoints.

## Services layout

    services/
      config.py            environment config (AGENT_*, VISION_*, IMAGEGEN_*)
      commands/            typed command registry (the only mutation path)
        _base.py           registry, decorator, Ctx, CommandError, helpers
        cards.py           card.create/update/move/resize/delete, board.clear
        view.py            view.set
        gen.py             gen.run (spend, delegates to the engine)
      store/               server-authoritative state + event log
        __init__.py        Store: SQLite log, apply/undo/redo, snapshot, SSE publish
        migrate.py         v0 board.json migration
      generation/          OpenAI-compatible provider engines
        _http.py           shared HTTP helpers (post, image parsing, refs)
        engine.py          GenerationEngine (chat-modalities + /images modes)
        vision.py          VisionEngine (image -> text)
        agent_chat.py      AgentChat (tool-calling chat for P2)
      http/                transport (the infra glue)
        server.py          handler, routing, SSE, main()
    server.py              thin entrypoint
    atelier/               service packaging (Dockerfile; build context is repo root)
    infra/                 house-style ops layer (mirrors DeepSearchStack/Substrate)
      docker-compose.yml   the stack (root docker-compose.yml delegates via include)
      env/.env.template    all env vars; `make env-check` copies to .dev.env
      nginx/nginx.conf     SSE-safe reverse proxy snippet
      systemd/atelier.service  bare-metal unit
    scripts/smoke.sh       no-spend API smoke test (make smoke)
    Makefile               Master Control Program (make help)

Dependency direction: http -> store/generation -> commands/config. Commands and
generation never import http or store. Config is imported everywhere and reads
env only.

## Data model

Board state (materialized to data/board.json on every commit, rebuilt from the
event log on boot):

    {
      "items": { "<id>": <card> },
      "view":  { "x": 0.0, "y": 0.0, "z": 1.0 },
      "n": 1,
      "seeded": true
    }

items is a dict keyed by string id in insertion order. Card:

    {
      "id": "c<12 hex>",
      "type": "note|image|swatch|garment|sketch|gen|spec",
      "x": 0.0, "y": 0.0, "w": 240, "h": 180,
      "title": "...",
      "data": { },
      "meta": { "created_by": "human|agent", "pinned": false, "killed": false,
                "gen": { "prompt", "model", "refs", "run", "parent", "ts",
                         "cache_key", "cache_hit" } }
    }

data payloads: note {t}, image {src, ref}, swatch {c:[hex]}, garment {kind,
color}, sketch {s:[{c, p:[[x,y],...]}], pen}, gen {p, n, m}, spec (P4).

## Event log (SQLite, data/atelier.db, WAL)

Table events:

    rev       INTEGER PRIMARY KEY AUTOINCREMENT  (monotonic revision)
    ts        REAL
    actor     TEXT                               (human | agent | system)
    name      TEXT                               (command type, or undo/redo)
    payload   TEXT                               (effective normalized payload)
    applied   TEXT                               ([{"type","payload"}] replayable)
    inverse   TEXT                               ([{"type","payload"}] reverse, or NULL)
    kind      TEXT                               (board | spend | view | undo | redo)
    undoable  INTEGER
    undo_of   INTEGER                            (rev this undoes, for undo events)

A command apply emits one or more events; each event is a row whose applied
holds the replayable command(s) and inverse holds the reverse. Replaying all
rows in rev order rebuilds state deterministically.

Other tables: meta (undo_stack, redo_stack as JSON rev lists), runs (generation
runs: prompt, model, n, status, cost, cache_hit), counters (daily caps:
gen:calls:YYYY-MM-DD).

## Undo / redo

Undo pops a rev off undo_stack, applies its inverse commands, records that as an
undo event (undoable=0) and pushes it onto redo_stack. Redo pops redo_stack,
reapplies the forward commands, records a redo event. Both durable across
restart. Agent actions are normal events, so they are individually human-
undoable. view.set is undoable=0 and never enters the stack.

## Commands

All mutations are POST /api/cmd {type, payload}. Registry introspected at
GET /api/commands.

    card.create    card{type,...} -> {id}
    card.update    {id, title?, x?, y?, w?, h?, data?, meta?, remove?}
    card.move      {ids|id, x?,y?|dx?,dy?}
    card.resize    {ids|id, w?,h?|dw?,dh?}
    card.delete    {ids|id}
    board.clear    {}
    view.set       {x,y,z}         (ephemeral, not undoable)
    gen.run        {prompt, refs[], n, model?, parent?, place?} -> {run}

Each command has a JSON schema in the registry and a kind (board/spend/view).

## Config (env only)

Each endpoint group has BASE_URL, API_KEY/KEY, MODEL, TIMEOUT, EXTRA_HEADERS
(JSON). imagegen also has MODE (chat | images) and SIZE.

    AGENT_*      agent loop chat model (text ok)
    VISION_*     image describe/critique
    IMAGEGEN_*   image generation

Defaults (all overridable):

    AGENT    -> opencode.ai/inference/go/openai/v1, deepseek-v4.1-flash, OPENCODE_GO_API_KEY
    VISION   -> opencode.ai/inference/go/openai/v1, gemini-4-argon, OPENCODE_GO_API_KEY
    IMAGEGEN -> openrouter.ai/api/v1, google/gemini-3.1-flash-image, OPENROUTER_API_KEY

opencode.ai hosts get an automatic x-opencode-session header (that gateway
requires it). Caps: GEN_MAX_PER_RUN (4), GEN_MAX_CALLS_PER_DAY (120),
GEN_MAX_SPEND_PER_DAY (0 = off). GEN_CACHE (1) enables hash caching.

Other env: ATELIER_HOST (127.0.0.1), ATELIER_PORT (8787), ATELIER_DATA (./data),
ATELIER_TOKEN (empty = no auth).

## HTTP endpoints

    GET  /                index.html
    GET  /api/config      public config (no secrets)
    GET  /api/board       snapshot {items, view, n, seeded, rev}
    GET  /api/scene       compact scene graph (agent board.read, no image bytes)
    GET  /api/commands    command registry with schemas
    GET  /api/tools       registry + board.read as OpenAI tool schemas
    POST /api/cmd         apply a command -> {rev, result}
    POST /api/undo        -> {ok, ...}
    POST /api/redo        -> {ok, ...}
    GET  /api/events      SSE stream (?rev=N for catch-up)
    POST /api/upload      raw image bytes -> {url}
    POST /api/gen         synchronous generate (curl/testing), no cards
    POST /api/vision      {assets[], prompt} -> {text, usage}
    GET  /api/runs        recent generation runs
    GET  /api/runs/<id>   one run
    GET  /assets/<name>   image bytes (+ <id>.json provenance sidecar)

PUT /api/board returns 410 (whole-board writes are gone; use /api/cmd).

## Generation

Two modes behind IMAGEGEN_MODE:

    chat    POST /chat/completions with modalities ["image","text"]; parse
            message.images[].image_url.url and message.content parts arrays.
    images  POST /images/generations with response_format b64_json; parse
            data[].b64_json / data[].url. No reference images in this mode.

Per generated asset a sidecar assets/<id>.json stores prompt, model, refs,
params, timestamp, parent, cache_key, usage. The card also carries meta.gen.

Hash cache (data/gen_cache/<sha>.json) keyed on (prompt, refs, model, n, size,
mode) makes identical calls free and skips the daily counters.

gen.run is async: it records a run, returns {id}, and generated images land as
card.create events over SSE (gen.complete signals the end). /api/gen is the
synchronous escape hatch for curl.

## Agent (P2 status)

Tool-calling loop built (services/agent/loop.py) against AGENT_*. 13 tools:
command registry + board.read + board.search + image.describe/critique +
layout.arrange. Cheap ops apply immediately (undoable, actor=agent); gen.run
is intercepted as a proposal and never auto-spends. Runs persisted in
agent_runs (goal, tool calls, results, tokens/cost). Entry: POST /api/agent/run
{goal} returns {run, queued}; GET /api/agent/runs and /api/agent/runs/<id> for
status. Agent cards carry meta.created_by=agent and meta.agent_run; POST
/api/agent/runs/<id>/cancel cancels a running loop; a collapsed frame card
(data.children, data.collapsed) groups each run's created cards. The Ctrl+K
dialog has Run/Cancel/Runs; the Runs dialog opens any run's full tool log.
Remaining follow-ups: full propose-then-approve and batch gen frames.

## Verify

    python -m unittest discover -s tests -v
    python server.py
