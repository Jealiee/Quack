import Database from "@tauri-apps/plugin-sql";
import { EMPTY_STATE, type AppState } from "../domain/models";

let database: Awaited<ReturnType<typeof Database.load>> | null = null;

export async function initializeSqlite(): Promise<void> {
  if (typeof window === "undefined" || !("__TAURI_INTERNALS__" in window) || database) return;
  database = await Database.load("sqlite:quack.db");
  await database.execute("create table if not exists app_state (id integer primary key check (id = 1), state_json text not null, updated_at text not null)");
}

export async function persistStateToSqlite(state: AppState): Promise<void> {
  if (typeof window === "undefined" || !("__TAURI_INTERNALS__" in window)) return;
  await initializeSqlite();
  if (!database) return;
  await database.execute(
    "insert into app_state (id, state_json, updated_at) values (1, $1, $2) on conflict(id) do update set state_json = excluded.state_json, updated_at = excluded.updated_at",
    [JSON.stringify(state), new Date().toISOString()]
  );
}

export async function loadStateFromSqlite(): Promise<AppState | null> {
  if (typeof window === "undefined" || !("__TAURI_INTERNALS__" in window)) return null;
  await initializeSqlite();
  if (!database) return null;
  const rows = await database.select<Array<{ state_json: string }>>("select state_json from app_state where id = 1");
  return rows[0] ? { ...EMPTY_STATE, ...JSON.parse(rows[0].state_json) } as AppState : null;
}
