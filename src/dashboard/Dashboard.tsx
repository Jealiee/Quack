import { useMemo, useState, type FormEvent } from "react";
import { DuckCanvas } from "../duck/DuckCanvas";
import type { DuckState } from "../duck/duckStateMachine";
import { completeTask, createTask, snoozeTask } from "../data/taskStore";
import { dueItems } from "../domain/scheduler";
import type { AppState, ConsentRecord, MedicationReview, MedicationSchedule, Task } from "../domain/models";

export type DashboardTabName = "dashboard" | "medications" | "screen-time" | "privacy";

export type DashboardProps = {
  tasks: Task[];
  reminders: AppState["reminders"];
  medicationSchedules: MedicationSchedule[];
  medicationReviews: MedicationReview[];
  screenTimeRule: AppState["screenTimeRule"];
  consents: ConsentRecord[];
  syncOutboxCount: number;
  duckState: DuckState;
  setDuckState: (state: DuckState) => void;
  showOverlay: () => Promise<void>;
  hideOverlay: () => Promise<void>;
  overlayVisible: boolean;
  toggleOverlayInteraction: () => Promise<void>;
  overlayInteractive: boolean;
  message: string;
  setMessage: (message: string) => void;
  onNavigate: (tab: DashboardTabName) => void;
};

function formatDate(value: string | null): string {
  if (!value) return "No deadline";
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(value));
}

function formatTime(value: string | null): string {
  if (!value) return "—";
  return new Intl.DateTimeFormat(undefined, { hour: "2-digit", minute: "2-digit" }).format(new Date(value));
}

function priorityLabel(priority: Task["priority"]): string {
  return priority === "normal" ? "Medium" : priority[0].toUpperCase() + priority.slice(1);
}

function duckStateLabel(state: DuckState): string {
  return state === "lockout_guard" ? "Lockout guard" : state.replaceAll("_", " ").replace(/^[a-z]/, (letter) => letter.toUpperCase());
}

