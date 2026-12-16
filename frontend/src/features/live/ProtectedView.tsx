import { ShieldCheck } from "lucide-react";
import { useEffect, useImperativeHandle, useRef, useState, type Ref } from "react";

export interface ProtectedViewHandle {
  show: (frame: Blob) => void;
  shield: (reason: string) => void;
}

/** Draws protected frames, or an opaque screen. It starts covered and goes back to covered on any doubt. */
export function ProtectedView({ ref, className = "" }: { ref: Ref<ProtectedViewHandle>; className?: string }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const turn = useRef(0);
  const [covered, setCovered] = useState<string | null>("Waiting for the first verified picture");

  useImperativeHandle(ref, () => ({
    show(frame) {
      const mine = ++turn.current;
      void createImageBitmap(frame).then((bitmap) => {
        const c = canvas.current;
        if (!c || mine !== turn.current) return; // a newer frame or a cover request arrived meanwhile
        c.width = bitmap.width;
        c.height = bitmap.height;
        c.getContext("2d")?.drawImage(bitmap, 0, 0);
        bitmap.close();
        setCovered(null);
      }, () => setCovered("Unreadable picture"));
    },
    shield(reason) {
      turn.current++;
      const c = canvas.current;
      c?.getContext("2d")?.clearRect(0, 0, c.width, c.height);
      setCovered(reason);
    },
  }), []);

  useEffect(() => () => { turn.current += 1; }, []);
  return (
    <div className={`relative grid place-items-center overflow-hidden bg-[#0b0e13] ${className}`} data-testid="protected-view" data-covered={covered !== null}>
      <canvas ref={canvas} className="absolute inset-0 size-full object-contain" />
      {covered !== null && (
        <div className="absolute inset-0 grid place-items-center bg-[#0b0e13] text-center text-[#e8ecf2]">
          <div>
            <ShieldCheck className="mx-auto size-10 text-[#5b93ff]" strokeWidth={1.5} aria-hidden />
            <p className="mt-3 font-semibold">Privacy Mirror</p>
            <p className="text-sm text-[#9aa6b8]">{covered}</p>
          </div>
        </div>
      )}
    </div>
  );
}
