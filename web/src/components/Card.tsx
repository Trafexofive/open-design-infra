"use client";
import { useRef, useState } from "react";
import { Card as CardT, CardData } from "@/lib/types";
import { useWorkspace } from "@/lib/store";
import { cmd } from "@/lib/api";

const GAR: Record<string, [string, string]> = {
  tee: ["Tee", '<path d="M30 12h12q8 8 16 0h12l22 16-10 16-10-6v52H28V38l-10 6L8 28z"/>'],
  tank: ["Tank", '<path d="M34 12h8l4 16 16-8 14 14-8 18v40H32V52l-8-18 14-14 16 8z"/>'],
  hoodie: ["Hoodie", '<path d="M30 12h12q8 8 16 0h12l22 16-10 16-10-6v52H28V38l-10 6L8 28z M42 20q8 6 16 0v10q-8 2-16 0z"/>'],
};

function save(card: CardT, patch?: Partial<CardT>) {
  const merged = { ...card, ...patch };
  return cmd({ type: "card.update", payload: { id: card.id, title: merged.title, data: merged.data, meta: merged.meta } }, useWorkspace.getState().board);
}

function Action({ label, onClick, active }: { label: string; onClick: () => void; active?: boolean }) {
  return <button className="px-1.5 text-[11px] rounded hover:bg-surface2" style={{ color: active ? "var(--accent)" : "var(--text-muted)" }} onClick={(e) => { e.stopPropagation(); onClick(); }}>{label}</button>;
}

// ---- Sketch (canvas drawing) ----
function SketchBody({ card }: { card: CardT }) {
  const cv = useRef<HTMLCanvasElement>(null);
  const d = card.data;
  const strokes = (d.s as { c: string; p: [number, number][] }[]) || [];
  const cur = useRef<{ c: string; p: [number, number][] } | null>(null);
  const redraw = () => {
    const c = cv.current; if (!c) return;
    const x = c.getContext("2d"); if (!x) return;
    c.width = c.clientWidth * 2; c.height = c.clientHeight * 2;
    x.lineCap = "round"; x.lineJoin = "round"; x.lineWidth = 3;
    strokes.forEach((s) => {
      x.strokeStyle = s.c; x.beginPath();
      s.p.forEach(([a, b], i) => i ? x.lineTo(a * c.width, b * c.height) : x.moveTo(a * c.width, b * c.height));
      if (s.p.length === 1) x.lineTo(s.p[0][0] * c.width + 0.1, s.p[0][1] * c.height);
      x.stroke();
    });
  };
  const pt = (ev: React.PointerEvent) => {
    const r = cv.current!.getBoundingClientRect();
    return [(ev.clientX - r.left) / r.width, (ev.clientY - r.top) / r.height] as [number, number];
  };
  return (
    <>
      <canvas ref={cv} className="w-full h-full touch-none" style={{ display: "block" }}
        onPointerDown={(e) => { e.stopPropagation(); cv.current?.setPointerCapture(e.pointerId); cur.current = { c: (d.pen as string) || "#e7e7ec", p: [pt(e)] }; strokes.push(cur.current); redraw(); }}
        onPointerMove={(e) => { if (cur.current) { cur.current.p.push(pt(e)); redraw(); } }}
        onPointerUp={() => { if (cur.current) { cur.current = null; save(card); } }}
      />
      <Action label="undo" onClick={() => { strokes.pop(); redraw(); save(card); }} />
    </>
  );
}

