import { createClient, type SupabaseClient } from "@supabase/supabase-js";
import { hasActiveConsent } from "./consent";
import { id, nowIso, type ConsentPurpose, type ConsentRecord, type SyncOutboxItem, type Task } from "../domain/models";
import { localStore } from "./localStore";

let client: SupabaseClient | null = null;

export function getSupabaseClient(): SupabaseClient | null {
  const url = import.meta.env.VITE_SUPABASE_URL;
  const anonKey = import.meta.env.VITE_SUPABASE_ANON_KEY;
  if (!url || !anonKey) return null;
  client ??= createClient(url, anonKey, { auth: { persistSession: true, autoRefreshToken: true } });
  return client;
}

/** Ordinary tasks only. Medication-derived records never enter this table. */
export async function syncTask(task: Task): Promise<"synced" | "offline" | "not_consented"> {
  if (task.source === "medication") return "not_consented";
  if (!hasActiveConsent("cloud_tasks")) return "not_consented";
  const supabase = getSupabaseClient();
  if (!supabase) { queueTask(task); return "offline"; }
  const { data: session } = await supabase.auth.getSession();
  if (!session.session) { queueTask(task); return "offline"; }
  const result = await upsertTask(supabase, session.session.user.id, task);
  if (result === "offline") queueTask(task); else removeOutboxTask(task.id);
  return result;
}

const CLOUD_CONSENT_PURPOSES: ConsentPurpose[] = ["cloud_tasks", "cloud_medication_schedules", "cloud_health_data", "diagnostics"];

async function syncConsentRecord(supabase: SupabaseClient, userId: string, record: ConsentRecord): Promise<boolean> {
  if (!CLOUD_CONSENT_PURPOSES.includes(record.purpose)) return true;
  const { error } = await supabase.from("consents").upsert({
    id: record.id,
    user_id: userId,
    purpose: record.purpose,
    granted: record.granted,
    policy_version: record.policyVersion,
    recorded_at: record.recordedAt,
    revoked_at: record.revokedAt
  }, { onConflict: "id" });
  return !error;
}

async function upsertTask(supabase: SupabaseClient, userId: string, task: Task): Promise<"synced" | "offline"> {
  const { error } = await supabase.from("tasks").upsert({
    id: task.id,
    user_id: userId,
    title: task.title,
    notes: task.notes,
    priority: task.priority,
    status: task.status,
    due_at: task.dueAt,
    source: task.source,
    created_at: task.createdAt,
    updated_at: task.updatedAt,
    snoozed_until: task.snoozedUntil
  });
  return error ? "offline" : "synced";
}

function queueTask(task: Task): void {
  localStore.update((state) => {
    const existing = state.syncOutbox.find((item) => item.entityId === task.id && item.entityType === "task");
    const item: SyncOutboxItem = {
      id: existing?.id ?? id("outbox"),
      entityType: "task",
      entityId: task.id,
      payload: JSON.stringify(task),
      consentPurpose: "cloud_tasks",
      createdAt: existing?.createdAt ?? nowIso()
    };
    if (existing) Object.assign(existing, item); else state.syncOutbox.push(item);
  });
}

function removeOutboxTask(taskId: string): void {
  localStore.update((state) => { state.syncOutbox = state.syncOutbox.filter((item) => item.entityId !== taskId); });
}

export async function flushSyncOutbox(): Promise<number> {
  const supabase = getSupabaseClient();
  if (!supabase) return 0;
  const { data: session } = await supabase.auth.getSession();
  if (!session.session) return 0;
  const cloudConsents = localStore.snapshot().consents.filter((record) => CLOUD_CONSENT_PURPOSES.includes(record.purpose));
  for (const record of cloudConsents) {
    if (!await syncConsentRecord(supabase, session.session.user.id, record)) return 0;
  }
  if (!hasActiveConsent("cloud_tasks")) return 0;
  let flushed = 0;
  for (const item of localStore.snapshot().syncOutbox) {
    const task = JSON.parse(item.payload) as Task;
    if (await upsertTask(supabase, session.session.user.id, task) === "offline") break;
    removeOutboxTask(item.entityId);
    flushed += 1;
  }
  return flushed;
}
