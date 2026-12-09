"""Server-side print-clean tech pack export (self-contained HTML, no cloud)."""

import base64
import html
from datetime import date

from .config import ASSETS

CSS = """
body{font-family:system-ui,Segoe UI,sans-serif;color:#111;max-width:920px;margin:auto;padding:24px;font-size:13px}
h1{letter-spacing:.12em;font-size:16px;color:#555}
h2{font-size:26px;margin:4px 0}
h3{font-size:15px;text-transform:uppercase;letter-spacing:.06em}
h4{font-size:12px;color:#555;margin:10px 0 4px}
table{border-collapse:collapse;width:100%;margin:6px 0}
th,td{border:1px solid #999;padding:5px 7px;font-size:12px;text-align:left}
th{background:#eee}
.imgs{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:12px}
figure{margin:0}
figure img{width:100%;border:1px solid #ccc;background:#fff}
figcaption{font-size:11px;color:#555;margin-top:3px}
.chip{display:inline-block;min-width:64px;height:26px;border:1px solid #999;margin:3px;font-size:10px;text-align:center;line-height:26px;font-family:monospace}
pre{white-space:pre-wrap;font-size:12px;background:#f6f6f6;padding:8px;border:1px solid #ddd}
.note{margin:8px 0}
.note b{font-size:12px}
.empty{color:#999;font-style:italic}
section{border-top:2px solid #111;margin-top:22px;padding-top:10px}
header{border-bottom:2px solid #111;padding-bottom:10px}
@media print{body{margin:0}section{page-break-inside:avoid}figure{page-break-inside:avoid}}
"""


def _esc(s):
    return html.escape(str(s if s is not None else ""))


def _img_data(name):
    if not name:
        return None
    name = name.split("/")[-1]
    p = ASSETS / name
    if not p.is_file():
        return None
    raw = p.read_bytes()
    mime = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp"}.get(
        p.suffix.lstrip("."), "image/jpeg")
    return "data:%s;base64,%s" % (mime, base64.b64encode(raw).decode())


def _rows(text):
    return [[c.strip() for c in line.split("|")] for line in (text or "").splitlines() if line.strip()]


def _table(headers, rows):
    if not rows:
        return "<p class='empty'>none</p>"
    head = "".join("<th>%s</th>" % _esc(c) for c in headers)
    body = "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % _esc(c) for c in row) for row in rows)
    return "<table><thead><tr>%s</tr></thead><tbody>%s</tbody></table>" % (head, body)


def _measure_table(text):
    rows = _rows(text)
    if not rows:
        return "<p class='empty'>no measurements</p>"
    if len(rows) > 1:
        head, body = rows[0], rows[1:]
    else:
        head, body = ["measure", "value"], rows
    return _table(head, body)


def _figures(cards):
    out = []
    for c in cards:
        d = _img_data((c.get("data") or {}).get("src"))
        if d:
            out.append("<figure><img src='%s'><figcaption>%s</figcaption></figure>" % (d, _esc(c.get("title"))))
    return "<div class='imgs'>%s</div>" % "".join(out) if out else "<p class='empty'>none pinned</p>"


def render(store):
    items = list(store.state["items"].values())
    specs = [c for c in items if c["type"] == "spec"]
    flats = [c for c in items if c["type"] == "image" and (c.get("meta") or {}).get("pinned")]
    refs = [c for c in items if c["type"] == "image" and (c.get("data") or {}).get("ref") and not (c.get("meta") or {}).get("pinned")]
    swatches = [c for c in items if c["type"] == "swatch"]
    notes = [c for c in items if c["type"] == "note" and ((c.get("data") or {}).get("t") or "").strip()]

    title = specs[0]["title"] if specs else "untitled"
    h = ["<!DOCTYPE html><html><head><meta charset='utf-8'>",
         "<title>%s — tech pack</title><style>%s</style></head><body>" % (_esc(title), CSS),
         "<header><h1>ATELIER — TECH PACK</h1><h2>%s</h2><p>%s</p></header>" % (_esc(title), date.today().isoformat())]

    for s in specs:
        d = s.get("data") or {}
        h.append("<section><h3>Spec — %s</h3>" % _esc(s.get("title")))
        h.append("<h4>Measurements (cm)</h4>" + _measure_table(d.get("measurements")))
        h.append("<h4>Fabric / BOM</h4>" + _table(["fabric", "width_cm", "yardage_m", "notes"], _rows(d.get("fabrics"))))
        h.append("<h4>Trims</h4>" + _table(["trim", "qty", "notes"], _rows(d.get("trims"))))
        h.append("<h4>Construction notes</h4><pre>%s</pre>" % _esc(d.get("notes")))
        if (d.get("panels") or "").strip():
            h.append("<h4>Panel callouts</h4>" + _table(["callout", "description"], _rows(d.get("panels"))))
        h.append("</section>")

    h.append("<section><h3>Flats</h3>" + _figures(flats) + "</section>")
    if refs:
        h.append("<section><h3>References</h3>" + _figures(refs) + "</section>")

    if swatches:
        chips = []
        for sw in swatches:
            for c in (sw.get("data") or {}).get("c", []):
                chips.append("<span class='chip' style='background:%s'>%s</span>" % (_esc(c), _esc(c)))
        h.append("<section><h3>Palette</h3><div>%s</div></section>" % "".join(chips))

    if notes:
        h.append("<section><h3>Notes</h3>")
        for n in notes:
            h.append("<div class='note'><b>%s</b><pre>%s</pre></div>" % (_esc(n.get("title")), _esc((n.get("data") or {}).get("t"))))
        h.append("</section>")

    h.append("</body></html>")
    return "".join(h)