// ---- Garment (SVG flat) ----
function GarmentBody({ card }: { card: CardT }) {
  const d = card.data;
  const kind = (d.kind as string) || "tee";
  const color = (d.color as string) || "#2b2b30";
  const back = !!d.back;
  return (
    <>
      <svg viewBox="0 0 100 100" className="flex-1 w-full" style={{ fill: color, transform: back ? "scaleX(-1)" : undefined }}>
        <g dangerouslySetInnerHTML={{ __html: GAR[kind]?.[1] || GAR.tee[1] }} />
      </svg>
      <div className="flex gap-1 items-center px-1 pb-1 border-t border-border">
        <select className="bg-transparent text-[11px]" value={kind} onChange={(e) => { d.kind = e.target.value; save(card); }}>
          {Object.keys(GAR).map((k) => <option key={k} value={k}>{GAR[k][0]}</option>)}
        </select>
        <input type="color" value={color} onChange={(e) => { d.color = e.target.value; save(card); }} className="w-5 h-5 bg-transparent border-none" />
        <Action label={back ? "front" : "back"} onClick={() => { d.back = !back; save(card); }} />
      </div>
    </>
  );
}

// ---- Spec (structured editable tables) ----
function SpecBody({ card }: { card: CardT }) {
  const d = card.data;
  const fields: [string, keyof CardData, number][] = [
    ["measurements · measure | S | M | L", "measurements", 6],
    ["fabrics · name | width_cm | yardage | notes", "fabrics", 4],
    ["trims · name | qty | notes", "trims", 3],
    ["construction notes", "notes", 4],
    ["panels · callout | description", "panels", 3],
  ];
  return (
    <div className="flex flex-col gap-1 p-1.5 overflow-auto">
      {fields.map(([label, key, rows]) => (
        <div key={key}>
          <div className="text-[9px] text-faint uppercase tracking-wide">{label}</div>
          <textarea className="w-full bg-surface2 border border-border rounded p-1 text-[11px] outline-none resize-none" style={{ height: rows * 15 }} defaultValue={d[key] as string} onBlur={(e) => { d[key] = e.target.value; save(card); }} />
        </div>
      ))}
    </div>
  );
}

// ---- Gen (prompt + generate) ----
function GenBody({ card }: { card: CardT }) {
  const d = card.data;
  const [state, setState] = useState<{ status: string; running: boolean }>({ status: "", running: false });
  const run = async () => {
    if (!d.p || state.running) return;
    state.running = true; state.status = "queued…";
    const refs = useWorkspace.getState().items;
    const refNames = Object.values(useWorkspace.getState().items).filter((i) => i.type === "image" && i.data.ref).map((i) => (i.data.src as string).split("/").pop()!);
    try {
      const res = await cmd({ type: "gen.run", payload: { prompt: d.p, refs: refNames, n: +(d.n || 1), model: (d.m as string) || "", parent: card.id, place: { x: card.x + card.w + 24, y: card.y } } }, useWorkspace.getState().board) as { run?: { id: string } };
      state.status = "run " + (res.run?.id || "?").slice(0, 6) + "…";
      useWorkspace.getState().reload();
    } catch (e) {
      state.status = (e as Error).message.slice(0, 80); state.running = false;
    }
  };
  return (
    <div className="flex flex-col h-full">
      <textarea className="flex-1 bg-transparent p-2 text-[12px] outline-none resize-none" defaultValue={d.p as string} placeholder="describe the piece… (image cards marked ref are sent as references)" onChange={(e) => { d.p = e.target.value; save(card); }} />
      <div className="flex gap-1 items-center px-2 pb-2">
        <select className="bg-surface2 border border-border rounded text-[11px]" value={d.n || 1} onChange={(e) => { d.n = +e.target.value; save(card); }}>
          {[1, 2, 3, 4].map((n) => <option key={n} value={n}>×{n}</option>)}
        </select>
        <input className="flex-1 bg-surface2 border border-border rounded px-1 text-[11px]" placeholder="model" defaultValue={d.m as string} onChange={(e) => { d.m = e.target.value; save(card); }} />
        <button className="bg-accent text-bg rounded px-2 py-0.5 text-[11px] font-medium" disabled={state.running} onClick={(e) => { e.stopPropagation(); run(); }}>Generate</button>
        {state.status && <span className="text-[10px] text-muted">{state.status}</span>}
      </div>
    </div>
  );
}

