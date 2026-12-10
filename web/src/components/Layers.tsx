"use client";
import { useWorkspace } from "@/lib/store";
import { Card } from "@/lib/types";
import { cmd } from "@/lib/api";

const ICON: Record<string, string> = { note: "▤", image: "◫", swatch: "◨", garment: "▣", sketch: "✎", gen: "✦", spec: "≡", frame: "▦", schematic: "✂" };

export default function Layers() {
  const items = useWorkspace((s) => s.items);
  const selection = useWorkspace((s) => s.selection);
  const select = useWorkspace((s) => s.select);
  const board = useWorkspace((s) => s.board);
  const cards = Object.values(items).sort((a, b) => a.y - b.y || a.x - b.x);
  return (
    <aside className="rail w-52 shrink-0 flex flex-col">
      <div className="px-3 py-2 text-[10px] uppercase tracking-wider text-faint border-b border-border">layers · {cards.length}</div>
      <div className="flex-1 overflow-auto p-1">
        {cards.length === 0 && <div className="p-3 text-[11px] text-faint">empty board — ⌘K to add</div>}
        {cards.map((c: Card) => (
          <div key={c.id} className={"flex items-center gap-2 px-2 py-1 rounded text-[12px] cursor-pointer " + (selection.includes(c.id) ? "bg-accent-soft text-text" : "hover:bg-surface2 text-muted")} onPointerDown={() => select([c.id])}>
            <span className="text-[12px] w-4 text-center">{ICON[c.type] || "·"}</span>
            <span className="flex-1 truncate">{c.title || c.type}</span>
            <button className="text-faint hover:text-danger text-[12px]" title="delete" onPointerDown={(e) => e.stopPropagation()} onClick={() => { cmd({ type: "card.delete", payload: { ids: [c.id] } }, board).then(() => useWorkspace.getState().reload()); }}>×</button>
          </div>
        ))}
      </div>
    </aside>
  );
}
