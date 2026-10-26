import { EMPTY_STATE, type AppState } from "../domain/models";
import { persistStateToSqlite } from "./sqlite";

const STORAGE_KEY = "quack.local-state.v1";

function cloneDefault(): AppState {
  return JSON.parse(JSON.stringify(EMPTY_STATE)) as AppState;
}

export function loadLocalState(): AppState {
  if (typeof localStorage === "undefined") return cloneDefault();
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return cloneDefault();
    return { ...cloneDefault(), ...JSON.parse(raw) } as AppState;
  } catch {
    return cloneDefault();
  }
}

export function saveLocalState(state: AppState): void {
  if (typeof localStorage === "undefined") return;
  localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
}

export function clearLocalState(): void {
  if (typeof localStorage === "undefined") return;
  localStorage.removeItem(STORAGE_KEY);
}

export type LocalStateListener = (state: AppState) => void;

export class LocalStore {
  private state: AppState;
  private listeners = new Set<LocalStateListener>();

  constructor() {
    this.state = loadLocalState();
  }

  snapshot(): AppState {
    return JSON.parse(JSON.stringify(this.state)) as AppState;
  }

  update(mutator: (state: AppState) => void): AppState {
    const next = this.snapshot();
    mutator(next);
    this.state = next;
    saveLocalState(next);
    void persistStateToSqlite(next);
    this.listeners.forEach((listener) => listener(this.snapshot()));
    return this.snapshot();
  }

  replace(next: AppState): AppState {
    this.state = JSON.parse(JSON.stringify(next)) as AppState;
    saveLocalState(this.state);
    this.listeners.forEach((listener) => listener(this.snapshot()));
    return this.snapshot();
  }

  subscribe(listener: LocalStateListener): () => void {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  clear(): AppState {
    this.state = JSON.parse(JSON.stringify(EMPTY_STATE)) as AppState;
    clearLocalState();
    void persistStateToSqlite(this.state);
    this.listeners.forEach((listener) => listener(this.snapshot()));
    return this.snapshot();
  }
}

export const localStore = new LocalStore();
