import { ChevronsLeftRight } from "lucide-react";
import { useState } from "react";

/** Both sides are real files: the original, and the protected file exactly as it will be exported. */
export function CompareSlider({ before, after, width, height }: { before: string; after: string; width: number; height: number }) {
  const [at, setAt] = useState(30);
  return (
    <div className="relative mx-auto overflow-hidden" dir="ltr" style={{ maxWidth: width * 1.5, aspectRatio: `${width} / ${height}` }} data-testid="compare">
      <img src={after} alt="Protected picture" className="absolute inset-0 size-full" draggable={false} />
      <img src={before} alt="Original picture" className="absolute inset-0 size-full" draggable={false} style={{ clipPath: `inset(0 ${100 - at}% 0 0)` }} />
      <div className="pointer-events-none absolute inset-y-0 w-0.5 -translate-x-1/2 bg-accent" style={{ left: `${at}%` }}>
        <span className="absolute top-1/2 left-1/2 grid size-9 -translate-1/2 place-items-center rounded-full bg-accent text-on-accent"><ChevronsLeftRight className="size-5" aria-hidden /></span>
      </div>
      <span className="pointer-events-none absolute bottom-2 left-2 rounded-md bg-surface/90 px-2 py-0.5 text-xs">Original</span>
      <span className="pointer-events-none absolute right-2 bottom-2 rounded-md bg-surface/90 px-2 py-0.5 text-xs">Protected</span>
      <input type="range" min="0" max="100" value={at} onChange={(e) => setAt(Number(e.target.value))} aria-label="Compare the original and the protected picture"
        className="absolute inset-0 size-full cursor-ew-resize opacity-0 focus-visible:opacity-10" />
    </div>
  );
}
