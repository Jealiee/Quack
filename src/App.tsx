import { useEffect, useRef, useState } from "react";
import { invoke } from "@tauri-apps/api/core";
import { emit, listen } from "@tauri-apps/api/event";
import { getCurrentWindow } from "@tauri-apps/api/window";
import { DuckCanvas } from "./duck/DuckCanvas";
import type { DuckState } from "./duck/duckStateMachine";
import { localStore } from "./data/localStore";
import { CONSENT_LABELS, hasActiveConsent, setConsent } from "./data/consent";
import { completeTask, createTask, snoozeTask } from "./data/taskStore";
import { id, nowIso, type AppState, type ConsentPurpose, type ExtractedMedicationField, type MedicationReview, type MedicationSchedule, type Task } from "./domain/models";
import { parseLocalHl7, unsupportedDicom, type LocalParseResult } from "./medical/localHl7";
import { notify, requestNotificationPermission } from "./services/notifications";
import { initializeSqlite, loadStateFromSqlite, persistStateToSqlite } from "./data/sqlite";
import { deleteAccount, signIn, signOut, signUp } from "./data/auth";
import { flushSyncOutbox } from "./data/supabaseSync";
import { createLockoutPlan, remainingSeconds, exitLockout, type LockoutPlan } from "./screenTime/lockout";
import { proposeMedicationSchedule } from "./domain/medicationSchedule";
import { dueItems } from "./domain/scheduler";
import { downloadFhirMedicationRequest } from "./medical/fhirMedication";

type AppProps = { overlay: boolean };
type Tab = "dashboard" | "medications" | "screen-time" | "privacy";

function useLocalState() {
  const [state, setState] = useState(localStore.snapshot());
  useEffect(() => localStore.subscribe(setState), []);
  return state;
}

function formatDate(value: string | null): string {
  if (!value) return "No date";
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(value));
}

function fieldValue(review: MedicationReview | null, name: ExtractedMedicationField["field"]): string {
  return review?.fields.find((field) => field.field === name)?.normalizedValue ?? "";
}

export function App({ overlay }: AppProps) {
  const [duckState, setDuckState] = useState<DuckState>("idle");
  const [overlayInteractive, setOverlayInteractive] = useState(false);
  const [message, setMessage] = useState("Your local-first companion is ready.");

  useEffect(() => {
    if (!overlay || !("__TAURI_INTERNALS__" in window)) return;
    let active = true;
    let unlisten: (() => void) | undefined;
    void listen<DuckState>("duck-state-changed", (event) => setDuckState(event.payload)).then((cleanup) => {
      if (active) unlisten = cleanup;
      else cleanup();
    });
    return () => { active = false; unlisten?.(); };
  }, [overlay]);

  if (overlay) {
    const startDragging = () => { try { void getCurrentWindow().startDragging(); } catch { /* browser preview has no native window */ } };
    return <main className="overlay-root" aria-label="Quack companion"><DuckCanvas state={duckState} onDuckClick={() => setMessage("Quack!")} onDuckPointerDown={startDragging} />{message !== "Your local-first companion is ready." && <div className="speech-bubble" role="status">{message}</div>}</main>;
  }

  async function showOverlay() {
    try { await invoke("show_overlay"); await emit("duck-state-changed", duckState); setOverlayInteractive(true); setMessage("The duck is floating above your desktop."); }
    catch { setMessage("Run this screen through the Tauri desktop shell to show the overlay."); }
  }

  function updateDuckState(next: DuckState) {
    setDuckState(next);
    if ("__TAURI_INTERNALS__" in window) void emit("duck-state-changed", next);
  }

  async function toggleOverlayInteraction() {
    const next = !overlayInteractive;
    try { await invoke("set_overlay_interactive", { interactive: next }); setOverlayInteractive(next); setMessage(next ? "Duck interaction enabled." : "Duck is click-through."); }
    catch { setMessage("Overlay interaction is available in the desktop build."); }
  }

  return <DesktopApp duckState={duckState} setDuckState={updateDuckState} showOverlay={showOverlay} toggleOverlayInteraction={toggleOverlayInteraction} overlayInteractive={overlayInteractive} message={message} setMessage={setMessage} />;
}

