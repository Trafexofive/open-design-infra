"use client";
import { useRef } from "react";
import { Card as CardT, CardData } from "@/lib/types";
import { useWorkspace } from "@/lib/store";
import { cmd } from "@/lib/api";

function Head({ card, onDragEnd }: { card: CardT; onDragEnd: (dx: number, dy: number) => void }) {
  const drag = useRef<{ x: number; y: number; moved: boolean } | null>(null);
  const setTitle = (t: string) => cmd({ type: "card.update", payload: { id: card.id, title: t, data: card.data, meta: card.meta } }, useWorkspace.getState().board);
  return (
    <div
      className="card-head"
      onPointerDown={(e) => { drag.current = { x: e.clientX, y: e.clientY, moved: false }; (e.target as HTMLElement).setPointerCapture(e.pointerId); }}
      onPointerMove={(e) => { if (drag.current) { const dx = e.clientX - drag.current.x, dy = e.clientY - drag.current.y; if (Math.abs(dx) + Math.abs(dy) > 2) drag.current.moved = true; } }}
      onPointerUp={(e) => { if (drag.current?.moved) onDragEnd(e.clientX - drag.current.x, e.clientY - drag.current.y); drag.current = null; }}
    >
      <input defaultValue={card.title} onChange={(e) => setTitle(e.target.value)} onPointerDown={(e) => e.stopPropagation()} />
    </div>
  );
}

function Body({ card }: { card: CardT }) {
  const d: CardData = card.data || {};
  switch (card.type) {
    case "note":
      return <textarea className="w-full h-full bg-transparent p-2 text-[12px] outline-none resize-none" defaultValue={d.t as string} placeholder="cut, fabric, fit, references…" />;
    case "image":
      return <img src={d.src as string} className="w-full h-full object-cover" draggable={false} />;
    case "swatch":
      return (
        <div className="flex gap-1 p-2 h-full">
          {(d.c as string[] || []).map((c, i) => <div key={i} className="flex-1 rounded" style={{ background: c }} title={c} />)}
        </div>
      );
    case "garment":
      return <div className="flex items-center justify-center h-full text-muted text-[11px]">flat · {d.kind as string}</div>;
    case "gen":
      return <textarea className="w-full h-full bg-transparent p-2 text-[12px] outline-none resize-none" defaultValue={d.p as string} placeholder="describe the piece…" />;
    case "spec":
      return <div className="p-2 text-[11px] text-muted whitespace-pre-wrap overflow-auto h-full">{String(d.measurements || "")}</div>;
    case "frame":
      return <div className="p-2 text-[11px] text-muted">{String(d.summary || "")} · {(d.children as string[] || []).length} items</div>;
    case "schematic":
      return <div className="p-2 text-[11px] text-muted">pattern · {(d.pieces as unknown[] || []).length} pieces</div>;
    default:
      return <div className="p-2 text-[11px] text-muted">{card.type}</div>;
  }
}

export default function Card({ card }: { card: CardT }) {
  const select = useWorkspace((s) => s.select);
  const selection = useWorkspace((s) => s.selection);
  const board = useWorkspace((s) => s.board);
  const isSel = selection.includes(card.id);
  const cls = ["card", isSel && "selected", card.meta?.killed && "killed", card.meta?.pinned && "pinned"].filter(Boolean).join(" ");
  const onDragEnd = (dx: number, dy: number) => {
    cmd({ type: "card.move", payload: { ids: [card.id], dx, dy } }, board).then(() => useWorkspace.getState().reload());
  };
  return (
    <div
      className={cls}
      style={{ left: card.x, top: card.y, width: card.w, height: card.h }}
      onPointerDown={(e) => { e.stopPropagation(); select([card.id], e.shiftKey); }}
    >
      <Head card={card} onDragEnd={onDragEnd} />
      <div className="card-body"><Body card={card} /></div>
    </div>
  );
}
