# atelier

Self-hosted infinite-canvas design workspace and agent harness for a bespoke clothing brand. Sketch, generate, curate, then ship a spec to the sewer.

No cloud, no framework, no build step. Stdlib Python backend, vanilla JS frontend, boards stored as plain files.

> Status: P0 blocked on image-provider balance, P1 complete (command bus, event log, SSE, tests), P2 started (tool registry + board.read). See docs/architecture/ and docs/plan/AGENDA.md.

## The loop

## Docs

Canonical reference: docs/architecture/ARCHITECTURE.md (data model, commands, event schema, config, endpoints) and docs/architecture/DECISIONS.md (what and why). Roadmap in docs/plan/AGENDA.md, git discipline in docs/process/GITFLOW.md.

```
reference / prompt → variants → curate → garment spec → tech pack → sewer
```

Generated images drive taste decisions. They are never the spec. The structured garment spec is the source of truth (planned, P4).

## Run

```bash
ATELIER_API_KEY=sk-or-... python server.py
# → http://127.0.0.1:8787
```

Python 3 stdlib only. No venv or dependencies.

| Env | Default | Purpose |
|---|---|---|
| `ATELIER_API_KEY` | none | Provider key. Generation is disabled without it. |
| `ATELIER_BASE_URL` | `https://openrouter.ai/api/v1` | Any OpenAI-compatible base URL |
| `ATELIER_MODEL` | `google/gemini-2.5-flash-image` | Default image model. Ids rot, so override per card in the UI. |
| `ATELIER_HOST` | `127.0.0.1` | Bind address |
| `ATELIER_PORT` | `8787` | Port |
| `ATELIER_DATA` | `./data` | Board and asset storage |

Planned: separate `AGENT_*`, `VISION_*` and `IMAGEGEN_*` configs (base URL, key, model each).

## Data layout

```
data/
  board.json        whole-board state (atomic writes)
  assets/<id>.<ext> uploaded and generated images
```

Back up `data/`. That is the whole workspace.

## Using it

| Key | Action |
|---|---|
| `G` | Generate card |
| `N` | Note |
| `F` | Garment flat (tee, hoodie, trousers, jacket) |
| `S` | Sketch |
| `P` | Color palette |
| `I` | Add image (also paste or drop) |
| `Ctrl+K` | Command palette |
| `Ctrl+Z` / `Ctrl+Shift+Z` | Undo / redo |
| `Ctrl+D` | Duplicate selected |
| `Del` | Delete selected |
| Wheel / drag empty space | Zoom / pan |

**Reference workflow:**
1. Add or generate an image card.
2. Click **ref** in its header to mark it as a reference.
3. Run a Generate card. All `ref` images are sent to the model as vision input.

**Sketch → img** and **Garment flat → img** render a card to a real image you can use as a reference. This is the path for "I draw it, the model renders it."

## HTTP API

JSON over HTTP. The UI uses the same endpoints any other client would.

| Method | Path | Body | Returns |
|---|---|---|---|
| GET | `/api/config` | none | `{model, key, base}` |
| GET | `/api/board` | none | board JSON |
| PUT | `/api/board` | board JSON | `{ok}` |
| POST | `/api/upload` | raw bytes, `Content-Type: image/png\|jpeg\|webp` | `{url}` |
| GET | `/assets/<name>` | none | image |
| POST | `/api/gen` | `{prompt, refs:[filenames], n:1-4, model}` | `{assets:[urls], errors:[...]}` |

```bash
curl -s localhost:8787/api/gen -H 'Content-Type: application/json' \
  -d '{"prompt":"oversized charcoal boxy tee, flat lay, studio light","n":2}'
```

Generation calls `{BASE}/chat/completions` with `modalities: ["image","text"]` and reads `message.images`. This is the OpenRouter image-output shape. Providers that expose `/images/generations` need an adapter (see `AGENDA.md`, P0).

## Deploy (Arch, systemd, Nginx)

`/etc/systemd/system/atelier.service`:

```ini
[Unit]
Description=atelier
After=network.target

[Service]
User=atelier
WorkingDirectory=/opt/atelier
EnvironmentFile=/etc/atelier.env
ExecStart=/usr/bin/python /opt/atelier/server.py
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

Nginx location:

```nginx
location / {
    proxy_pass http://127.0.0.1:8787;
    client_max_body_size 40m;
    proxy_read_timeout 300s;
}
```

There is **no auth** yet. Keep it on localhost or behind WireGuard until bearer-token auth lands (P5). Put the API key in `/etc/atelier.env` with mode `600`.

## Known limitations

- Generation untested against a live provider.
- Whole-board `PUT` is last-writer-wins, so a second client will clobber the first. Fixed by the command bus (P1).
- Undo is client-local snapshots only.
- No provenance stored for generated images.
- Single selection, one board, no tests.

## License

TBD (FOSS).