export function Dashboard({
  tasks,
  reminders,
  medicationSchedules,
  medicationReviews,
  screenTimeRule,
  consents,
  syncOutboxCount,
  duckState,
  setDuckState,
  showOverlay,
  hideOverlay,
  overlayVisible,
  toggleOverlayInteraction,
  overlayInteractive,
  message,
  setMessage,
  onNavigate
}: DashboardProps) {
  const [title, setTitle] = useState("");
  const [priority, setPriority] = useState<Task["priority"]>("normal");
  const [dueAt, setDueAt] = useState("");
  const openTasks = useMemo(() => tasks.filter((task) => task.status !== "completed"), [tasks]);
  const dueNow = useMemo(() => dueItems(tasks, reminders), [tasks, reminders]);
  const dueNowIds = useMemo(() => new Set(dueNow.map(({ task }) => task.id)), [dueNow]);
  const upcomingTasks = useMemo(() => openTasks.filter((task) => task.dueAt).sort((a, b) => new Date(a.dueAt!).getTime() - new Date(b.dueAt!).getTime()).slice(0, 5), [openTasks]);
  const medicationTasks = useMemo(() => openTasks.filter((task) => task.source === "medication").sort((a, b) => new Date(a.dueAt ?? 0).getTime() - new Date(b.dueAt ?? 0).getTime()), [openTasks]);
  const activeSchedules = medicationSchedules.filter((schedule) => schedule.active);
  const reviewsWaiting = medicationReviews.filter((review) => review.status === "needs_review");
  const dueToday = openTasks.filter((task) => task.dueAt && new Date(task.dueAt).toDateString() === new Date().toDateString()).length;
  const overdue = openTasks.filter((task) => task.dueAt && new Date(task.dueAt).getTime() < Date.now()).length;
  const nextDose = medicationTasks.find((task) => task.dueAt) ?? null;
  const grantedConsents = consents.filter((consent) => consent.granted && !consent.revokedAt).length;

  function addTask(event: FormEvent) {
    event.preventDefault();
    if (!title.trim()) return;
    createTask({ title, priority, dueAt: dueAt ? new Date(dueAt).toISOString() : null });
    setTitle("");
    setDueAt("");
    setDuckState("bounce");
    setMessage("Task saved locally. Nice work getting it out of your head.");
  }

  function complete(task: Task) {
    completeTask(task.id);
    setDuckState("bounce");
    setMessage(`${task.title} completed locally.`);
  }

  function snooze(task: Task) {
    snoozeTask(task.id, new Date(Date.now() + 60 * 60 * 1000).toISOString());
    setDuckState("nudge");
    setMessage(`${task.title} snoozed for one hour.`);
  }

  return <div className="dashboard-page">
    <section className="dashboard-bento" aria-label="Quack dashboard">
      <article className="dashboard-tile companion-tile tile-wide tile-entrance" aria-labelledby="companion-title">
        <div className="tile-topline"><span className="tile-status"><span className="status-dot" />{duckStateLabel(duckState)} · floating</span><span className="tile-kicker">Your companion</span></div>
        <div className="companion-stage"><div className="companion-orbit" aria-hidden="true" /><DuckCanvas state={duckState} onDuckClick={() => setMessage("Quack! The duck is right here.")} /><div className="companion-bubble" role="status">{message === "Your local-first companion is ready." ? "Ready when you are." : message}</div></div>
        <div className="companion-copy"><div><p className="eyebrow">QUACK / LOCAL-FIRST DESKTOP COMPANION</p><h2 id="companion-title">A calmer desktop, one quack at a time.</h2><p>Tasks, reminders, and health data stay on this device by default.</p></div><div className="companion-actions"><button className="dark-button" onClick={() => void (overlayVisible ? hideOverlay() : showOverlay())} type="button">{overlayVisible ? "Hide overlay" : "Show overlay"}</button><button className="light-button" onClick={() => void toggleOverlayInteraction()} type="button">{overlayInteractive ? "Click-through" : "Enable interaction"}</button></div></div>
        <div className="companion-stats"><Stat label="Done" value={String(tasks.filter((task) => task.status === "completed").length)} /><Stat label="Open" value={String(openTasks.length)} /><Stat label="Streak" value="—" /></div>
      </article>

      <article className="dashboard-tile tasks-tile tile-large tile-entrance" aria-labelledby="tasks-title">
        <TileHeader id="tasks-title" icon="✓" title="Today's tasks" action={<span className="tile-count">{openTasks.length ? `${Math.min(openTasks.length, 6)} open` : "Empty"}</span>} />
        <form className="quick-add" onSubmit={addTask}><input aria-label="Task title" onChange={(event) => setTitle(event.target.value)} placeholder="Add an important task" value={title} /><div className="quick-add-row"><div className="priority-chips" aria-label="Task priority" role="group">{(["low", "normal", "high"] as Task["priority"][]).map((level) => <button aria-pressed={priority === level} className={priority === level ? `priority-chip selected ${level}` : `priority-chip ${level}`} key={level} onClick={() => setPriority(level)} type="button">{priorityLabel(level)}</button>)}</div><select aria-label="Task priority" className="visually-hidden" onChange={(event) => setPriority(event.target.value as Task["priority"])} value={priority}><option value="low">Low</option><option value="normal">Medium</option><option value="high">High</option></select><input aria-label="Task deadline" onChange={(event) => setDueAt(event.target.value)} type="datetime-local" value={dueAt} /><button className="dark-button" type="submit">Add task</button></div></form>
        <div className="tile-task-list">{openTasks.length === 0 ? <EmptyState icon="✦" title="Nothing pressing right now" detail="Add a task above and let the duck keep it visible." /> : openTasks.slice(0, 6).map((task, index) => <TaskItem due={dueNowIds.has(task.id)} index={index} key={task.id} onComplete={() => complete(task)} onSnooze={() => snooze(task)} task={task} />)}</div>
      </article>

      <article className="dashboard-tile reminders-tile tile-medium tile-entrance" aria-labelledby="reminders-title"><TileHeader id="reminders-title" icon="◷" title="Upcoming reminders" action={<button className="tile-link" onClick={() => setMessage("All reminders are shown in your task list.")} type="button">View all</button>} /><div className="reminder-list">{upcomingTasks.length === 0 ? <EmptyState icon="◌" title="No upcoming reminders" detail="Deadlines and medication doses will appear here." /> : upcomingTasks.map((task) => <div className={dueNowIds.has(task.id) ? "reminder-row due" : "reminder-row"} key={task.id}><span className="reminder-marker" /><div><strong>{task.source === "medication" ? "Medication reminder" : task.title}</strong><small>{dueNowIds.has(task.id) ? "Due now" : formatDate(task.dueAt)}</small></div><time>{formatTime(task.dueAt)}</time></div>)}</div></article>

      <article className="dashboard-tile medications-summary-tile tile-medium tile-entrance" aria-labelledby="medications-summary-title"><TileHeader id="medications-summary-title" icon="▱" title="Medications" action={<button aria-label="open medication summary" className="tile-link" onClick={() => onNavigate("medications")} type="button">Open</button>} /><div className="summary-metric"><strong>{activeSchedules.length}</strong><span>active schedule{activeSchedules.length === 1 ? "" : "s"}</span></div>{reviewsWaiting.length > 0 ? <button className="review-strip" onClick={() => onNavigate("medications")} type="button"><span className="review-count">{reviewsWaiting.length}</span><span><strong>Document needs review</strong><small>Nothing is scheduled until you confirm.</small></span><span className="arrow">→</span></button> : <EmptyState icon="✓" title="No documents waiting" detail="Import an HL7 or DICOM file from Medications." />}</article>

      <article className="dashboard-tile focus-summary-tile tile-medium tile-entrance" aria-labelledby="focus-title"><TileHeader id="focus-title" icon="◴" title="Screen time" action={<span className="tile-count">Local estimate</span>} /><div className="focus-summary-body"><ProgressRing progress={0} label="Ready" /><div><p>After {screenTimeRule.screenMinutesBeforeBreak} minutes · {screenTimeRule.breakMinutes} min break</p><button className="dark-button" onClick={() => onNavigate("screen-time")} type="button">Start break</button></div></div><p className="safety-note">Always escapable. Medication reminders and emergency access remain available.</p></article>

      <article className="dashboard-tile privacy-summary-tile tile-medium tile-entrance" aria-labelledby="privacy-title"><TileHeader id="privacy-title" icon="♢" title="Privacy & sync" action={<button className="tile-link" onClick={() => onNavigate("privacy")} type="button">Manage</button>} /><div className="privacy-summary"><div><span>Mode</span><strong>Local-only</strong></div><div><span>Active consents</span><strong>{grantedConsents}</strong></div><div><span>Sync outbox</span><strong>{syncOutboxCount}</strong></div></div><p className="privacy-note">Nothing leaves this device without granular consent.</p></article>
    </section>
  </div>;
}