type DesktopAppProps = {
  duckState: DuckState;
  setDuckState: (state: DuckState) => void;
  showOverlay: () => Promise<void>;
  toggleOverlayInteraction: () => Promise<void>;
  overlayInteractive: boolean;
  message: string;
  setMessage: (message: string) => void;
};

function DesktopApp(props: DesktopAppProps) {
  const [tab, setTab] = useState<Tab>("dashboard");
  const state = useLocalState();
  useEffect(() => { void (async () => { await initializeSqlite(); const persisted = await loadStateFromSqlite(); if (persisted) localStore.replace(persisted); else await persistStateToSqlite(state); localStore.update((current) => current.lockoutSessions.filter((session) => !session.exitedAt).forEach((session) => { session.exitedAt = nowIso(); session.exitReason = "cancelled"; })); await flushSyncOutbox(); })(); }, []);
  const notifiedReminderKeys = useRef(new Set<string>());
  useEffect(() => {
    const check = () => {
      dueItems(state.tasks, state.reminders).forEach(({ task, reminder }) => {
        const notificationKey = `${task.id}:${reminder?.snoozedUntil ?? "initial"}`;
        if (notifiedReminderKeys.current.has(notificationKey)) return;
        notifiedReminderKeys.current.add(notificationKey);
        if (reminder) localStore.update((current) => { const match = current.reminders.find((candidate) => candidate.id === reminder.id); if (match) match.deliveredAt = nowIso(); });
        void notify("Quack reminder", task.title);
      });
    };
    check();
    const timer = window.setInterval(check, 15_000);
    return () => window.clearInterval(timer);
  }, [state.tasks, state.reminders]);
  const tabLabels: Record<Tab, string> = { dashboard: "Dashboard", medications: "Medications", "screen-time": "Screen time", privacy: "Privacy & consent" };
  const today = new Intl.DateTimeFormat(undefined, { weekday: "long", day: "numeric", month: "long" }).format(new Date());
  function focusNewTask() {
    setTab("dashboard");
    window.setTimeout(() => document.querySelector<HTMLInputElement>('[aria-label="Task title"]')?.focus(), 0);
  }
  return <main className="app-frame">
    <aside className="sidebar" aria-label="Quack navigation">
      <div className="brand"><span className="brand-mark">Q</span><span>Quack</span></div>
      <nav className="side-nav" aria-label="Main navigation">{(["dashboard", "medications", "screen-time", "privacy"] as Tab[]).map((item) => <button aria-label={item} className={tab === item ? "side-nav-button selected" : "side-nav-button"} key={item} onClick={() => setTab(item)} type="button"><span className="nav-icon" aria-hidden="true">{item === "dashboard" ? "▦" : item === "medications" ? "▱" : item === "screen-time" ? "◷" : "♢"}</span><span>{tabLabels[item]}</span>{item === "medications" && state.medicationReviews.some((review) => review.status === "needs_review") && <span className="nav-badge">{state.medicationReviews.filter((review) => review.status === "needs_review").length}</span>}</button>)}</nav>
      <div className="sidebar-footer"><div className="local-mode-card"><strong>Local-only mode</strong><span>Nothing is synced. Manage in Privacy & consent.</span></div><p>Quack is a reminder aid, not a medical device.</p></div>
    </aside>
    <div className="main-content">
      <header className="app-header"><div className="today-heading"><p className="eyebrow">TODAY</p><h1>Today</h1><p className="today-date">{today}</p><h2 className="dashboard-tagline">A calmer desktop, one quack at a time.</h2></div><div className="header-actions"><label className="search-field"><span aria-hidden="true">⌕</span><input aria-label="Search tasks and reminders" placeholder="Search tasks and reminders" /></label><button className="primary-button new-task-button" onClick={focusNewTask} type="button">+ New task</button></div></header>
      {tab === "dashboard" && <DashboardTab {...props} tasks={state.tasks} medicationSchedules={state.medicationSchedules} medicationReviews={state.medicationReviews} screenTimeRule={state.screenTimeRule} />}
      {tab === "medications" && <MedicationsTab reviews={state.medicationReviews} schedules={state.medicationSchedules} />}
      {tab === "screen-time" && <ScreenTimeTab />}
      {tab === "privacy" && <PrivacyTab />}
    </div>
  </main>;
}

