-- Local SQLite schema. Health-derived source material is intentionally not
-- stored in this schema by default; reviews contain only the minimum needed
-- for a user-confirmed reminder.
create table if not exists tasks (
  id text primary key,
  title text not null,
  notes text not null default '',
  priority text not null check (priority in ('low', 'normal', 'high')),
  status text not null check (status in ('open', 'completed', 'snoozed')),
  due_at text,
  source text not null,
  created_at text not null,
  updated_at text not null,
  snoozed_until text
);

create table if not exists consent_records (
  id text primary key,
  purpose text not null,
  granted integer not null check (granted in (0, 1)),
  policy_version text not null,
  recorded_at text not null,
  revoked_at text
);

create table if not exists medication_reviews (
  id text primary key,
  source_format text not null,
  source_name text not null,
  fields_json text not null,
  warnings_json text not null,
  status text not null,
  created_at text not null,
  confirmed_at text
);

create table if not exists medication_schedules (
  id text primary key,
  review_id text not null references medication_reviews(id),
  medication_text text not null,
  dose_text text not null,
  route_text text not null,
  frequency_text text not null,
  start_at text,
  end_at text,
  disclaimer_accepted_at text not null,
  active integer not null default 1
);

create table if not exists screen_time_rules (
  id text primary key,
  enabled integer not null default 0,
  screen_minutes_before_break integer not null,
  break_minutes integer not null,
  require_agreement integer not null default 1
);

create table if not exists app_state (
  id integer primary key check (id = 1),
  state_json text not null,
  updated_at text not null
);

create table if not exists sync_outbox (
  id text primary key,
  entity_type text not null,
  entity_id text not null,
  payload text not null,
  consent_purpose text not null,
  created_at text not null
);
