"use client";
import { useWorkspace } from "@/lib/store";
import { cmd } from "@/lib/api";

export default function Inspector() {
  const items = useWorkspace((s) => s.items);
  const selection = useWorkspace((s) => s.selection);
  const board = useWorkspace((s) => s.board);
  const card = selection.length === 1 ? items[selection[0]] : null;
  if (!card) {
    return <aside className="inspector w-64 shrink-0 p-3 text-muted text-[12px]">nothing selected</aside>;
  }
  const set = (patch: Record<string, unknown>) => cmd({ type: "card.update", payload: { id: card.id, title: card.title, data: card.data, meta: card.meta, ...patch } }, board);
  return (
    <aside className="inspector w-64 shrink-0 p-3 flex flex-col gap-2 overflow-auto">
      <div className="text-[11px] uppercase tracking-wide text-accent">inspector</div>
      <Field label="title"><input className="bg-surface2 border border-border rounded px-2 py-1 text-[12px] outline-none" value={card.title} onChange={(e) => set({ title: e.target.value })} /></Field>
      <Field label="type"><span className="text-[12px] text-muted">{card.type}</span></Field>
      <div className="grid grid-cols-2 gap-2">
        <Field label="x"><Num v={card.x} on={(v) => set({ x: v })} /></Field>
        <Field label="y"><Num v={card.y} on={(v) => set({ y: v })} /></Field>
        <Field label="w"><Num v={card.w} on={(v) => set({ w: v })} /></Field>
        <Field label="h"><Num v={card.h} on={(v) => set({ h: v })} /></Field>
      </div>
      {card.type === "note" && <Field label="text"><textarea className="bg-surface2 border border-border rounded p-2 text-[12px] outline-none resize-none h-24" value={String(card.data.t || "")} onChange={(e) => set({ data: { ...card.data, t: e.target.value } })} /></Field>}
    </aside>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return <label className="flex flex-col gap-1 text-[11px] text-muted">{label}{children}</label>;
}
function Num({ v, on }: { v: number; on: (n: number) => void }) {
  return <input type="number" className="bg-surface2 border border-border rounded px-2 py-1 text-[12px] outline-none" value={Math.round(v)} onChange={(e) => on(Number(e.target.value) || 0)} />;
}
