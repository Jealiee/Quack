# ADR-002: Local-first data and consent-gated sync

## Decision

Local data is authoritative. The UI uses a storage interface with browser fallback and a Tauri SQLite mirror. Supabase is an optional projection, and every sync operation checks purpose-specific consent before accessing the client.

## Consequences

The app remains useful offline. Cloud conflict resolution, account recovery, and deletion propagation must be tested before enabling production sync. No service-role key can be shipped to the desktop client.
