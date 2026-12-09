# DECISIONS

Short dated entries: what and why. Append; never rewrite history. A future
agent session starts here, not from chat.

## 2026-12-08 — Modular services/ split

Split the flat services/*.py into subpackages: commands/, store/, generation/,
http/. Transport (http) links the domain pieces; commands and generation never
import the store or the HTTP layer. Why: the operator asked for decoupled
micro/mid services in separate folders, reusable and organized; this also keeps
the command registry and provider layer independently testable.

## 2026-12-08 — SQLite event log as source of truth

Server-authoritative state. Every mutation is a typed command appended to a
SQLite event log with a monotonic revision. board.json is just a materialized
snapshot written on each commit for fast /api/board and crash recovery; state is
rebuilt by replaying the log. Why: fixes the v0 last-writer-wins clobber and
gives undo/lineage/agent-sync a single spine.

## 2026-12-08 — Undo/redo = inverse-command append + persisted rev stacks

Undo applies an event's stored inverse commands and records that as an undo
event; redo reapplies the forward. The undo/redo navigation is two rev lists
(undo_stack, redo_stack) persisted in the meta table. undo/redo events are not
themselves undoable (they carry forward/inverse so the chain stays complete but
never re-enters the stack). Why: undo operates on the log (durable, survives
restart) and agent actions become individually human-undoable.

## 2026-12-08 — Replayable payloads, per-card move/resize events

The applied column stores normalized payloads, not raw request bodies, so replay
and redo are idempotent (card.create keeps its resolved id). card.move and
card.resize emit one event per card with absolute coordinates, so a multi-card
drag is a list of individually undoable events. Why: without this, replaying a
move crashed on the missing ids field, and redo of a create minted a new id.

## 2026-12-08 — Provider defaults and the opencode-go finding

Defaults: AGENT and VISION point at opencode.ai (deepseek-v4.1-flash and
gemini-4-argon, OPENCODE_GO_API_KEY); IMAGEGEN points at OpenRouter
(google/gemini-3.1-flash-image, OPENROUTER_API_KEY). opencode.ai hosts get an
automatic x-opencode-session header. Why: opencode-go has text LLMs and a
vision model (gemini-4-argon: image/video/audio in, text out) but NO image
generation model. Image generation only exists on OpenRouter, which requires a
$1.00 minimum balance for image output (wallet currently ~$0.16).

## 2026-12-08 — gen.run async, /api/gen sync

gen.run records a run and returns immediately; generated images arrive as
card.create events over SSE (gen.complete ends the run). /api/gen stays
synchronous for curl/testing and creates no cards. Why: generation takes tens of
seconds, the agent needs a non-blocking spend path, and curl users want a
blocking one.

## 2026-12-08 — Provenance sidecar + meta.gen

Each generated asset gets assets/<id>.json (prompt, model, refs, params, ts,
parent, cache_key, usage); the image card also carries meta.gen. Why: lineage
for re-roll/fork (P3) and audit; the sidecar is the durable record, the card
meta is the canvas pointer.

## 2026-12-08 — Starter note seeded server-side

The single deletable starter note is created by the store on first boot via the
command bus (actor system, undoable), not by client code. Why: keeps the UI free
of any state mutation outside the command path.

## 2026-12-08 — P0 generation blocked on provider balance

The chat-modalities and /images/generations adapters, hash cache, caps, and
sidecars are written but UNVERIFIED against a live image provider. Blocked:
OpenRouter image output needs $1.00+ (have $0.16); dashscope image endpoints
return 404/denied; opencode-go has no image model. One-command test once funded:
ATELIER_API_KEY=sk-or-... python -c "from services.generation import GenerationEngine; from services.config import CFG; print(GenerationEngine(CFG).generate('boxy jacket flat', [], 1, None))".

## 2026-12-08 — x-opencode-session is required

opencode-go returns 403/1010 (Cloudflare) without a User-Agent and a
400 MissingSessionID without x-opencode-session. Both are injected
automatically for opencode.ai hosts. Why: discovered by live probe; without it
every AGENT/VISION call against opencode-go fails.


## 2026-12-08 — Agent loop built, gen.run gated at the loop

The tool-calling loop (services/agent/loop.py) runs against AGENT_* with 13 tools (command registry + board.read + board.search + image.describe/critique + layout.arrange). Cheap board ops apply immediately as undoable events attributed to the agent; gen.run is intercepted as a proposal and never auto-spends — the human approves spend, which is the taste authority boundary. Runs persist to agent_runs (goal, tool calls, results, tokens/cost). Why: this is the harness spine the whole product hangs off; spend is the one thing the agent must never decide alone.

## 2026-12-08 — Cancel, frame cards, run-log viewer

Agent runs can be cancelled mid-loop (cancelled flag checked each step; POST /api/agent/runs/<id>/cancel). Each run's created cards are grouped into a collapsed frame card (data.children, data.collapsed) so agent output lands in one curatable container instead of scattering. The Ctrl+K dialog gained Run/Cancel/Runs; the Runs dialog shows any run's full tool log. Why: these close the P2 'agent presence on canvas' requirement.

## 2026-12-08 — Curation primitives: pin/kill, multi-select, search

Pin and kill are card.update meta flags (meta.pinned, meta.killed), not new commands, so they ride the existing undo path. This required fixing card.update's meta inverse: keys added by a meta merge were previously un-undoable, so absent keys now go into a shared remove list that pops from both data and meta. Multi-select is a client-side Set (shift+click toggles, drag a selected header moves the whole group, Delete removes all). Ctrl+F dims non-matching cards and pans to the first hit. Why: these are the lowest-friction curate primitives and double as taste signals the agent reads via board.read.

## 2026-12-08 — Multi-board, auth, tech pack, P3 curation

Boards are isolated Stores: the main board lives at data/ (sharing assets and gen_cache), extra boards live at data/boards/<id>/, selected per request via the X-Atelier-Board header or ?board= query (EventSource cannot send headers). Board ops: list/create/duplicate/archive and JSON export/import (self-contained, base64-inlined images). ATELIER_TOKEN gates all /api/* (verified 401/200). Tech pack is server-side print-clean HTML (services/techpack.py) bundling spec measurements, fabrics/trims, notes, pinned flats, references, and palette. P3 curation (pin/kill, multi-select, compare, fork/re-roll, snapping, minimap, search) landed as client-side features on top of the command bus. Why: this closes P3-P5 without new dependencies.

## 2026-12-08 — Workspace CRUD + frontend audit (live QA)

Live browser QA found functions referenced but never defined (compare, minimap, forkGen) and CSS rules that never landed (#ctx, #mm, #cmp), because earlier patches replaced strings that did not match. Fixed by inserting verified blocks and adding the missing style rules in one extra <style> block; [hidden] display overrides added for #cmp/#mm/#ctx. Workspaces are now first-class: visible switcher in the toolbar, manage dialog with create/rename/duplicate/export/import/delete, display names persisted in data/boards.json, export returns raw JSON (not double-encoded). Right-click cards for duplicate/delete/pin/kill/fork; right-click canvas or double-click empty space creates at that point. Switching boards closes the old EventSource and rebinds. Verified with Playwright (Chromium): switcher populates, note create, context-menu duplicate, workspace create + switch preserves per-board cards, zero JS errors.

## 2026-12-08 — P0 verified; P2 autonomy/batch closed; P3/P4 finished; browser QA in repo

Generation verified live against OpenRouter with google/gemini-3.1-flash-image: chat-modalities parsing returns an image, saves the asset + provenance sidecar, and records usage.cost (~$0.0336/image). Hash cache makes identical calls free. Proposal cards now carry est_cost from the last run of the same model (store.last_cost), shown in the UI; gen.batch submits per-prompt runs that land in one collapsed frame, with a Batch generate dialog. Frame cards render image-child thumbnails (variant strips); garment cards gained a front/back flip; spec cards gained a panels field rendered as Panel callouts in the tech pack. Two corruption lessons: tools.read truncates at 50KB so index.html edits must go through bash/python, and several earlier UI patches had silently failed to land (missing functions/CSS) - henceforth every UI change is verified in a real browser. Playwright QA scripts now live in tests/browser/ (qa.cjs workspaces/cards/ctx-menu, qa2.cjs creation/search/minimap/agent dialog) and run green with zero pageerrors. Remaining agenda: P6 (later, unprompted) and the physical prototype hand-off, which is operator-owned.

## 2026-12-09 — Aligned layout/Makefile to house infra pattern (DSS/Substrate)

Studied DeepSearchStack and Substrate: infra/ owns compose stacks + env templates + nginx, services/<name>/ owns its Dockerfile, and the Makefile is the Master Control Program (colored help as default goal, STACK=/service= params, validate-stack/validate-service, env-check from template, up/down/build/rebuild/logs/ps/health/ping/clean/fclean, repo QOL shortcuts at the bottom). Atelier adopted the same shape scaled to one service: infra/docker-compose.yml (+ root include delegate), infra/env/.env.template, infra/nginx + infra/systemd (moved from docs/ops), services/atelier/Dockerfile, scripts/smoke.sh, and a house-style Makefile keeping bare-metal run/test/check targets. The data volume name is pinned to open-design-infra_atelier-data so the operator's already-running container (created from the old root compose) keeps its data across the migration: stop the old project without -v, then make up. Verified: make help, env-check, docker compose config (root delegate), image build + boot + board seed under a throwaway project/port/volume, make check (47 tests).

## 2026-12-09 — Substrate-style positional stack discovery in Makefile

Adopted substrate's goal parsing: make <target> [stack[/service]] (e.g. make up full/atelier, make logs full), max 2 path parts, last stack cached in .make.cache, compose discovery across infra/ and services/ (docker-compose.<stack>.yml, or docker-compose.yml in a dir named <stack>; stack 'full' maps to infra/docker-compose.yml). STACK=/service= params keep working. The dummy %: catch-all only accepts goals consumed as stack/service paths, so typos still error. Verified: dry-run up full/atelier resolves infra/docker-compose.yml + project atelier-full + service atelier; make ps full runs and caches; bogus stack lists available stacks; typo target errors; 47 unit tests green. The operator's live container (old project) was not touched.

## 2026-12-09 — Live container migrated; project-directory gotcha

Migrated the operator's running container from the old root compose (project open-design-infra) to the new layout (make up full/atelier): keys transferred from the old container env into infra/env/.dev.env (values never printed), old project stopped without -v, new stack up on the same pinned volume. Board fingerprint after migration matches before (items/rev/titles hash identical); config shows all endpoint keys set. Gotcha found during migration: substrate's Makefile passes --project-directory . to docker compose, which shifts relative path resolution to the project dir; atelier's compose file uses paths relative to its own location (build context .., env_file ./env/.dev.env), so --project-directory must NOT be passed or the build context escapes the repo. Removed it; build verified.

## 2026-12-09 — Product-first pass: canvas loop over harness

Operator direction: the harness is the cherry on top, not the product; the product is the canvas loop (generate -> compare -> pick). This pass targets that loop's feel and volume economics: toolbar auto-hides until the pointer nears the top (chrome hidden until needed), card tools fade in only on hover/selection, right-click any image -> Generate variant (marks it ref, drops a gen card beside it), double-click a card header zooms to it, 0 fits the board, a pinned tray (bottom-left) holds pinned images for curation, and a first-run hint bar teaches the loop. Default image model switched to google/gemini-3.1-flash-lite-image (~$0.03/img verified) because variant volume is the product's cost center. Two races fixed: add() dedupes by server id (add/load race could mount a card twice), and SSE reloads are debounced 250ms so own-command echoes arriving before the fetch resolves no longer clobber local view state (this was eating zoom-to-card). Verified by tests/browser/qa3.cjs plus qa/qa2 regressions, zero pageerrors, no provider spend.

## 2026-12-09 — Product surface: dashboard, settings, schematic editor

Operator corrected the direction: volume means product surface, not cheaper generation; the harness stays the cherry on top. Added three first-class surfaces: (1) a dashboard/home overlay shown on load (workspace cards with live counts, quick-create actions, agent entry; Home key or ATELIER logo reopens it), (2) a Settings dialog backed by a new /api/settings endpoint — non-secret preferences (generation defaults: model/size/variants, accent color) persist to data/settings.json while secrets and spend caps stay env-only and are surfaced read-only as provider status, and (3) a sewing schematic card type that expands into a full-screen pattern-piece editor: add/rename/delete pieces, click to place vertices and drag them, per-piece fabric color and seam allowance (rendered as an approximate dashed offset), plus a measurement/grading grid and notes. Schematic is a real card type in CARD_TYPES so it rides the command bus and undo path. Gotchas fixed on the way: POST routes must live in _post not _get (the earlier inline POST check never fired), and the Home-key check needed lowercase 'home'. All surfaces verified by tests/browser/qa4.cjs; qa/qa2/qa3 regressions updated to dismiss the home overlay. 50 unit tests green, no spend.

## 2026-12-09 — v2 rebuild: Next.js frontend (Phase A) landed

Per the 3/10 verdict and the V2-REBUILD.md plan, Phase A is shipped: the vanilla-JS index.html is superseded by a Next.js 16 (App Router) + React 19 + TypeScript + Zustand + Tailwind 4 frontend under web/. It delivers a real design system (dark tokens, top bar / left-rail canvas / right inspector / command palette) and a working board that loads cards from the Python backend over HTTP + SSE and creates cards via the command bus. Two backend fixes were required to make the split-frontend work: CORS headers (Access-Control-Allow-Origin + OPTIONS preflight) on the Python handler, and a SQLite concurrency fix (busy_timeout + read-side locking around _max_rev/events_after) because the un-debounced frontend fired concurrent read+write against the single shared connection and hit 'database is locked'. The Python backend is kept as-is (command bus, event log, SSE, generation, agent) — the frontend is a thin client. make check now also builds web/. The pattern editor (Phase B: Bezier curves, seam allowance, notches, grainline, grading) is next. Browser QA in tests/browser/qa7.cjs. 53 unit tests green.

## 2026-12-09 — Don't rebuild the pattern engine: integrate Freesewing

Operator correction: never build from scratch what open source already does well. The 'professional pattern editor' (parametric drafting, Bezier curves, seam allowance, notches, grainline, labels, multi-size grading, print-at-scale SVG) is already solved by Freesewing (@freesewing/core v4.10.2, MIT) — a JS/TS 'patterns as code' library that drafts made-to-measure patterns from measurements and renders graded SVG. Integrated it directly into the Next.js frontend: @freesewing/core + @freesewing/brian (body block) render a real pattern (31 paths, 29 labels, 637x1258mm) at /pattern. Required: serverExternalPackages for the ESM/JSON-import packages, an explicit @freesewing/plugin-transform and @freesewing/config install (v4.10.2 has undeclared deps), a module .d.ts (no types shipped), and dropping Next's cacheComponents flag (incompatible with dynamic routes). Phase B/C is now about wiring Freesewing designs + measurements + grading into the UI, not writing a CAD engine. Same principle applies to everything else: prefer a maintained open-source component over bespoke.