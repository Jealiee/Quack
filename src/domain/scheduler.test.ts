import { describe, expect, it } from "vitest";
import { dueItems, nextDueItem } from "./scheduler";
import type { Reminder, Task } from "./models";

const task = (id: string, dueAt: string, status: Task["status"] = "open"): Task => ({
  id, title: id, notes: "", priority: "normal", status, dueAt, source: "manual",
  createdAt: dueAt, updatedAt: dueAt, snoozedUntil: null
});

describe("scheduler", () => {
  it("returns due, non-completed tasks", () => {
    const at = new Date("2026-10-26T12:00:00Z");
    const reminders: Reminder[] = [{ id: "r", taskId: "due", scheduledAt: at.toISOString(), deliveredAt: null, completedAt: null, snoozedUntil: null }];
    expect(dueItems([task("due", "2026-10-26T11:00:00Z"), task("future", "2026-10-26T13:00:00Z"), task("done", "2026-10-26T11:00:00Z", "completed")], reminders, at).map(({ task: item }) => item.id)).toEqual(["due"]);
  });

  it("ignores an active snooze", () => {
    const at = new Date("2026-10-26T12:00:00Z");
    const snoozed = { ...task("snoozed", "2026-10-26T11:00:00Z"), snoozedUntil: "2026-10-26T13:00:00Z" };
    expect(dueItems([snoozed], [], at)).toHaveLength(0);
  });

  it("does not redeliver an already delivered reminder", () => {
    const at = new Date("2026-10-26T12:00:00Z");
    const reminder: Reminder = { id: "r", taskId: "due", scheduledAt: at.toISOString(), deliveredAt: at.toISOString(), completedAt: null, snoozedUntil: null };
    expect(dueItems([task("due", "2026-10-26T11:00:00Z")], [reminder], at)).toHaveLength(0);
  });

  it("allows a snoozed reminder to become due again", () => {
    const reminder: Reminder = { id: "r", taskId: "due", scheduledAt: "2026-10-26T11:00:00Z", deliveredAt: null, completedAt: null, snoozedUntil: "2026-10-26T12:00:00Z" };
    expect(dueItems([task("due", "2026-10-26T11:00:00Z")], [reminder], new Date("2026-10-26T11:59:00Z"))).toHaveLength(0);
    expect(dueItems([task("due", "2026-10-26T11:00:00Z")], [reminder], new Date("2026-10-26T12:01:00Z"))).toHaveLength(1);
  });

  it("finds the next scheduled item", () => {
    const tasks = [task("later", "2026-10-26T13:00:00Z"), task("soon", "2026-10-26T12:30:00Z")];
    expect(nextDueItem(tasks, [])?.task.id).toBe("soon");
  });
});
