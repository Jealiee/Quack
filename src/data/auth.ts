import { getSupabaseClient } from "./supabaseSync";

export async function signIn(email: string, password: string): Promise<string> {
  const client = getSupabaseClient();
  if (!client) return "Supabase is not configured; local-only mode remains active.";
  const { error } = await client.auth.signInWithPassword({ email, password });
  return error?.message ?? "Signed in. Cloud sync is still controlled by separate consent switches.";
}

export async function signUp(email: string, password: string): Promise<string> {
  const client = getSupabaseClient();
  if (!client) return "Supabase is not configured; local-only mode remains active.";
  const { error } = await client.auth.signUp({ email, password });
  return error?.message ?? "Account created. Check your email if confirmation is enabled.";
}

export async function signOut(): Promise<string> {
  const client = getSupabaseClient();
  if (!client) return "Local-only mode is active.";
  const { error } = await client.auth.signOut();
  return error?.message ?? "Signed out. Local data remains on this device.";
}

export async function deleteAccount(): Promise<string> {
  const client = getSupabaseClient();
  if (!client) return "Supabase is not configured; delete local data instead.";
  const { error } = await client.functions.invoke("delete-account");
  if (error) return error.message;
  await client.auth.signOut();
  return "Cloud account deletion requested and local session closed.";
}
