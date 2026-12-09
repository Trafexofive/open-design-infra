"use client";
import { useEffect, useState } from "react";
import { useWorkspace } from "@/lib/store";
import { cmd } from "@/lib/api";
import { CARD_DEFAULTS } from "@/lib/types";

const ACTIONS: { name: string; run: () => { type: string; payload: unknown } }[] = [
  { name: "New note", run: () => ({ type: "card.create", payload: { card: { type: "note", title: "note", data: { t: "" }, ...size("note") } } }) },
  { name: "New garment flat", run: () => ({ type: "card.create", payload: { card: { type: "garment", title: "garment flat", data: { kind: "tee", color: "#2b2b30" }, ...size("garment") } } }) },
  { name: "New sketch", run: () => ({ type: "card.create", payload: { card: { type: "sketch", title: "sketch", data: { s: [], pen: "#e7e7ec" }, ...size("sketch") } } }) },
  { name: "New palette", run: () => ({ type: "card.create", payload: { card: { type: "swatch", title: "palette", data: { c: ["#1d1d22", "#6b705c", "#c09670", "#e6ccb2", "#f4efe6"] }, ...size("swatch") } } }) },
  { name: "New generate", run: () => ({ type: "card.create", payload: { card: { type: "gen", title: "generate", data: { p: "", n: 1, m: "" }, ...size("gen") } } }) },
  { name: "New spec", run: () => ({ type: "card.create", payload: { card: { type: "spec", title: "garment spec", data: { measurements: "", fabrics: "", trims: "", notes: "" }, ...size("spec") } } }) },
  { name: "New pattern", run: () => ({ type: "card.create", payload: { card: { type: "schematic", title: "sewing schematic", data: { pieces: [], grid: "measure | S | M | L", notes: "" }, ...size("schematic") } } }) },
];
function size(t: keyof typeof CARD_DEFAULTS) { const [w, h] = CARD_DEFAULTS[t]; return { x: 160, y: 120, w, h }; }

export default function CommandPalette({ open, onClose }: { open: boolean; onClose: () => void }) {
  const board = useWorkspace((s) => s.board);
  const [q, setQ] = useState("");
  useEffect(() => { if (open) setQ(""); }, [open]);
  useEffect(() => {
    const h = (e: KeyboardEvent) => { if ((e.metaKey || e.ctrlKey) && e.key === "k") { e.preventDefault(); onClose(); } if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [onClose]);
  if (!open) return null;
  const matches = ACTIONS.filter((a) => a.name.toLowerCase().includes(q.toLowerCase()));
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center pt-[15vh]" onPointerDown={onClose}>
      <div className="w-[520px] bg-surface2 border border-border-strong rounded-xl shadow-2xl overflow-hidden" onPointerDown={(e) => e.stopPropagation()}>
        <input autoFocus className="w-full bg-transparent px-4 py-3 text-[14px] outline-none border-b border-border" placeholder="type a command…" value={q} onChange={(e) => setQ(e.target.value)} />
        <div className="max-h-72 overflow-auto p-1">
          {matches.map((a) => (
            <button key={a.name} className="w-full text-left px-3 py-2 rounded-md hover:bg-surface text-[13px]" onClick={() => { cmd(a.run(), board).then(() => useWorkspace.getState().reload()).catch(() => {}); onClose(); }}>
              {a.name}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