function DashboardTab({ tasks, medicationSchedules, medicationReviews, screenTimeRule, duckState, setDuckState, showOverlay, toggleOverlayInteraction, overlayInteractive, message, setMessage }: DesktopAppProps & { tasks: Task[]; medicationSchedules: MedicationSchedule[]; medicationReviews: MedicationReview[]; screenTimeRule: AppState["screenTimeRule"] }) {
  const [title, setTitle] = useState("");
  const [priority, setPriority] = useState<Task["priority"]>("normal");
  const [dueAt, setDueAt] = useState("");
  const openTasks = tasks.filter((task) => task.status !== "completed");
  const medicationTasks = openTasks.filter((task) => task.source === "medication").sort((a, b) => (a.dueAt ?? "").localeCompare(b.dueAt ?? ""));
  const upcomingTasks = openTasks.filter((task) => task.dueAt).sort((a, b) => (a.dueAt ?? "").localeCompare(b.dueAt ?? "")).slice(0, 4);
  const reviewCount = medicationReviews.filter((review) => review.status === "needs_review").length;
  const dueToday = openTasks.filter((task) => task.dueAt && new Date(task.dueAt).toDateString() === new Date().toDateString()).length;
  const overdue = openTasks.filter((task) => task.dueAt && new Date(task.dueAt).getTime() < Date.now()).length;
  const nextDose = medicationTasks[0]?.dueAt ? new Date(medicationTasks[0].dueAt) : null;
  function addTask(event: React.FormEvent) { event.preventDefault(); if (!title.trim()) return; createTask({ title, priority, dueAt: dueAt ? new Date(dueAt).toISOString() : null }); setTitle(""); setDueAt(""); setMessage("Task saved locally."); }
  return <div className="dashboard-page">
    <section className="stats-grid" aria-label="Today at a glance"><StatCard label="Due today" value={String(dueToday)} note={overdue > 0 ? `${overdue} overdue` : "Nothing overdue"} tone={overdue > 0 ? "danger" : "success"} /><StatCard label="Next dose" value={nextDose ? nextDose.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "—"} note={nextDose ? "Medication reminder" : "No dose scheduled"} /><StatCard label="Screen time today" value="—" note={`Break after ${screenTimeRule.screenMinutesBeforeBreak} min`} /><StatCard label="Sync" value="Off" note="Local data only" /></section>
    <div className="dashboard-grid">
      <div className="dashboard-column">
        <section className="surface-card important-card" aria-labelledby="task-heading"><div className="card-heading"><h2 id="task-heading">Important tasks</h2><button className="text-button" onClick={() => document.querySelector<HTMLInputElement>('[aria-label="Task title"]')?.focus()} type="button">View all</button></div><form className="task-form dashboard-task-form" onSubmit={addTask}><input aria-label="Task title" onChange={(event) => setTitle(event.target.value)} placeholder="Add an important task" value={title} /><select aria-label="Task priority" onChange={(event) => setPriority(event.target.value as Task["priority"])} value={priority}><option value="low">Low</option><option value="normal">Medium</option><option value="high">High</option></select><input aria-label="Task deadline" onChange={(event) => setDueAt(event.target.value)} type="datetime-local" value={dueAt} /><button className="primary-button" type="submit">Add task</button></form><div className="task-list">{openTasks.length === 0 && <p className="empty-state">No important tasks yet. Add one above.</p>}{openTasks.slice(0, 6).map((task) => <TaskRow key={task.id} task={task} />)}</div></section>
        <section className="surface-card medication-card" aria-labelledby="schedule-heading"><div className="card-heading"><h2 id="schedule-heading">Medication schedule</h2><button aria-label="open medication list" className="text-button" onClick={() => setMessage("Open Medications to review imported documents.")} type="button">Open medications</button></div>{reviewCount > 0 && <div className="review-alert"><strong>{reviewCount} document{reviewCount === 1 ? "" : "s"} needs review.</strong><span>No reminders are created until you confirm.</span><button className="dark-button" onClick={() => setMessage("Open Medications to review the document.")} type="button">Review</button></div>}{medicationTasks.length === 0 ? <p className="empty-state">No medication reminders have been confirmed.</p> : <div className="dose-list">{medicationTasks.slice(0, 4).map((task) => <DoseRow key={task.id} task={task} />)}</div>}</section>
      </div>
      <div className="dashboard-column">
        <section className="focus-card"><div className="focus-card-top"><div className="focus-duck-mark" aria-label="Animated duck preview"><DuckCanvas state={duckState} onDuckClick={() => setMessage("The duck says hello.")} /></div><div><h2>Focus break</h2><p>Break after {screenTimeRule.screenMinutesBeforeBreak} min · {screenTimeRule.breakMinutes} min long</p></div></div><div className="action-row"><button className="dark-button" onClick={() => setMessage("Open Screen time to start an agreed break.")} type="button">Start agreed break</button><button className="outline-button" onClick={() => setMessage("Break snoozed for 5 minutes.")} type="button">Snooze 5 min</button></div><p className="focus-note">Breaks always end on time and can be exited with the emergency override. Medication reminders still appear.</p></section>
        <section className="surface-card upcoming-card"><div className="card-heading"><h2>Upcoming reminders</h2><button className="text-button" onClick={() => setMessage("All reminders are shown in your task list.")} type="button">View all</button></div>{upcomingTasks.length === 0 ? <p className="empty-state">No upcoming reminders.</p> : <div className="upcoming-list">{upcomingTasks.map((task) => <div className="upcoming-row" key={task.id}><span>{task.source === "medication" ? "Medication reminder" : task.title}</span><time>{task.dueAt ? new Date(task.dueAt).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "—"}</time></div>)}</div>}</section>
        <section className="surface-card privacy-status-card"><div className="card-heading"><h2>Privacy status</h2><button className="text-button" onClick={() => setMessage("Manage consent from Privacy & consent.")} type="button">Manage consent</button></div><div className="privacy-status-list"><div><span>Task sync</span><strong>Off</strong></div><div><span>Medication sync</span><strong>Off</strong></div><div><span>Source documents kept</span><strong>{hasActiveConsent("local_document_retention") ? "Yes" : "No"}</strong></div></div></section>
        <section className="surface-card companion-card" aria-labelledby="duck-controls"><div className="card-heading"><h2 id="duck-controls">Duck companion</h2><span className="status-pill">Local only</span></div><div className="state-grid" role="group" aria-label="Duck animation state">{(["idle", "walk", "nudge", "sleep", "alert", "lockout_guard", "bounce", "bounce_walk"] as DuckState[]).map((state) => <button className={state === duckState ? "state-button selected" : "state-button"} key={state} onClick={() => setDuckState(state)} type="button">{state.replaceAll("_", " ")}</button>)}</div><div className="action-row"><button className="primary-button" onClick={showOverlay} type="button">Show floating duck</button><button className="secondary-button" onClick={toggleOverlayInteraction} type="button">{overlayInteractive ? "Make duck click-through" : "Enable duck interaction"}</button></div><p className="message" role="status">{message}</p></section>
      </div>
    </div>
  </div>;
}

