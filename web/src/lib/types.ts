// Card + board types matching the Python backend snapshot shape.

export type CardType =
  | "note" | "image" | "swatch" | "garment" | "sketch"
  | "gen" | "spec" | "frame" | "schematic";

export interface CardData {
  [k: string]: unknown;
  t?: string;              // note text
  src?: string;            // image url
  ref?: number;            // image ref flag
  c?: string[];            // swatch colors
  kind?: string;           // garment kind
  color?: string;          // garment color
  back?: boolean;          // garment flip
  s?: { c: string; p: [number, number][] }[];  // sketch strokes
  pen?: string;
  p?: string;              // gen prompt
  n?: number;
  m?: string;              // gen model
  measurements?: string;
  fabrics?: string;
  trims?: string;
  notes?: string;
  panels?: string;
  collapsed?: boolean;
  children?: string[];
  summary?: string;
  pieces?: { id: string; name: string; fabric: string; seam: number; pts: [number, number][] }[];
  grid?: string;
}

export interface CardMeta {
  pinned?: boolean;
  killed?: boolean;
  created_by?: string;
  gen?: { prompt?: string; model?: string; parent?: string; run?: string };
  est_cost?: number;
  proposed_by?: string;
  [k: string]: unknown;
}

export interface Card {
  id: string;
  type: CardType;
  title: string;
  x: number;
  y: number;
  w: number;
  h: number;
  data: CardData;
  meta?: CardMeta;
}

export interface View { x: number; y: number; z: number }

export interface BoardSnapshot {
  items: Record<string, Card>;
  view: View;
  rev: number;
}

export interface BoardInfo { id: string; name: string; created: number; cards: number; main?: boolean }

export const CARD_DEFAULTS: Record<CardType, [number, number]> = {
  note: [240, 180], image: [280, 220], swatch: [300, 110], garment: [260, 300],
  sketch: [320, 260], gen: [340, 230], spec: [460, 340], frame: [360, 120],
  schematic: [360, 260],
};
