-- Quack cloud projection. Sensitive medication values are expected to be
-- client-side encrypted before insertion; this schema is not permission to
-- upload raw HL7, DICOM, or patient identifiers.

create extension if not exists pgcrypto;

create table if not exists public.profiles (
  user_id uuid primary key references auth.users(id) on delete cascade,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.consents (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  purpose text not null check (purpose in ('cloud_tasks', 'cloud_medication_schedules', 'cloud_health_data', 'diagnostics')),
  granted boolean not null,
  policy_version text not null,
  recorded_at timestamptz not null default now(),
  revoked_at timestamptz,
  unique (user_id, purpose, recorded_at)
);

create table if not exists public.tasks (
  id uuid primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  title text not null,
  notes text not null default '',
  priority text not null check (priority in ('low', 'normal', 'high')),
  status text not null check (status in ('open', 'completed', 'snoozed')),
  due_at timestamptz,
  source text not null check (source in ('manual', 'medication', 'system')),
  created_at timestamptz not null,
  updated_at timestamptz not null,
  snoozed_until timestamptz
);

create table if not exists public.medication_schedules (
  id uuid primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  review_id uuid not null,
  encrypted_payload text not null,
  encryption_version text not null,
  disclaimer_accepted_at timestamptz not null,
  active boolean not null default true,
  created_at timestamptz not null default now()
);

create table if not exists public.audit_events (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  event_type text not null,
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create table if not exists public.sync_outbox (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  entity_type text not null,
  entity_id uuid not null,
  encrypted_payload text not null,
  consent_purpose text not null,
  created_at timestamptz not null default now(),
  synced_at timestamptz
);

alter table public.profiles enable row level security;
alter table public.consents enable row level security;
alter table public.tasks enable row level security;
alter table public.medication_schedules enable row level security;
alter table public.audit_events enable row level security;
alter table public.sync_outbox enable row level security;

create policy "profiles are owner readable" on public.profiles for select using (auth.uid() = user_id);
create policy "profiles are owner writable" on public.profiles for insert with check (auth.uid() = user_id);
create policy "profiles are owner editable" on public.profiles for update using (auth.uid() = user_id) with check (auth.uid() = user_id);

create policy "consents are owner readable" on public.consents for select using (auth.uid() = user_id);
create policy "consents are owner writable" on public.consents for insert with check (auth.uid() = user_id);
create policy "consents are owner editable" on public.consents for update using (auth.uid() = user_id) with check (auth.uid() = user_id);

create policy "tasks are owner readable" on public.tasks for select using (auth.uid() = user_id);
create policy "tasks require owner consent on insert" on public.tasks for insert with check (
  auth.uid() = user_id and exists (
    select 1 from public.consents c
    where c.user_id = auth.uid() and c.purpose = 'cloud_tasks'
      and c.granted = true and c.revoked_at is null
  )
);
create policy "tasks require owner consent on update" on public.tasks for update using (auth.uid() = user_id) with check (
  auth.uid() = user_id and exists (
    select 1 from public.consents c
    where c.user_id = auth.uid() and c.purpose = 'cloud_tasks'
      and c.granted = true and c.revoked_at is null
  )
);
create policy "tasks are owner deletable" on public.tasks for delete using (auth.uid() = user_id);

create policy "medication schedules are owner readable" on public.medication_schedules for select using (auth.uid() = user_id);
create policy "medication schedules require owner consent" on public.medication_schedules for insert with check (
  auth.uid() = user_id and exists (
    select 1 from public.consents c
    where c.user_id = auth.uid() and c.purpose = 'cloud_medication_schedules'
      and c.granted = true and c.revoked_at is null
  )
);
create policy "medication schedules are owner editable" on public.medication_schedules for update using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "medication schedules are owner deletable" on public.medication_schedules for delete using (auth.uid() = user_id);

create policy "audit events are owner readable" on public.audit_events for select using (auth.uid() = user_id);
create policy "audit events are owner writable" on public.audit_events for insert with check (auth.uid() = user_id);

create policy "outbox is owner readable" on public.sync_outbox for select using (auth.uid() = user_id);
create policy "outbox requires matching consent" on public.sync_outbox for insert with check (
  auth.uid() = user_id and exists (
    select 1 from public.consents c
    where c.user_id = auth.uid() and c.purpose = consent_purpose
      and c.granted = true and c.revoked_at is null
  )
);
create policy "outbox is owner editable" on public.sync_outbox for update using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "outbox is owner deletable" on public.sync_outbox for delete using (auth.uid() = user_id);
