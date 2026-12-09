# AGENDA

Strict order. Finish and verify each phase before starting the next. A phase is done when it has been run for real, not when the code is written.

Legend: `[ ]` todo · `[~]` in progress · `[x]` done · `[!]` blocked

## P0 — Verify and harden generation

- [x] Run `/api/gen` against a real key; fix parsing to match what the provider actually returns (verified live: flash-lite-image, one image $0.0336, sidecar + cost recorded)
- [x] Config switch: chat-modalities mode vs `/images/generations` mode
- [x] Provenance sidecar per generated image (`assets/<id>.json`: prompt, model, refs, params, timestamp, parent gen card)
- [x] Surface provider errors verbatim in the UI
- [x] Per-run and daily call/spend caps in config
- [x] Hash cache keyed on (prompt, refs, model, n) so identical calls cost nothing
- [x] Split config into `AGENT_*`, `VISION_*`, `IMAGEGEN_*` (base URL, key, model each)

## P1 — Command bus + event log (harness spine)

- [x] Server-authoritative state; typed commands (`card.create`, `card.update`, `card.move`, `card.resize`, `card.delete`, `gen.run`, `view.set`, ...)
- [x] JSON schema per command; `GET /api/commands` returns the registry
- [x] SQLite event log with monotonic revision
- [x] SSE stream so multiple clients stay in sync
- [x] Undo/redo on the log, per actor (human vs agent), agent actions individually undoable
- [x] UI sends commands only; no direct state mutation anywhere
- [x] `GET /api/board` kept as snapshot load
- [x] Tests for the command bus and event log (stdlib `unittest`)

## P2 — Agent loop

- [x] Tool-calling loop against the `AGENT_*` endpoint
- [x] Tools = command registry + `board.read` (compact scene graph, no base64) + `image.describe` / `image.critique` (via `VISION_*`) + `gen.run` + `layout.arrange` + `board.search`
- [x] Autonomy: cheap ops apply immediately and are undoable; spend ops propose-then-approve with cost shown (est. from last run of same model)
- [x] Background batch runs land in a collapsed frame for later curation (gen.batch + Batch generate dialog)
- [x] Agent presence on canvas: marked cards, live status, cancel, openable run log
- [x] Runs persisted (prompt, tool calls, results, tokens/cost)
- [x] Taste signals read from the board (pin/kill, notes, palettes via board.read + system prompt); never finalizes a spec without a human pin (prompt-enforced)
- [x] Entry points: prompt field in Ctrl+K, and `POST /api/agent/run` for external callers

## P3 — Curation tools

- [x] Pin / kill on any card
- [x] Compare view (A/B, side by side, synced zoom)
- [x] Variant strips (frame cards show image-child thumbnails when expanded)
- [x] Re-roll and fork from a generated image (prefill gen card from stored provenance)
- [x] Multi-select, group move/delete
- [x] Snapping
- [x] Frames / sections
- [x] Minimap
- [x] Board search (Ctrl+F)

## P4 — Spec and tech pack

- [x] Measurement table with size grading (spec card + tech pack)
- [x] Fabric / trim BOM with yardage (spec card + tech pack)
- [x] Construction notes (spec card + tech pack)
- [x] Front/back flats with panel callouts (garment flip view; spec panels list in tech pack)
- [x] Server-side print-clean HTML tech pack (chosen flats, references, palette, measurements, notes)
- [ ] First real prototype handed to the sewer

Out of scope: full pattern-drafting CAD. Flats + measurements + notes is the target.

## P5 — Multi-board and ops

- [x] Board list/switcher, duplicate board
- [x] Import/export board as a single archive
- [x] Bearer-token auth via env
- [x] systemd unit + Nginx snippet in repo
- [x] SSE-safe Nginx config (`proxy_buffering off`)

## P6 — Later (do not start unprompted)

- [ ] Lookbook
- [ ] Product-page mocks
- [ ] Ad-creative variants

## Known issues

- Generation unverified against a live provider
- Whole-board PUT is last-writer-wins (blocks the agent; fixed by P1)
- Undo is client-local snapshots only
- No provenance on generated images
- No auth (localhost / WireGuard only)
- No tests

## Rules

- Stdlib-first backend. New dependency needs a one-line justification in `DECISIONS.md`.
- Vanilla JS, no build step.
- No MCP. HTTP/JSON only.
- Secrets via env only, never in board JSON or on disk.
- The human owns taste. The agent proposes, the human pins.
- Update `ARCHITECTURE.md` and `DECISIONS.md` as phases land.

## P6 — Product surface (in progress)

- [x] Dashboard / homescreen (workspace cards, quick actions, landing on load; Home key)
- [x] Settings panel (generation defaults, accent color, provider/spend status; /api/settings persisted)
- [x] Sewing schematic card + expandable pattern-piece editor (pieces, points, seam allowance, measurement grid)
- [x] Timeline / history panel (event log viewer)
- [x] Template & fabric library (save/insert/delete; fabric kind)
- [ ] Board templates / collections
- [x] Color & palette tools (harmony modes + extract-from-image)

## v2 — Next.js rebuild (in progress)

- [x] Phase A: Next.js + TS + Zustand + design tokens; board loads via API/SSE; command palette; inspector
- [ ] Phase B: real pattern editor (Bezier, seam allowance, notches, grainline, labels, on-fold)
- [ ] Phase C: measurements + grading (size run / card set)
- [ ] Phase D: export (print-at-scale PDF, SVG, DXF)
- [ ] Phase E: marker/nesting + optional 3D
