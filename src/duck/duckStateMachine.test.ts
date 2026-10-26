import { describe, expect, it } from "vitest";
import { DUCK_ANIMATIONS, DuckStateMachine } from "./duckStateMachine";

describe("duck state machine", () => {
  it("exposes the semantic states required by the companion contract", () => {
    expect(Object.keys(DUCK_ANIMATIONS)).toEqual(expect.arrayContaining([
      "idle", "walk", "nudge", "sleep", "alert", "lockout_guard"
    ]));
  });

  it("keeps frame selection within the selected animation", () => {
    const machine = new DuckStateMachine();
    machine.setState("alert");
    expect(machine.getFrame(performance.now() + 10_000)).toBeLessThan(DUCK_ANIMATIONS.alert.frames);
  });
});