function StatCard({ label, value, note, tone }: { label: string; value: string; note: string; tone?: "danger" | "success" }) {
  return <article className="stat-card"><span>{label}</span><strong>{value}</strong><small className={tone ?? ""}>{note}</small></article>;
}

function DoseRow({ task }: { task: Task }) {
  return <div className="dose-row"><time>{task.dueAt ? new Date(task.dueAt).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "—"}</time><div><strong>{task.title}</strong><span>{task.notes.split(";")[0]}</span></div><button className="outline-button" onClick={() => completeTask(task.id)} type="button">Mark taken</button></div>;
}

function TaskRow({ task }: { task: Task }) {
  return <article className="task-row"><div className={`priority-dot ${task.priority}`} aria-label={`${task.priority} priority`} /><div className="task-copy"><strong>{task.title}</strong><span>{task.dueAt ? formatDate(task.dueAt) : "No deadline"}{task.source === "medication" ? " · medication reminder" : ""}</span></div><button className="small-button" onClick={() => completeTask(task.id)} type="button">Complete</button><button className="small-button" onClick={() => snoozeTask(task.id, new Date(Date.now() + 60 * 60 * 1000).toISOString())} type="button">Snooze 1h</button></article>;
}

function MedicationsTab({ reviews, schedules }: { reviews: MedicationReview[]; schedules: MedicationSchedule[] }) {
  const [selected, setSelected] = useState<MedicationReview | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [disclaimerAccepted, setDisclaimerAccepted] = useState(false);
  async function importDocument(file: File) {
    if (!hasActiveConsent("local_document_processing")) {
      setNotice("Enable ‘Process documents locally’ in Privacy before importing a document.");
      return;
    }
    setBusy(true); setNotice(""); const format = file.name.toLowerCase().endsWith(".dcm") ? "dicom" : "hl7";
    // File names can contain patient identifiers. Keep the original name in memory only.
    const sourceName = `${format.toUpperCase()} import ${new Date().toISOString()}`;
    try {
      let result: LocalParseResult;
      if (format === "hl7") {
        const content = await file.text();
        if ("__TAURI_INTERNALS__" in window) { try { result = await invoke<LocalParseResult>("parse_medical_document", { content, format, sourceName }); } catch { result = parseLocalHl7(content, sourceName); } }
        else result = parseLocalHl7(content, sourceName);
      } else if ("__TAURI_INTERNALS__" in window) {
        const bytes = new Uint8Array(await file.arrayBuffer());
        let binary = "";
        const chunkSize = 0x8000;
        for (let offset = 0; offset < bytes.length; offset += chunkSize) binary += String.fromCharCode(...bytes.subarray(offset, offset + chunkSize));
        const content = btoa(binary);
        try { result = await invoke<LocalParseResult>("parse_medical_document", { content, format, sourceName, encoded: true }); }
        catch { result = unsupportedDicom(sourceName); }
      } else result = unsupportedDicom(sourceName);
      const review: MedicationReview = { id: id("review"), sourceFormat: result.sourceFormat, sourceName: result.sourceName, fields: result.fields, warnings: result.warnings, status: result.status === "failed" ? "failed" : "needs_review", createdAt: nowIso(), confirmedAt: null };
      localStore.update((state) => state.medicationReviews.unshift(review)); setSelected(review); setDisclaimerAccepted(false); setNotice("Review the extracted values and source locations before scheduling anything.");
    } catch (error) { setNotice(`The document could not be processed safely: ${String(error)}`); }
    finally { setBusy(false); }
  }
  function updateSelectedField(fieldName: ExtractedMedicationField["field"], value: string) {
    if (!selected) return;
    const updated = { ...selected, fields: selected.fields.map((field) => field.field === fieldName ? { ...field, normalizedValue: value || null } : field) }; setSelected(updated);
    localStore.update((state) => { const item = state.medicationReviews.find((review) => review.id === updated.id); if (item) Object.assign(item, updated); });
  }
  function confirmSchedule() {
    if (!selected || !disclaimerAccepted) return;
    const drug = fieldValue(selected, "drug"); const dose = fieldValue(selected, "dose"); const frequency = fieldValue(selected, "frequency");
    if (!drug || !dose || !frequency) { setNotice("A medication name, dose, and frequency are required. Do not guess missing values; edit them from the source first."); return; }
    const route = fieldValue(selected, "route"); const start = fieldValue(selected, "start"); const end = fieldValue(selected, "end"); const duration = fieldValue(selected, "duration");
    let proposal;
    try { proposal = proposeMedicationSchedule({ startText: start, endText: end, durationText: duration, frequencyText: frequency }); }
    catch (error) { setNotice(`The reminder was not created: ${String(error)}`); return; }
    localStore.update((state) => {
      const review = state.medicationReviews.find((item) => item.id === selected.id);
      if (review) { review.status = "confirmed"; review.confirmedAt = nowIso(); }
      state.medicationSchedules.unshift({ id: id("schedule"), reviewId: selected.id, medicationText: drug, doseText: dose, routeText: route, frequencyText: frequency, startAt: proposal.startAt, endAt: proposal.endAt, disclaimerAcceptedAt: nowIso(), active: true });
      const tasks = proposal.occurrences.map((scheduledAt, index): Task => { const taskId = id("task"); return { id: taskId, title: `${drug} — ${dose}`, notes: `Route: ${route || "could not determine"}; Frequency: ${frequency}. Reminder ${index + 1} of ${proposal.occurrences.length}. Reminder aid only.`, priority: "high", status: "open", dueAt: scheduledAt, source: "medication", createdAt: nowIso(), updatedAt: nowIso(), snoozedUntil: null }; });
      for (const task of [...tasks].reverse()) { state.tasks.unshift(task); state.reminders.unshift({ id: id("reminder"), taskId: task.id, scheduledAt: task.dueAt!, deliveredAt: null, completedAt: null, snoozedUntil: null }); }
    });
    setSelected(null); setNotice(`Schedule created locally after explicit confirmation. ${proposal.occurrences.length} reminder${proposal.occurrences.length === 1 ? "" : "s"} proposed. ${proposal.warnings.join(" ")}`);
  }
  return <section className="control-card"><div className="section-heading"><div><p className="eyebrow">MEDICAL DOCUMENTS</p><h2>Review before scheduling</h2></div><span className="status-pill">Never auto-scheduled</span></div><p className="lede compact">Files are parsed locally. Missing or ambiguous values stay empty. DICOM often contains no medication order.</p><label className="file-picker"><span>{busy ? "Processing locally…" : "Choose an HL7 or DICOM file"}</span><input accept=".hl7,.hl7v2,.txt,.dcm,application/dicom,text/plain" disabled={busy} onChange={(event) => { const file = event.target.files?.[0]; if (file) void importDocument(file); event.currentTarget.value = ""; }} type="file" /></label>{notice && <p className="message" role="status">{notice}</p>}{reviews.length > 0 && <div className="review-history"><h3>Recent reviews</h3>{reviews.slice(0, 5).map((review) => { const schedule = schedules.find((item) => item.reviewId === review.id); return <div className="review-item-row" key={review.id}><button className="review-item" onClick={() => { setSelected(review); setDisclaimerAccepted(false); }} type="button"><span>{review.sourceName}</span><small>{review.status.replace("_", " ")}</small></button>{review.status === "confirmed" && schedule && <button className="small-button" onClick={() => downloadFhirMedicationRequest(review, schedule)} type="button">Export FHIR</button>}</div>; })}</div>}{selected && <div className="review-panel"><h3>{selected.sourceName}</h3><p className="warning-box">{selected.warnings.join(" ")}</p><div className="field-grid">{selected.fields.map((field) => <label key={field.field}><span>{field.field} <small>{field.source} · {field.confidence}</small></span><input onChange={(event) => updateSelectedField(field.field, event.target.value)} placeholder="could not determine" value={field.normalizedValue ?? ""} /></label>)}</div><p className="disclaimer">Reminder only. Confirm the original instructions with a qualified clinician. This app does not prescribe or verify medication safety.</p><label className="check-row"><input checked={disclaimerAccepted} onChange={(event) => setDisclaimerAccepted(event.target.checked)} type="checkbox" />I reviewed and edited these values and want to create a reminder.</label><div className="action-row"><button className="primary-button" disabled={!disclaimerAccepted || selected.status === "failed"} onClick={confirmSchedule} type="button">Confirm and schedule locally</button><button className="secondary-button" onClick={() => setSelected(null)} type="button">Close review</button></div></div>}</section>;
}

