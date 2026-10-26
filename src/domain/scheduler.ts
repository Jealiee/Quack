import type { Reminder, Task } from "./models";

export type DueItem = { task: Task; reminder: Reminder | undefined };

export function dueItems(tasks: Task[], reminders: Reminder[], at = new Date()): DueItem[] {
  const timestamp = at.getTime();
  return tasks
    .filter((task) => task.status !== "completed" && task.dueAt && new Date(task.dueAt).getTime() <= timestamp)
    .filter((task) => !task.snoozedUntil || new Date(task.snoozedUntil).getTime() <= timestamp)
    .map((task) => ({ task, reminder: reminders.find((reminder) => reminder.taskId === task.id) }))
    .filter(({ reminder }) => !reminder?.completedAt && !reminder?.deliveredAt && (!reminder?.snoozedUntil || new Date(reminder.snoozedUntil).getTime() <= timestamp));
}

export function nextDueItem(tasks: Task[], reminders: Reminder[]): DueItem | undefined {
  return tasks
    .filter((task) => task.status !== "completed" && task.dueAt)
    .sort((a, b) => new Date(a.dueAt!).getTime() - new Date(b.dueAt!).getTime())
    .map((task) => ({ task, reminder: reminders.find((reminder) => reminder.taskId === task.id) }))[0];
}
