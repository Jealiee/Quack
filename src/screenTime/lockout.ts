export type LockoutExitReason = "completed" | "emergency_override" | "cancelled";

export type LockoutPlan = {
  startedAt: number;
  endsAt: number;
  agreedAt: number;
};

export function createLockoutPlan(now: number, durationMinutes: number, agreed: boolean): LockoutPlan {
  if (!agreed) throw new Error("A lockout requires explicit user agreement.");
  if (!Number.isFinite(durationMinutes) || durationMinutes <= 0 || durationMinutes > 24 * 60) {
    throw new Error("Lockout duration must be between 1 minute and 24 hours.");
  }
  return { startedAt: now, endsAt: now + durationMinutes * 60_000, agreedAt: now };
}

export function remainingSeconds(plan: LockoutPlan, now: number): number {
  const durationMs = Math.max(0, plan.endsAt - plan.startedAt);
  const elapsedMs = now - plan.startedAt;
  // A wall-clock rollback must never extend a lockout. Treat it as an
  // inconsistent clock and fail safe to an immediately escapable end state.
  if (elapsedMs < 0) return 0;
  return Math.min(Math.ceil(durationMs / 1000), Math.max(0, Math.ceil((plan.endsAt - now) / 1000)));
}

export function exitLockout(plan: LockoutPlan, reason: LockoutExitReason, now: number): { exitedAt: number; reason: LockoutExitReason } {
  if (reason !== "emergency_override" && remainingSeconds(plan, now) > 0) {
    throw new Error("An active lockout can only exit early through emergency override.");
  }
  return { exitedAt: now, reason };
}