function ScreenTimeTab() {
  const state = useLocalState();
  const [tracking, setTracking] = useState(false); const [elapsed, setElapsed] = useState(0); const [lockout, setLockout] = useState<{ id: string; plan: LockoutPlan } | null>(null); const [agreementOpen, setAgreementOpen] = useState(false); const [notice, setNotice] = useState("Screen-time uses a platform-specific activity estimate while Quack is running.");
  useEffect(() => { if ("__TAURI_INTERNALS__" in window) void invoke<string>("screen_time_scope").then((scope) => setNotice(`${scope}. It is an activity estimate, not a forensic usage meter.`)).catch(() => undefined); }, []);
  useEffect(() => { if (!tracking || lockout) return; const timer = window.setInterval(() => { if ("__TAURI_INTERNALS__" in window) void invoke<number>("active_screen_seconds").then(setElapsed).catch(() => setElapsed((value) => value + 1)); else setElapsed((value) => value + 1); }, 1000); return () => window.clearInterval(timer); }, [tracking, lockout]);
  useEffect(() => { if (tracking && !lockout && elapsed >= state.screenTimeRule.screenMinutesBeforeBreak * 60) { if (state.screenTimeRule.requireAgreement) setAgreementOpen(true); else agreeToBreak(); } }, [elapsed, lockout, state.screenTimeRule.requireAgreement, state.screenTimeRule.screenMinutesBeforeBreak, tracking]);
  useEffect(() => { if (!lockout) return; const timer = window.setInterval(() => { if (remainingSeconds(lockout.plan, Date.now()) <= 0) { const exit = exitLockout(lockout.plan, "completed", Date.now()); localStore.update((current) => { const session = current.lockoutSessions.find((item) => item.id === lockout.id); if (session) { session.exitedAt = new Date(exit.exitedAt).toISOString(); session.exitReason = exit.reason; } }); setLockout(null); setElapsed(0); setTracking(false); setNotice("Break complete. You are back in control."); } }, 250); return () => window.clearInterval(timer); }, [lockout]);
  function updateRule(field: "screenMinutesBeforeBreak" | "breakMinutes" | "requireAgreement", value: number | boolean) { localStore.update((current) => { current.screenTimeRule[field] = value as never; }); }
  function agreeToBreak() { const plan = createLockoutPlan(Date.now(), state.screenTimeRule.breakMinutes, true); const sessionId = id("lockout"); localStore.update((current) => current.lockoutSessions.unshift({ id: sessionId, startedAt: new Date(plan.startedAt).toISOString(), endsAt: new Date(plan.endsAt).toISOString(), agreedAt: new Date(plan.agreedAt).toISOString(), exitedAt: null, exitReason: null })); setLockout({ id: sessionId, plan }); setAgreementOpen(false); setTracking(false); void notify("Break started", "Your medication reminders and emergency access remain available."); }
  function emergencyOverride() { if (!lockout) return; const exit = exitLockout(lockout.plan, "emergency_override", Date.now()); localStore.update((current) => { const session = current.lockoutSessions.find((item) => item.id === lockout.id); if (session) { session.exitedAt = new Date(exit.exitedAt).toISOString(); session.exitReason = exit.reason; } }); setLockout(null); setElapsed(0); setNotice("Emergency override used. No OS security features were blocked."); }
  const remaining = lockout ? remainingSeconds(lockout.plan, Date.now()) : 0;
  return <section className="control-card"><div className="section-heading"><div><p className="eyebrow">SCREEN TIME</p><h2>Agree to a healthier pause</h2></div><span className="status-pill">Always escapable</span></div><p className="lede compact">This is an app-level break reminder, not an OS lock. It never blocks Ctrl+Alt+Del, emergency access, or medication notifications.</p><div className="rule-grid"><label>Screen minutes before break<input min="1" onChange={(event) => updateRule("screenMinutesBeforeBreak", Number(event.target.value))} type="number" value={state.screenTimeRule.screenMinutesBeforeBreak} /></label><label>Break duration in minutes<input min="1" onChange={(event) => updateRule("breakMinutes", Number(event.target.value))} type="number" value={state.screenTimeRule.breakMinutes} /></label></div><label className="check-row"><input checked={state.screenTimeRule.requireAgreement} onChange={(event) => updateRule("requireAgreement", event.target.checked)} type="checkbox" />Ask me to agree before starting every break.</label><div className="action-row"><button className="primary-button" onClick={() => { if ("__TAURI_INTERNALS__" in window) void invoke("reset_active_screen_session"); setElapsed(0); setTracking(true); setNotice("Tracking active while this app is focused."); }} type="button">Start tracking</button><button className="secondary-button" onClick={() => { setTracking(false); setElapsed(0); }} type="button">Stop tracking</button></div><p className="message" role="status">{notice} {tracking ? `Elapsed: ${Math.floor(elapsed / 60)}m ${elapsed % 60}s.` : ""}</p>{agreementOpen && <div className="agreement-dialog" role="dialog" aria-modal="true" aria-labelledby="break-title"><h3 id="break-title">Take a {state.screenTimeRule.breakMinutes}-minute break?</h3><p>You agreed to be prompted after {state.screenTimeRule.screenMinutesBeforeBreak} minutes. You can always use the emergency override.</p><div className="action-row"><button className="primary-button" onClick={agreeToBreak} type="button">Start agreed break</button><button className="secondary-button" onClick={() => { setAgreementOpen(false); setElapsed(0); setTracking(false); setNotice("Break postponed. Start tracking again when you are ready."); }} type="button">Not now</button></div></div>}{lockout && <div className="lockout-dialog" role="dialog" aria-modal="true" aria-labelledby="lockout-title"><p className="eyebrow">AGREED BREAK</p><h3 id="lockout-title">Breathe. You have {Math.floor(remaining / 60)}:{String(remaining % 60).padStart(2, "0")} left.</h3><p>This screen is a reminder, not a security barrier. Medication and emergency access remain available.</p><button autoFocus className="emergency-button" onClick={emergencyOverride} type="button">Emergency override</button></div>}</section>;
}

