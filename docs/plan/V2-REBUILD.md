# ATELIER — v2 Rebuild: Context, Research & Plan

> Compaction anchor + single source of truth for the v2 rebuild.
> Verdict on v1: 3/10. Infrastructure solid (56 tests, browser-QA'd); the *product* is weak.

---

## 1. Verdict & direction

v1 = solid backend + weak frontend. The harness (agent loop, generation, command bus) works. What's missing is the product: a genuinely professional design workspace with a real pattern editor and a design system worth opening daily.

Operator's explicit direction:
1. Harness is the CHERRY ON TOP, not the product. The product is the design/pattern workflow.
2. 'Professional-grade editor' was marketing — it must become real (parametric drafting, curves, grading, export).
3. Use a frontend framework — Next.js preferred, Astro acceptable, anything but vanilla JS in one index.html.
4. Make the design better — this is a design tool; it must look/feel like one (Figma/Linear/Miro tier).
5. Keep iterating, build volume, stop 'calling it a day' after one small pass.

Biggest v1 lesson: I shipped thin features and kept asking 'what next'. Backwards. Build the product (professional pattern editor + real design system) as the centerpiece; harness second.

---

## 2. What a professional pattern editor actually is (RESEARCH)

Researched via Wikipedia (pattern making, grading, seam allowance) + Seamly2D GitHub (GPLv3, 7,675 commits C++/Qt) + Valentina. A professional pattern tool is a PARAMETRIC CAD SYSTEM, not a drawing canvas.

### Core concepts
- Parametric drafting (Seamly2D/Valentina model): body measurements feed formulas; formulas derive geometry. Pieces are defined relative to a measurement set. Change a measurement → whole pattern regenerates.
- Multi-size + individual measurement files: standardized size tables (S/M/L) and custom per-client body measurements.

### Pattern piece anatomy (what the editor must model)
- Curves (cubic Bezier with control points) — armholes, necklines, sleeves are curves, never polygons.
- Seam allowance — true geometric offset of the seam line, which VARIES: 1/4 inch (6.4 mm) on curves (neckline, armscye), 5/8 inch (1.5 cm) standard home-sewing, up to 1 inch+ at center back. Curved seams take LESS allowance than straight.
- Notches — alignment marks on seam lines.
- Grainline — arrow showing fabric grain direction.
- Labels — piece name, size, CUT COUNT (cut 2, cut 1 on fold).
- On-fold / symmetry — pieces cut on the fabric fold (mirror).
- Darts, pleats, internal construction lines.

### Grading (confirmed)
- Base size pattern → other sizes via grading increments on a size spec sheet.
- 'Grading will not create shape, but only increase/decrease size of original shape.'
- Output is a CARD SET (oak tag/vinyl) per size for cutting/sewing.
- Grading = point-by-point movement rules (each point moves dx,dy per size step).

### Export / production
- Print-at-scale PDF: A0 plotter + tiled (A4/letter with overlap) + calibration test square so scale is verifiable.
- SVG/DXF for digital cutting machines.
- Marker/nesting: laying pieces on fabric width (with grain alignment) to minimize waste.

### Reference tools
| Tool | Type | Takeaway |
|---|---|---|
| Seamly2D | open-source (GPLv3, C++/Qt) | The parametric model to copy. 7675 commits = years of effort. |
| Valentina | open-source | Parametric drafting + measurement tables. |
| Gerber AccuMark | industry | Grading + marker making + plot output. |
| CLO3D / Browzwear / Optitex / Lectra | commercial | 2D pattern + 3D simulation (3D optional/long-term). |

### Scope reality (honest)
Seamly2D is 7,675 commits. I will NOT replicate it. Realistic target: a genuinely useful parametric pattern editor with this core subset, built incrementally:
1. Bezier curve editing (pieces, not polygons)
2. True seam-allowance offset (per-segment, not centroid-scale)
3. Notches, grainline, labels, cut count, on-fold
4. Measurement library + parametric relationships (measurement → formula → geometry)
5. Grading (base size + point-grade rules → size run)
6. Export: print-at-scale PDF (A0/tiled/test-square), SVG, DXF

---

## 3. Current state — full inventory (KEEP vs REPLACE)

### KEEP: Python backend (solid, tested)
server.py (thin entrypoint) + services/:
- services/config.py — env config. Three independent OpenAI-compatible groups: AGENT_*, VISION_*, IMAGEGEN_* (each _BASE_URL, _API_KEY/_KEY, _MODEL, _TIMEOUT, _EXTRA_HEADERS). Fallback ATELIER_* → OPENROUTER_API_KEY / OPENCODE_GO_API_KEY. IMAGEGEN_MODE = 'chat' (chat/completions + modalities) or 'images' (/images/generations). IMAGEGEN_SIZE. Spend caps GEN_MAX_PER_RUN / GEN_MAX_CALLS_PER_DAY / GEN_MAX_SPEND_PER_DAY. ATELIER_DATA, ATELIER_HOST, ATELIER_PORT, ATELIER_TOKEN.
- services/commands/ — typed command bus (ONLY mutation path). _base.py (registry, decorator, Ctx, CARD_TYPES, DEFAULT_SIZE), cards.py, view.py, gen.py.
- services/store/__init__.py — server-authoritative state: SQLite event log (events, meta, runs, counters, agent_runs), monotonic rev, snapshot, undo/redo via inverse commands, SSE publish, generate_sync, history(), last_cost().
- services/generation/ — _http.py, engine.py (GenerationEngine), vision.py, agent_chat.py.
- services/agent/loop.py — tool-calling agent loop (13 tools), gated gen.run, propose→approve spend.
- services/boards.py — multi-board registry (main at data/, extras at data/boards/<id>/, names in data/boards.json).
- services/settings.py — non-secret prefs → data/settings.json + provider status.
- services/library.py — template/fabric library → data/library.json.
- services/techpack.py — server-side print HTML export.
- services/http/server.py — handler, routing, SSE, main(). NOTE: POST routes go in _post(), DELETE in _delete_board(), PATCH in _patch() — separate methods, not _get().

Endpoints: GET /, /api/config, /api/settings (GET+POST), /api/board, /api/scene, /api/commands, /api/tools, /api/techpack, /api/history, /api/library (GET/POST/DELETE), /api/boards (GET/POST/PATCH/DELETE + /duplicate /export /archive /import), /api/cmd, /api/undo, /api/redo, /api/events (SSE), /api/upload, /api/gen, /api/vision, /api/runs, /api/agent/run, /api/agent/runs[/<id>], .../cancel, /assets/<name>.

Card types: note, image, swatch, garment, sketch, gen, spec, frame, schematic.

Commands: card.create, card.update, card.move, card.resize, card.delete, board.clear, view.set, gen.run, gen.batch, layout.arrange, board.read, board.search, image.describe, image.critique.

Data layout: data/atelier.db (event log), data/board.json (snapshot), data/boards.json, data/settings.json, data/library.json, data/boards/<id>/, data/assets/<id>.<ext> + <id>.json provenance sidecar, data/gen_cache/<sha>.json (hash cache → identical calls free).

### REPLACE: frontend
index.html — one vanilla-JS file (~430 lines). All the clunk, all the silent-failure pain. DELETE it. Rebuild in a framework.

### Provenance / generation facts
- google/gemini-3.1-flash-lite-image = ~$0.0336/image (live-verified), 1024x1024, OpenRouter chat-modalities. Default image model (cheap for volume).
- google/gemini-3.1-flash-image = higher quality option.
- Agent/vision on opencode-go (deepseek-v4.1-flash, gemini-4-argon).

### Git / deploy state
- Repo /home/mlamkadm/repos/active/open-design-infra, branch main, remote git@github.com:Trafexofive/open-design-infra.git (private).
- Tags: p1-command-bus, p5-complete.
- Live container: atelier (project atelier-full), port 8787, data volume open-design-infra_atelier-data (pinned name).
- make up full/atelier (always --build), make run (bare metal), make test, make check, make smoke, make backup.
- infra/: docker-compose.yml, env/.env.template (+ .dev.env gitignored), nginx/, systemd/. services/atelier/Dockerfile.
- Browser QA: tests/browser/qa{1..6}.cjs (Playwright, NODE_PATH=/home/mlamkadm/pi-agent-archive/node_modules, executablePath /usr/bin/chromium).
- Secrets: env-only (OPENROUTER_API_KEY, OPENCODE_GO_API_KEY), never on disk.

---

## 4. Architecture decision

Backend: KEEP Python (command bus, event log, SSE, generation, agent — real tested value). Rewriting in TS/Next throws it away for no gain.

Frontend: REBUILD in Next.js (App Router) + TypeScript + React.
- Why Next.js over Astro: the canvas/pattern editor is a highly interactive SPA, not content. Astro islands are a weak fit (still needs React/Svelte for the editor). Next gives componentization, TS, ecosystem, and the option to collapse Python into API routes later (not now).
- State: Zustand (board, selection, viewport, pieces).
- Canvas: SVG (vector-native — pieces are curves; SVG handles Bezier, scaling, export). Board pan/zoom on a wrapper; optionally react-konva for perf later. Do NOT use DOM divs for the board.
- Communication: existing HTTP/JSON + SSE (/api/events). Board selection via X-Atelier-Board header or ?board= (EventSource can't set headers).
- Deploy: Next.js output standalone in a container, or static-export served by Python. Self-hosted, no cloud. Decide at scaffold time.

Target project structure:
  web/                    # Next.js frontend (new)
    app/ (layout, page, route groups)
    components/ (board, cards, pattern-editor, dialogs, palette...)
    lib/ (api client, store/zustand, geometry/bezier, grading)
    styles/ (design tokens)
  server.py + services/   # Python backend (unchanged, extended)
  infra/                  # compose, env, nginx, systemd (unchanged)

---

## 5. Design system

Reference: Figma / Linear / Miro / Arc. This is a design tool — it must FEEL like one.
- Layout: left rail (layers/collections/pieces), center canvas (board + pattern editor), right inspector (properties of selection), top bar (workspace switcher, tool mode, zoom), command palette (Cmd+K), bottom status bar (rev, zoom, spend).
- Dark theme (default) with proper tokens: bg, surface, border, text, muted, accent, danger. Accent user-configurable (appearance.accent exists).
- Typography: system UI stack, tight hierarchy, tabular numbers for measurements.
- Keyboard-first: every action reachable; command palette is the hub (Linear/Raycast style). No hover-dependent chrome.
- Pattern editor tool palette: select, add-point, add-curve (Bezier), seam-allowance, notch, grainline, label, measure, on-fold. Inspector shows numeric coords/curvature.

---

## 6. Roadmap (phased, build top-down, no stopping to ask)
- Phase A — Scaffold + design system + board: Next.js + TS + Zustand, design tokens, port existing cards (note/image/swatch/garment/sketch/gen/spec/frame) onto SVG board, command palette, left rail / right inspector. Reconnect Python API + SSE. Port dashboard/settings/library/history surfaces.
- Phase B — Pattern editor via FREESEWING (not bespoke): integrate @freesewing/core + design packages; measurements + options UI feeding the parametric engine; render graded SVG with seam allowance/notches/grainline/labels (already proven at /pattern). Do NOT write a CAD engine from scratch.
- Phase C — Measurements + grading via Freesewing: multi-size measurement sets, per-size SVG render (grading is built in), export to print-at-scale PDF.
- Phase D — Export: print-at-scale PDF (A0 + tiled + calibration test square), SVG, DXF.
- Phase E — Marker/nesting + (optional) 3D: fabric-width layout with grain alignment; 3D drape only if it earns its keep.
- Harness (reconnect LAST): agent loop already works against Python API; rewire gen.run proposals into new UI. Not the priority.

---

## 7. Constraints & hard-won lessons (DO NOT REGRESS)

Constraints: self-hosted, no cloud/SaaS, secrets env-only (never board JSON/disk), bare-metal + systemd + nginx (Docker optional), stdlib-first Python, no backend build step, AGENT_*/VISION_*/IMAGEGEN_* independent endpoint groups, image models = taste input (spec is source of truth), keyboard-first, less-is-more.

Failure modes hit in v1 (avoid):
- Silent UI patches: tools.read truncates at 50KB — index.html edits MUST go through bash/python; several patches 'succeeded' but never landed (missing functions/CSS). VERIFY every UI change in a real browser (Playwright), never assume.
- Python str.replace with inline $ or backslash in heredocs → SyntaxError. Use NL.join([...]), line-based edits, or tools.write full files.
- [hidden] CSS: elements with display:flex override the hidden attribute → add [hidden]{display:none!important}.
- SSE own-command echoes arriving before fetch resolves clobber local state → debounce reloads.
- add() dedupe by server id (add/load race).
- Docker --project-directory . breaks relative compose paths — don't pass it.
- POST routes in _get() never fire — routes go in method-specific dispatchers.
- Keydown: e.key.toLowerCase() means check 'home' not 'Home'.
- Makefile up must always --build or deploys silently ship stale code.
- MCP --env must be a pi flag before --, or write env object in mcp.json; key should be a VAR reference not inline.

Env keys (OpenRouter ~$5.16 remaining; opencode-go funded): treat spend as scarce; no speculative generation calls.

---

## 8. Immediate next actions (for the resume)
1. Scaffold web/ Next.js + TS + Zustand + design tokens; wire to Python API/SSE (Phase A).
2. Build the real pattern editor (Phase B) — Bezier, seam offset, notches, grainline, labels, grading. This is the product.
3. Export (Phase D) before fancy UI polish — print-at-scale is what a sewer actually needs.
4. Reconnect the agent loop last.

Not started / deferred: 3D simulation, marker auto-nesting (manual layout first), multi-user auth beyond bearer token.
