import { id, nowIso, type Priority, type Task } from "../domain/models";
import { localStore } from "./localStore";
import { syncTask } from "./supabaseSync";

export function createTask(input: {
  title: string;
  notes?: string;
  priority?: Priority;
  dueAt?: string | null;
  source?: Task["source"];
}): Task {
  const timestamp = nowIso();
  const task: Task = {
    id: id("task"),
    title: input.title.trim(),
    notes: input.notes?.trim() ?? "",
    priority: input.priority ?? "normal",
    status: "open",
    dueAt: input.dueAt ?? null,
    source: input.source ?? "manual",
    createdAt: timestamp,
    updatedAt: timestamp,
    snoozedUntil: null
  };
  localStore.update((state) => state.tasks.unshift(task));
  void syncTask(task);
  return task;
}

export function updateTask(idToUpdate: string, changes: Partial<Task>): void {
  let updatedTask: Task | undefined;
  localStore.update((state) => {
    const task = state.tasks.find((candidate) => candidate.id === idToUpdate);
    if (!task) return;
    Object.assign(task, changes, { updatedAt: nowIso() });
    updatedTask = { ...task };
  });
  if (updatedTask) void syncTask(updatedTask);
}

export function completeTask(taskId: string): void {
  updateTask(taskId, { status: "completed", snoozedUntil: null });
  localStore.update((state) => {
    state.reminders.filter((reminder) => reminder.taskId === taskId).forEach((reminder) => {
      reminder.completedAt = nowIso();
    });
  });
}

export function snoozeTask(taskId: string, until: string): void {
  updateTask(taskId, { status: "snoozed", snoozedUntil: until });
  localStore.update((state) => {
    state.reminders.filter((reminder) => reminder.taskId === taskId).forEach((reminder) => {
      reminder.snoozedUntil = until;
      reminder.deliveredAt = null;
    });
  });
}

export function openTasks(): Task[] {
  return localStore.snapshot().tasks.filter((task) => task.status !== "completed");
}
