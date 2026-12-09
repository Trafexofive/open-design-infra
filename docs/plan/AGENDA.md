# AGENDA

Strict order. Finish and verify each phase before starting the next. A phase is done when it has been run for real, not when the code is written.

Legend: `[ ]` todo · `[~]` in progress · `[x]` done · `[!]` blocked

## P0 — Verify and harden generation

- [!] Run `/api/gen` against a real key; fix parsing to match what the provider actually returns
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
- [~] Autonomy: cheap ops apply immediately and are undoable; spend ops propose-then-approve with cost shown
- [~] Background batch runs land in a collapsed frame for later curation
- [x] Agent presence on canvas: marked cards, live status, cancel, openable run log
- [x] Runs persisted (prompt, tool calls, results, tokens/cost)
- [~] Taste signals read from the board (pin/kill, notes, palettes); never finalizes a spec without a human pin
- [x] Entry points: prompt field in Ctrl+K, and `POST /api/agent/run` for external callers

## P3 — Curation tools

- [x] Pin / kill on any card
- [ ] Compare view (A/B, side by side, synced zoom)
- [ ] Variant strips
- [ ] Re-roll and fork from a generated image (prefill gen card from stored provenance)
- [x] Multi-select, group move/delete
- [ ] Snapping
- [ ] Frames / sections
- [ ] Minimap
- [x] Board search (Ctrl+F)

## P4 — Spec and tech pack

- [ ] Measurement table with size grading
- [ ] Fabric / trim BOM with yardage
- [ ] Construction notes
- [ ] Front/back flats with panel callouts
- [ ] Server-side print-clean HTML/PDF tech pack (chosen flats, references, palette, measurements, notes)
- [ ] First real prototype handed to the sewer

Out of scope: full pattern-drafting CAD. Flats + measurements + notes is the target.

## P5 — Multi-board and ops

- [ ] Board list/switcher, duplicate board
- [ ] Import/export board as a single archive
- [ ] Bearer-token auth via env
- [ ] systemd unit + Nginx snippet in repo
- [ ] SSE-safe Nginx config (`proxy_buffering off`)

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
