"use client";
import { useEffect, useState } from "react";
import { useWorkspace } from "@/lib/store";
import { getBoard, getBoards, streamEvents } from "@/lib/api";
import TopBar from "@/components/TopBar";
import Board from "@/components/Board";
import Inspector from "@/components/Inspector";
import Layers from "@/components/Layers";
import CommandPalette from "@/components/CommandPalette";

export default function Page() {
  const board = useWorkspace((s) => s.board);
  const setBoard = useWorkspace((s) => s.setBoard);
  const applySnapshot = useWorkspace((s) => s.applySnapshot);
  const [boards, setBoards] = useState<{ id: string; name: string }[]>([]);
  const [palette, setPalette] = useState(false);

  // ⌘K toggles the command palette
  useEffect(() => {
    const h = (e: KeyboardEvent) => { if ((e.metaKey || e.ctrlKey) && e.key === "k") { e.preventDefault(); setPalette((v) => !v); } };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, []);

  // load boards
  useEffect(() => { getBoards().then((r) => setBoards(r.boards.map((b) => ({ id: b.id, name: b.name })))).catch(() => setBoards([{ id: "main", name: "Main" }])); }, []);

  // load board snapshot + subscribe to SSE
  useEffect(() => {
    let closed = false;
    getBoard(board).then((snap) => { if (!closed) applySnapshot(snap); }).catch(() => {});
    const off = streamEvents(board, useWorkspace.getState().rev, (ev) => {
      // re-sync on remote/agent events (rev advanced)
      getBoard(board).then((snap) => { if (!closed) applySnapshot(snap); }).catch(() => {});
    });
    return () => { closed = true; off(); };
  }, [board, applySnapshot]);

  return (
    <div className="flex flex-col h-screen">
      <TopBar boards={boards} onBoard={setBoard} />
      <div className="flex flex-1 overflow-hidden">
        <Layers />
        <Board />
        <Inspector />
      </div>
      <CommandPalette open={palette} onClose={() => setPalette(false)} />
      {/* ⌘K to open palette */}
    </div>
  );
}
