import { useEffect, useRef, useState } from "react";
import { Alignment, Fit, Layout, Rive } from "@rive-app/canvas";
import type { DuckState } from "./duckStateMachine";

type RiveDuckProps = { assetUrl: string; state: DuckState; onDuckClick?: () => void; onDuckPointerDown?: () => void; onDuckPointerUp?: () => void };

/** Optional production renderer. Set VITE_RIVE_ASSET_URL after providing a
 * reviewed .riv asset; the sprite renderer remains the safe fallback. */
export function RiveDuck({ assetUrl, state, onDuckClick, onDuckPointerDown, onDuckPointerUp }: RiveDuckProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const riveRef = useRef<Rive | null>(null);
  const [failed, setFailed] = useState(false);
  const reducedMotion = typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const rive = new Rive({
      src: assetUrl,
      canvas,
      autoplay: !reducedMotion,
      stateMachines: "Duck",
      layout: new Layout({ fit: Fit.Contain, alignment: Alignment.Center }),
      onLoad: () => rive.resizeDrawingSurfaceToCanvas(),
      onLoadError: () => setFailed(true)
    });
    riveRef.current = rive;
    const resize = () => rive.resizeDrawingSurfaceToCanvas();
    window.addEventListener("resize", resize);
    return () => { window.removeEventListener("resize", resize); rive.cleanup(); riveRef.current = null; };
  }, [assetUrl, reducedMotion]);

  useEffect(() => {
    if (riveRef.current && !reducedMotion) riveRef.current.play(state);
  }, [reducedMotion, state]);

  if (failed) return <div className="duck-renderer-error" role="status">Duck animation unavailable</div>;
  return <button className="duck-hit-area" onClick={onDuckClick} onPointerDown={onDuckPointerDown} onPointerUp={onDuckPointerUp} type="button" aria-label="Interact with duck"><canvas ref={canvasRef} className="duck-canvas rive-canvas" width={192} height={192} /></button>;
}