// ---- Image ----
function ImageBody({ card }: { card: CardT }) {
  const d = card.data;
  return (
    <div className="flex flex-col h-full">
      <img src={d.src as string} className="flex-1 object-cover w-full" draggable={false} style={{ minHeight: 0 }} />
      <div className="flex gap-1 items-center px-1 py-0.5 border-t border-border">
        <Action label="ref" active={!!d.ref} onClick={() => { d.ref = d.ref ? 0 : 1; save(card); }} />
        <Action label="open" onClick={() => window.open(d.src as string, "_blank")} />
      </div>
    </div>
  );
}

// ---- Swatch ----
function SwatchBody({ card }: { card: CardT }) {
  const d = card.data;
  const colors = (d.c as string[]) || [];
  return (
    <div className="flex gap-1 p-2 h-full">
      {colors.map((c, i) => (
        <div key={i} className="flex-1 rounded relative group" style={{ background: c }} title={c}>
          <input type="color" value={c} className="absolute inset-0 opacity-0 w-full h-full cursor-pointer" onChange={(e) => { colors[i] = e.target.value; save(card); }} />
        </div>
      ))}
    </div>
  );
}

// ---- Frame ----
function FrameBody({ card }: { card: CardT }) {
  const d = card.data;
  const collapsed = !!d.collapsed;
  const items = useWorkspace((s) => s.items);
  const children = (d.children as string[]) || [];
  return (
    <div className="p-2 overflow-auto h-full">
      {collapsed
        ? <div className="text-[11px] text-muted">{(d.summary as string) || ""} · {children.length} items · click to expand</div>
        : children.map((cid) => {
            const c = items[cid]; if (!c) return null;
            return c.type === "image" && c.data.src
              ? <img key={cid} src={c.data.src as string} className="w-14 h-10 object-cover rounded inline-block m-0.5" />
              : <div key={cid} className="text-[11px] py-0.5 text-muted">{(c.title || c.type)} · {c.type}</div>;
          })}
    </div>
  );
}

export default function Card({ card }: { card: CardT }) {
  const select = useWorkspace((s) => s.select);
  const selection = useWorkspace((s) => s.selection);
  const isSel = selection.includes(card.id);
  const cls = ["card", isSel && "selected", card.meta?.killed && "killed", card.meta?.pinned && "pinned"].filter(Boolean).join(" ");

  return (
    <div className={cls} style={{ left: card.x, top: card.y, width: card.w, height: card.h }} onPointerDown={(e) => { e.stopPropagation(); select([card.id], e.shiftKey); }}>
      <div className="card-head">
        <input defaultValue={card.title} onChange={(e) => save(card, { title: e.target.value })} onPointerDown={(e) => e.stopPropagation()} />
        {card.meta?.created_by === "agent" && <span className="text-[10px]" title="created by agent">⚙</span>}
      </div>
      <div className="card-body" style={{ display: "flex", flexDirection: "column" }}>
        {card.type === "note" && <textarea className="flex-1 bg-transparent p-2 text-[12px] outline-none resize-none" defaultValue={card.data.t as string} placeholder="cut, fabric, fit, references…" onChange={(e) => { card.data.t = e.target.value; save(card); }} />}
        {card.type === "image" && <ImageBody card={card} />}
        {card.type === "swatch" && <SwatchBody card={card} />}
        {card.type === "garment" && <GarmentBody card={card} />}
        {card.type === "sketch" && <SketchBody card={card} />}
        {card.type === "gen" && <GenBody card={card} />}
        {card.type === "spec" && <SpecBody card={card} />}
        {card.type === "frame" && <FrameBody card={card} />}
        {card.type === "schematic" && <div className="p-2 text-[11px] text-muted">pattern · {(card.data.pieces as unknown[] || []).length} pieces</div>}
      </div>
    </div>
  );
}
