import { afterEach, describe, expect, it } from "vitest";
import { flushSyncOutbox, syncTask } from "./supabaseSync";
import type { Task } from "../domain/models";
import { localStore } from "./localStore";
import { setConsent } from "./consent";

afterEach(() => localStore.clear());

describe("Supabase sync safety", () => {
  it("refuses to sync without purpose-specific consent", async () => {
    const task: Task = {
      id: "task-test", title: "test", notes: "", priority: "normal", status: "open",
      dueAt: null, source: "manual", createdAt: new Date().toISOString(), updatedAt: new Date().toISOString(), snoozedUntil: null
    };
    await expect(syncTask(task)).resolves.toBe("not_consented");
    expect(localStore.snapshot().syncOutbox).toHaveLength(0);
  });

  it("never routes medication-derived tasks into the ordinary task table", async () => {
    const task: Task = {
      id: "medication-task-test", title: "dose", notes: "500 mg", priority: "high", status: "open",
      dueAt: null, source: "medication", createdAt: new Date().toISOString(), updatedAt: new Date().toISOString(), snoozedUntil: null
    };
    await expect(syncTask(task)).resolves.toBe("not_consented");
  });

  it("queues a consented task when cloud configuration is offline", async () => {
    setConsent("cloud_tasks", true);
    const task: Task = {
      id: "task-offline", title: "offline", notes: "", priority: "normal", status: "open",
      dueAt: null, source: "manual", createdAt: new Date().toISOString(), updatedAt: new Date().toISOString(), snoozedUntil: null
    };
    await expect(syncTask(task)).resolves.toBe("offline");
    expect(localStore.snapshot().syncOutbox.some((item) => item.entityId === task.id)).toBe(true);
    await flushSyncOutbox();
  });
});
