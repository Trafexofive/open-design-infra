"use client";
import { create } from "zustand";
import { BoardSnapshot, Card, View } from "./types";
import { getBoard } from "./api";

interface WorkspaceState {
  board: string;
  items: Record<string, Card>;
  view: View;
  rev: number;
  selection: string[];
  mode: "select" | "pan";
  loaded: boolean;
  setBoard: (id: string) => void;
  applySnapshot: (snap: BoardSnapshot) => void;
  setView: (v: View) => void;
  select: (ids: string[], additive?: boolean) => void;
  setMode: (m: "select" | "pan") => void;
  reload: () => Promise<void>;
}

export const useWorkspace = create<WorkspaceState>((set, get) => ({
  board: "main",
  items: {},
  view: { x: 0, y: 0, z: 1 },
  rev: 0,
  selection: [],
  mode: "select",
  loaded: false,
  setBoard: (id) => set({ board: id, loaded: false, selection: [] }),
  applySnapshot: (snap) => set({ items: snap.items || {}, view: snap.view || { x: 0, y: 0, z: 1 }, rev: snap.rev || 0, loaded: true }),
  setView: (v) => set({ view: v }),
  select: (ids, additive) => set((s) => ({ selection: additive ? Array.from(new Set([...s.selection, ...ids])) : ids })),
  setMode: (m) => set({ mode: m }),
  reload: async () => {
    const b = get().board;
    try {
      const snap = await getBoard(b);
      set({ items: snap.items || {}, view: snap.view || { x: 0, y: 0, z: 1 }, rev: snap.rev || 0, loaded: true });
    } catch {}
  },
}));
