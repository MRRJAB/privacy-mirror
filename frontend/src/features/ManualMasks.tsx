import { Trash2 } from "lucide-react";
import { useRef, useState, type PointerEvent } from "react";
import { Button, IconButton } from "../components/ui";
import type { BoundingBox } from "../types";
import { normalise } from "./studio/regions";

/** A mask drawn by the user on a video, for a range of frames. */
export interface ManualMask {
  id: string;
  box: BoundingBox;
  first: number;
  last: number;
}

/** Transparent layer over the player while a mask is being drawn. */
export function DrawLayer({ width, height, onDraw }: { width: number; height: number; onDraw: (box: BoundingBox) => void }) {
  const svg = useRef<SVGSVGElement>(null);
  const start = useRef<{ x: number; y: number } | null>(null);
  const [draft, setDraft] = useState<BoundingBox | null>(null);
  const point = (e: PointerEvent) => {
    const r = svg.current?.getBoundingClientRect();
    if (!r) return { x: 0, y: 0 };
    const scale = Math.min(r.width / width, r.height / height); // the picture is centred in the player
    return { x: (e.clientX - r.left - (r.width - width * scale) / 2) / scale, y: (e.clientY - r.top - (r.height - height * scale) / 2) / scale };
  };
  return (
    <svg ref={svg} viewBox={`0 0 ${width} ${height}`} className="absolute inset-0 size-full cursor-crosshair touch-none bg-bg/20" data-testid="draw-layer"
      onPointerDown={(e) => { e.currentTarget.setPointerCapture(e.pointerId); start.current = point(e); }}
      onPointerMove={(e) => { const s = start.current; if (s) { const p = point(e); setDraft(normalise(s.x, s.y, p.x, p.y, width, height)); } }}
      onPointerUp={() => { start.current = null; if (draft && draft.width > 8 && draft.height > 8) onDraw(draft); setDraft(null); }}>
      {draft && <rect {...draft} fill="var(--accent)" fillOpacity="0.3" stroke="var(--accent)" strokeWidth={width / 500} />}
    </svg>
  );
}

export function ManualRows({ masks, frame, fps, disabled, onChange }: {
  masks: ManualMask[];
  frame: number;
  fps: number;
  disabled: boolean;
  onChange: (masks: ManualMask[]) => void;
}) {
  const set = (id: string, change: Partial<ManualMask>) => onChange(masks.map((m) => (m.id === id ? { ...m, ...change } : m)));
  return (
    <ul className="divide-y divide-line border-t border-line" data-testid="manual-masks">
      {masks.map((m, i) => (
        <li key={m.id} className="flex flex-wrap items-center gap-2 px-4 py-2 text-sm">
          <span className="me-auto">Your mask {i + 1}, <span className="text-muted tabular-nums">from {(m.first / fps).toFixed(1)} s to {((m.last + 1) / fps).toFixed(1)} s</span></span>
          <Button variant="ghost" disabled={disabled || frame > m.last} onClick={() => set(m.id, { first: frame })}>Start here</Button>
          <Button variant="ghost" disabled={disabled || frame < m.first} onClick={() => set(m.id, { last: frame })}>End here</Button>
          <IconButton label={`Delete your mask ${i + 1}`} disabled={disabled} onClick={() => onChange(masks.filter((x) => x.id !== m.id))}><Trash2 className="size-4" /></IconButton>
        </li>
      ))}
    </ul>
  );
}
