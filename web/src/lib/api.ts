import type { BoardSnapshot, BoardInfo } from "./types";

// Thin client for the Python backend. All /api/* endpoints; CORS is enabled server-side.
const BASE = process.env.NEXT_PUBLIC_ATELIER_API || "http://127.0.0.1:8787";

export function apiUrl(path: string): string {
  return BASE + path;
}

export async function api<T = unknown>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(BASE + path, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
  });
  if (!res.ok) throw new Error(path + " -> " + res.status);
  return res.json() as Promise<T>;
}

export async function getBoard(board: string): Promise<BoardSnapshot> {
  return api<BoardSnapshot>("/api/board?board=" + encodeURIComponent(board));
}

export async function cmd<T = unknown>(payload: unknown, board: string): Promise<T> {
  return api<T>("/api/cmd?board=" + encodeURIComponent(board), {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getBoards(): Promise<{ boards: BoardInfo[] }> {
  return api("/api/boards");
}

// SSE: reconnect on error; onmessage delivers {rev, ...} events.
export function streamEvents(board: string, rev: number, onEvent: (ev: unknown) => void): () => void {
  const es = new EventSource(BASE + "/api/events?rev=" + rev + "&board=" + encodeURIComponent(board));
  es.onmessage = (e) => { try { onEvent(JSON.parse(e.data)); } catch { /* ignore */ } };
  es.onerror = () => { es.close(); };
  return () => es.close();
}
