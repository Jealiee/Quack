import { describe, expect, it } from "vitest";
import { createLockoutPlan, exitLockout, remainingSeconds } from "./lockout";

describe("lockout safety", () => {
  it("requires agreement and bounds the duration", () => {
    expect(() => createLockoutPlan(0, 10, false)).toThrow(/agreement/);
    expect(() => createLockoutPlan(0, 0, true)).toThrow(/between/);
    expect(() => createLockoutPlan(0, 24 * 60 + 1, true)).toThrow(/between/);
  });

  it("is time bounded and reports remaining time", () => {
    const plan = createLockoutPlan(1_000, 10, true);
    expect(plan.endsAt).toBe(601_000);
    expect(remainingSeconds(plan, 301_000)).toBe(300);
    expect(remainingSeconds(plan, 700_000)).toBe(0);
  });

  it("allows emergency exit but not silent early cancellation", () => {
    const plan = createLockoutPlan(1_000, 10, true);
    expect(() => exitLockout(plan, "cancelled", 2_000)).toThrow(/emergency/);
    expect(exitLockout(plan, "emergency_override", 2_000).reason).toBe("emergency_override");
    expect(exitLockout(plan, "completed", plan.endsAt).reason).toBe("completed");
  });

  it("does not extend a break when the wall clock moves backward", () => {
    const plan = createLockoutPlan(1_000_000, 10, true);
    expect(remainingSeconds(plan, 999_000)).toBe(0);
    expect(exitLockout(plan, "completed", 999_000).reason).toBe("completed");
  });
});
