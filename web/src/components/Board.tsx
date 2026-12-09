"use client";
import { useRef, useEffect } from "react";
import { useWorkspace } from "@/lib/store";
import Card from "./Card";

export default function Board() {
  const items = useWorkspace((s) => s.items);
  const view = useWorkspace((s) => s.view);
  const setView = useWorkspace((s) => s.setView);
  const select = useWorkspace((s) => s.select);
  const container = useRef<HTMLDivElement>(null);
  const pan = useRef<{ x: number; y: number; vx: number; vy: number } | null>(null);

  const onWheel = (e: React.WheelEvent) => {
    const r = container.current!.getBoundingClientRect();
    const px = e.clientX - r.left, py = e.clientY - r.top;
    const factor = e.deltaY < 0 ? 1.12 : 1 / 1.12;
    const z = Math.min(4, Math.max(0.1, view.z * factor));
    setView({ z, x: px - (px - view.x) * (z / view.z), y: py - (py - view.y) * (z / view.z) });
  };

  return (
    <div
      ref={container}
      className="flex-1 relative overflow-hidden"
      style={{ background: "radial-gradient(circle at 50% 40%, #141419, #0b0b0d)" }}
      onWheel={onWheel}
      onPointerDown={(e) => { if (e.target === e.currentTarget) { pan.current = { x: e.clientX, y: e.clientY, vx: view.x, vy: view.y }; select([]); } }}
      onPointerMove={(e) => { if (pan.current) setView({ ...view, x: pan.current.vx + (e.clientX - pan.current.x), y: pan.current.vy + (e.clientY - pan.current.y) }); }}
      onPointerUp={() => (pan.current = null)}
    >
      <div className="absolute top-0 left-0" style={{ transform: `translate(${view.x}px,${view.y}px) scale(${view.z})`, transformOrigin: "0 0" }}>
        {Object.values(items).map((c) => <Card key={c.id} card={c} />)}
      </div>
    </div>
  );
}