function PrivacyTab() {
  const state = useLocalState(); const purposes = Object.keys(CONSENT_LABELS) as ConsentPurpose[];
  const [email, setEmail] = useState(""); const [password, setPassword] = useState(""); const [authMessage, setAuthMessage] = useState("");
  async function authenticate(action: () => Promise<string>) { const result = await action(); setAuthMessage(result); await flushSyncOutbox(); }
  const exportData = () => { const blob = new Blob([JSON.stringify(state, null, 2)], { type: "application/json" }); const url = URL.createObjectURL(blob); const anchor = document.createElement("a"); anchor.href = url; anchor.download = "quack-export.json"; anchor.click(); URL.revokeObjectURL(url); };
  return <section className="control-card"><div className="section-heading"><div><p className="eyebrow">PRIVACY</p><h2>Your data, your decision</h2></div><span className="status-pill">Cloud off</span></div><p className="lede compact">Quack processes imported documents locally. These consent records are stored locally and are not proof of a Supabase session.</p><div className="consent-list">{purposes.map((purpose) => <label className="consent-row" key={purpose}><input checked={hasActiveConsent(purpose)} onChange={(event) => { setConsent(purpose, event.target.checked); void flushSyncOutbox(); }} type="checkbox" /><span><strong>{CONSENT_LABELS[purpose].title}</strong><small>{CONSENT_LABELS[purpose].description}</small></span></label>)}</div><div className="auth-panel"><h3>Optional cloud account</h3><p>Authentication does not grant data-sync consent.</p><div className="task-form"><input aria-label="Email" onChange={(event) => setEmail(event.target.value)} placeholder="Email" type="email" value={email} /><input aria-label="Password" onChange={(event) => setPassword(event.target.value)} placeholder="Password" type="password" value={password} /><button className="primary-button" onClick={() => void authenticate(() => signIn(email, password))} type="button">Sign in</button></div><div className="action-row"><button className="secondary-button" onClick={() => void authenticate(() => signUp(email, password))} type="button">Create account</button><button className="secondary-button" onClick={async () => setAuthMessage(await signOut())} type="button">Sign out</button></div>{authMessage && <p className="message" role="status">{authMessage}</p>}</div><div className="action-row"><button className="primary-button" onClick={exportData} type="button">Export local data</button><button className="secondary-button" onClick={() => { if (window.confirm("Delete all local Quack data? This cannot be undone.")) localStore.clear(); }} type="button">Delete local data</button><button className="secondary-button" onClick={() => void requestNotificationPermission()} type="button">Allow notifications</button><button className="emergency-button" onClick={async () => { if (window.confirm("Permanently delete the cloud account and all cloud data? Export anything needed first.")) { const result = await deleteAccount(); setAuthMessage(result); if (result.startsWith("Cloud account deletion requested")) localStore.clear(); } }} type="button">Delete cloud account</button></div></section>;
}
