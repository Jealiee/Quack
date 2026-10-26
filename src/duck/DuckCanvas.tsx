import { useEffect, useRef } from "react";
import spriteSheetUrl from "../../assets/ducky_2_spritesheet.png";
import { DuckStateMachine, DUCK_ANIMATIONS, type DuckState } from "./duckStateMachine";
import { RiveDuck } from "./RiveDuck";

const FRAME_SIZE = 32;
const SCALE = 3.5;
const DISPLAY_SIZE = FRAME_SIZE * SCALE;

type DuckCanvasProps = {
  state: DuckState;
  onDuckClick?: () => void;
  onDuckPointerDown?: () => void;
  onDuckPointerUp?: () => void;
};

export function DuckCanvas({ state, onDuckClick, onDuckPointerDown, onDuckPointerUp }: DuckCanvasProps) {
  const riveAssetUrl = import.meta.env.VITE_RIVE_ASSET_URL as string | undefined;
  if (riveAssetUrl) return <RiveDuck assetUrl={riveAssetUrl} state={state} onDuckClick={onDuckClick} onDuckPointerDown={onDuckPointerDown} onDuckPointerUp={onDuckPointerUp} />;

  const canvasRef = useRef<HTMLCanvasElement>(null);
  const machineRef = useRef<DuckStateMachine | null>(null);
  const imageRef = useRef<HTMLImageElement | null>(null);

  if (!machineRef.current) {
    machineRef.current = new DuckStateMachine();
  }

  useEffect(() => {
    machineRef.current?.setState(state);
  }, [state]);

  useEffect(() => {
    const image = new Image();
    image.src = spriteSheetUrl;
    imageRef.current = image;

    const canvas = canvasRef.current;
    if (!canvas) return;

    const context = canvas.getContext("2d");
    if (!context) return;

    const pixelRatio = Math.max(1, window.devicePixelRatio || 1);
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    canvas.width = DISPLAY_SIZE * pixelRatio;
    canvas.height = DISPLAY_SIZE * pixelRatio;
    context.imageSmoothingEnabled = false;

    let animationFrame = 0;
    const render = (now: number) => {
      context.clearRect(0, 0, canvas.width, canvas.height);
      const machine = machineRef.current;
      const animation = machine ? DUCK_ANIMATIONS[machine.getState()] : DUCK_ANIMATIONS.idle;
      const frame = reducedMotion ? 0 : machine?.getFrame(now) ?? 0;

      if (image.complete) {
        context.drawImage(
          image,
          frame * FRAME_SIZE,
          animation.row * FRAME_SIZE,
          FRAME_SIZE,
          FRAME_SIZE,
          0,
          0,
          DISPLAY_SIZE * pixelRatio,
          DISPLAY_SIZE * pixelRatio
        );
      }

      if (!reducedMotion) animationFrame = requestAnimationFrame(render);
    };

    image.addEventListener("load", () => requestAnimationFrame(render), { once: true });
    animationFrame = requestAnimationFrame(render);

    return () => cancelAnimationFrame(animationFrame);
  }, []);

  return (
    <button className="duck-hit-area" onClick={onDuckClick} onPointerDown={onDuckPointerDown} onPointerUp={onDuckPointerUp} type="button" aria-label="Interact with duck">
      <canvas ref={canvasRef} className="duck-canvas" width={DISPLAY_SIZE} height={DISPLAY_SIZE} />
    </button>
  );
}
