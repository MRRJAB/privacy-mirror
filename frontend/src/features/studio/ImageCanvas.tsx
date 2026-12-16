import { useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import { categoryName } from "../../components/ui";
import type { BoundingBox, Severity } from "../../types";
import { normalise, type Region } from "./regions";
import type { Live } from "./useStudio";

const COLOR: Record<Severity, string> = {
  CRITICAL: "var(--critical)", HIGH: "var(--high)", MEDIUM: "var(--medium)", LOW: "var(--low)", INFO: "var(--muted)",
};
const HANDLES = [[0, 0], [1, 0], [0, 1], [1, 1]] as const;

interface Drag {
  kind: "draw" | "move" | "resize";
  id: string | null;
  startX: number;
  startY: number;
  origin: BoundingBox | null;
  corner: readonly [number, number];
}

export function ImageCanvas({ src, width, height, regions, live, selected, adding, zoom, onSelect, onCommit, onAdded }: {
  src: string;
  width: number;
  height: number;
  regions: Region[];
  live: Live | null;
  selected: string | null;
  adding: boolean;
  zoom: number;
  onSelect: (id: string | null) => void;
  onCommit: (regions: Region[]) => void;
  onAdded: () => void;
}) {
  const svg = useRef<SVGSVGElement>(null);
  const drag = useRef<Drag | null>(null);
  const [draft, setDraft] = useState<{ id: string | null; box: BoundingBox } | null>(null);
  const unit = Math.max(width, height) / 900; // keeps strokes and handles readable at any resolution

  const point = (e: PointerEvent) => {
    const r = svg.current?.getBoundingClientRect();
    return r ? { x: ((e.clientX - r.left) / r.width) * width, y: ((e.clientY - r.top) / r.height) * height } : { x: 0, y: 0 };
  };
  const begin = (e: PointerEvent, kind: Drag["kind"], region: Region | null, corner: readonly [number, number] = [0, 0]) => {
    if (e.button !== 0 || live) return;
    e.stopPropagation();
    svg.current?.setPointerCapture(e.pointerId);
    const { x, y } = point(e);
    drag.current = { kind, id: region?.id ?? null, startX: x, startY: y, origin: region?.box ?? null, corner };
    onSelect(region?.id ?? null);
  };
  const move = (e: PointerEvent) => {
    const d = drag.current;
    if (!d) return;
    const { x, y } = point(e);
    if (d.kind === "draw") {
      setDraft({ id: null, box: normalise(d.startX, d.startY, x, y, width, height) });
    } else if (d.origin) {
      const o = d.origin;
      const dx = x - d.startX;
      const dy = y - d.startY;
      if (d.kind === "move") {
        const nx = Math.min(Math.max(0, o.x + dx), width - o.width);
        const ny = Math.min(Math.max(0, o.y + dy), height - o.height);
        setDraft({ id: d.id, box: { ...o, x: Math.round(nx), y: Math.round(ny) } });
      } else {
        const [cx, cy] = d.corner;
        setDraft({
          id: d.id,
          box: normalise(o.x + (cx ? 0 : dx), o.y + (cy ? 0 : dy), o.x + o.width + (cx ? dx : 0), o.y + o.height + (cy ? dy : 0), width, height),
        });
      }
    }
  };
  const end = () => {
    const d = drag.current;
    drag.current = null;
    if (d && draft) {
      if (d.kind === "draw") {
        if (draft.box.width > 5 * unit && draft.box.height > 5 * unit) {
          const id = `mask_${crypto.randomUUID()}`;
          onCommit([...regions, { id, box: draft.box, detection: null, masked: true }]);
          onSelect(id);
          onAdded();
        }
      } else {
        onCommit(regions.map((r) => (r.id === d.id ? { ...r, box: draft.box } : r)));
      }
    }
    setDraft(null);
  };
  const nudge = (e: KeyboardEvent, region: Region) => {
    const step = e.shiftKey ? 10 : 1;
    const delta = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }[e.key];
    if (delta) {
      e.preventDefault();
      const b = region.box;
      const box = {
        ...b, x: Math.min(Math.max(0, b.x + (delta[0] ?? 0)), width - b.width), y: Math.min(Math.max(0, b.y + (delta[1] ?? 0)), height - b.height),
      };
      onCommit(regions.map((r) => (r.id === region.id ? { ...r, box } : r)));
    } else if (e.key === "Delete" || e.key === "Backspace") {
      e.preventDefault();
      onCommit(regions.filter((r) => r.id !== region.id));
      onSelect(null);
    }
  };

  const shown: Region[] = live ? live.detections.map((d, i) => ({ id: `live_${i}`, box: d.bounding_box, detection: d, masked: true })) : regions;
  return (
    <div className="relative mx-auto" style={{ width: `${zoom * 100}%`, maxWidth: zoom === 1 ? width * 1.5 : undefined }} dir="ltr">
      <img src={src} alt="The picture being checked" className="block w-full select-none" draggable={false} />
      {live && <div className="scan-sweep" data-testid="scanning" />}
      <svg ref={svg} viewBox={`0 0 ${width} ${height}`} className={`absolute inset-0 size-full touch-none ${adding ? "cursor-crosshair" : ""}`}
        onPointerDown={(e) => (adding ? begin(e, "draw", null) : onSelect(null))} onPointerMove={move} onPointerUp={end} onPointerCancel={end}>
        {live?.textBoxes.map(([x0, y0, x1, y1]) => (
          <rect key={`${x0}-${y0}-${x1}`} x={x0} y={y0} width={x1 - x0} height={y1 - y0} fill="var(--cyan)" opacity="0.13" className="box-in" />
        ))}
        {shown.map((r) => {
          const box = draft?.id === r.id ? draft.box : r.box;
          const color = r.detection ? COLOR[r.detection.severity] : "var(--accent)";
          const active = selected === r.id;
          return (
            <g key={r.id} data-testid="region" tabIndex={live || adding ? -1 : 0} role="button" className="box-in outline-none"
              aria-label={`${categoryName(r.detection?.category ?? "MANUAL")}, ${r.masked ? "will be masked" : "stays visible"}`}
              onFocus={() => onSelect(r.id)} onKeyDown={(e) => nudge(e, r)} pointerEvents={adding ? "none" : "all"}>
              <rect x={box.x} y={box.y} width={box.width} height={box.height} rx={2 * unit} fill={color} fillOpacity={r.masked ? 0.18 : 0} stroke={color}
                strokeWidth={(active ? 3 : 1.6) * unit} strokeDasharray={r.masked ? undefined : `${5 * unit} ${4 * unit}`} className={live ? "" : "cursor-move"}
                onPointerDown={(e) => begin(e, "move", r)} />
              {active && !live && HANDLES.map(([cx, cy]) => (
                <rect key={`${cx}${cy}`} x={box.x + cx * box.width - 5 * unit} y={box.y + cy * box.height - 5 * unit} width={10 * unit} height={10 * unit} rx={2 * unit}
                  fill="var(--surface)" stroke={color} strokeWidth={2 * unit} className={cx === cy ? "cursor-nwse-resize" : "cursor-nesw-resize"}
                  onPointerDown={(e) => begin(e, "resize", r, [cx, cy])} />
              ))}
            </g>
          );
        })}
        {draft && draft.id === null && (
          <rect x={draft.box.x} y={draft.box.y} width={draft.box.width} height={draft.box.height} fill="var(--accent)" fillOpacity="0.2" stroke="var(--accent)" strokeWidth={2 * unit} />
        )}
      </svg>
    </div>
  );
}
