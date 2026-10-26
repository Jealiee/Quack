import { useEffect, useRef, useState } from "react";
import { DuckCanvas } from "./DuckCanvas";
import type { DuckState } from "./duckStateMachine";

export type DuckMenuAction = "create-task" | "import-medical-document" | "start-break";

type DuckRadialMenuProps = {
  state: DuckState;
  onAction: (action: DuckMenuAction) => void;
  onMenuChange?: (open: boolean) => void;
  onDuckPointerDown?: () => void;
  onDuckPointerUp?: () => void;
};

const actions: Array<{ id: DuckMenuAction; label: string; icon: string }> = [
  { id: "create-task", label: "Create task", icon: "+" },
  { id: "import-medical-document", label: "Add medical documents", icon: "✚" },
  { id: "start-break", label: "Start a break", icon: "◷" }
];

export function DuckRadialMenu({ state, onAction, onMenuChange, onDuckPointerDown, onDuckPointerUp }: DuckRadialMenuProps) {
  const [open, setOpen] = useState(false);
  const closeTimer = useRef<number | null>(null);
  const rootRef = useRef<HTMLDivElement>(null);

  function setOpenState(next: boolean) {
    if (closeTimer.current) window.clearTimeout(closeTimer.current);
    setOpen(next);
    onMenuChange?.(next);
  }

  function scheduleClose() {
    if (closeTimer.current) window.clearTimeout(closeTimer.current);
    closeTimer.current = window.setTimeout(() => setOpenState(false), 180);
  }

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpenState(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      if (closeTimer.current) window.clearTimeout(closeTimer.current);
    };
  }, []);

  return <div ref={rootRef} className={open ? "duck-radial-menu is-open" : "duck-radial-menu"} onMouseEnter={() => setOpenState(true)} onMouseLeave={scheduleClose}>
    <DuckCanvas state={state} onDuckPointerDown={onDuckPointerDown} onDuckPointerUp={onDuckPointerUp} onDuckClick={() => setOpenState(!open)} />
    <div aria-label="Duck quick actions" className="duck-radial-actions" role="menu">
      {actions.map((action) => <button aria-label={action.label} className={`duck-radial-action ${action.id}`} key={action.id} onClick={() => { setOpenState(false); onAction(action.id); }} role="menuitem" tabIndex={open ? 0 : -1} type="button">
        <span aria-hidden="true" className="duck-radial-icon">{action.icon}</span><span>{action.label}</span>
      </button>)}
    </div>
  </div>;
}
