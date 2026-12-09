"use client";
import { useWorkspace } from "@/lib/store";

export default function TopBar({ boards, onBoard }: { boards: { id: string; name: string }[]; onBoard: (id: string) => void }) {
  const board = useWorkspace((s) => s.board);
  const view = useWorkspace((s) => s.view);
  return (
    <header className="topbar flex items-center gap-3 px-3 h-11 shrink-0">
      <span className="font-semibold tracking-tight text-[14px]">ATELIER</span>
      <select
        value={board}
        onChange={(e) => onBoard(e.target.value)}
        className="bg-surface2 border border-border rounded-md px-2 py-1 text-[12px] outline-none"
      >
        {boards.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
      </select>
      <div className="flex-1" />
      <span className="text-muted text-[12px] tabular-nums">{Math.round(view.z * 100)}%</span>
      <span className="kbd">⌘K</span>
    </header>
  );
}
