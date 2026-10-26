export type DuckState = "idle" | "walk" | "bounce" | "bounce_walk" | "nudge" | "sleep" | "alert" | "lockout_guard";

export type DuckAnimation = {
  row: number;
  frames: number;
  frameDurationMs: number;
};

export const DUCK_ANIMATIONS: Record<DuckState, DuckAnimation> = {
  idle: { row: 0, frames: 2, frameDurationMs: 500 },
  walk: { row: 1, frames: 6, frameDurationMs: 100 },
  bounce: { row: 2, frames: 4, frameDurationMs: 150 },
  bounce_walk: { row: 3, frames: 6, frameDurationMs: 100 },
  // The bundled four-row sheet is the deterministic fallback. These semantic
  // states deliberately map to the closest available motion until a reviewed
  // Rive asset supplies dedicated animations with the same state names.
  nudge: { row: 2, frames: 4, frameDurationMs: 110 },
  sleep: { row: 0, frames: 2, frameDurationMs: 1200 },
  alert: { row: 2, frames: 4, frameDurationMs: 90 },
  lockout_guard: { row: 3, frames: 6, frameDurationMs: 130 }
};

/**
 * Rendering is deliberately separate from application events. A future Rive
 * renderer can consume this same state contract without changing dashboard or
 * screen-time code.
 */
export class DuckStateMachine {
  private state: DuckState = "idle";
  private changedAt = performance.now();

  setState(next: DuckState) {
    if (next !== this.state) {
      this.state = next;
      this.changedAt = performance.now();
    }
  }

  getState(): DuckState {
    return this.state;
  }

  getFrame(now: number): number {
    const animation = DUCK_ANIMATIONS[this.state];
    return Math.floor((now - this.changedAt) / animation.frameDurationMs) % animation.frames;
  }
}
