import { useState, type FormEvent } from "react";
import { createTask } from "../data/taskStore";
import type { Priority } from "../domain/models";

type TaskComposerProps = { onClose: () => void; onSaved?: () => void };

export function TaskComposer({ onClose, onSaved }: TaskComposerProps) {
  const [title, setTitle] = useState("");
  const [priority, setPriority] = useState<Priority>("normal");
  const [dueAt, setDueAt] = useState("");
  const [error, setError] = useState("");
  function submit(event: FormEvent) {
    event.preventDefault();
    if (!title.trim()) { setError("A task title is required."); return; }
    createTask({ title, priority, dueAt: dueAt ? new Date(dueAt).toISOString() : null });
    onSaved?.();
    onClose();
  }
  return <div aria-labelledby="task-composer-title" aria-modal="true" className="modal-backdrop" onMouseDown={onClose} role="dialog">
    <form className="task-composer" onMouseDown={(event) => event.stopPropagation()} onSubmit={submit}>
      <div className="section-heading"><div><p className="eyebrow">NEW TASK</p><h2 id="task-composer-title">Create a task</h2></div><button aria-label="Close task composer" className="task-action" onClick={onClose} type="button">Close</button></div>
      <label>Task title<input autoFocus aria-label="New task title" onChange={(event) => { setTitle(event.target.value); setError(""); }} value={title} /></label>
      <label>Priority<select aria-label="New task priority" onChange={(event) => setPriority(event.target.value as Priority)} value={priority}><option value="low">Low</option><option value="normal">Medium</option><option value="high">High</option></select></label>
      <label>Deadline <small>(optional)</small><input aria-label="New task deadline" onChange={(event) => setDueAt(event.target.value)} type="datetime-local" value={dueAt} /></label>
      {error && <p className="message" role="alert">{error}</p>}
      <div className="action-row"><button className="primary-button" type="submit">Save task</button><button className="secondary-button" onClick={onClose} type="button">Cancel</button></div>
    </form>
  </div>;
}