function TileHeader({ id, icon, title, action }: { id?: string; icon: string; title: string; action?: React.ReactNode }) {
  return <header className="tile-header"><div className="tile-title"><span className="tile-icon" aria-hidden="true">{icon}</span><h2 id={id}>{title}</h2></div>{action}</header>;
}

function Stat({ label, value }: { label: string; value: string }) {
  return <div className="companion-stat"><strong>{value}</strong><span>{label}</span></div>;
}

function TaskItem({ task, due, index, onComplete, onSnooze }: { task: Task; due: boolean; index: number; onComplete: () => void; onSnooze: () => void }) {
  return <article className="dashboard-task" style={{ "--task-index": index } as React.CSSProperties}><span className={`task-priority ${task.priority}`} aria-label={`${task.priority} priority`} /><div className="dashboard-task-copy"><strong>{task.title}</strong><small className={due ? "task-due" : ""}>{due ? "Due now" : task.dueAt ? formatDate(task.dueAt) : "No deadline"}{task.source === "medication" ? " · medication reminder" : ""}</small></div><span className={`priority-badge ${task.priority}`}>{priorityLabel(task.priority)}</span><button className="task-action" onClick={onComplete} type="button">Complete</button><button className="task-action" onClick={onSnooze} type="button">Snooze</button></article>;
}

function EmptyState({ icon, title, detail }: { icon: string; title: string; detail: string }) {
  return <div className="empty-state"><span className="empty-icon" aria-hidden="true">{icon}</span><strong>{title}</strong><span>{detail}</span></div>;
}

function ProgressRing({ progress, label }: { progress: number; label: string }) {
  return <div className="progress-ring" style={{ "--progress": `${progress * 360}deg` } as React.CSSProperties}><div><strong>{label}</strong><small>{progress}%</small></div></div>;
}
