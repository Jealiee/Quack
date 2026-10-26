# Quack Desktop App — Implementation Plan

## 1. Purpose and scope

This plan evolves the current animated Tkinter duck prototype into a privacy-first desktop application with:

- A task and notification dashboard.
- A local-first medical-document reader for HL7 v2 and DICOM-related content.
- User-confirmed medication reminders.
- A floating duck companion and screen-time assistant.
- Optional, consent-controlled Supabase synchronization.

The application is a reminder and organization aid, not a medical device. It must not diagnose, prescribe, infer missing medication instructions, or present extracted data as clinically authoritative.

The implementation targets Windows 10/11 first while preserving clear portability boundaries for macOS and Linux.

## Implementation status

The repository now contains the Phase 1–6 implementation baseline: a Tauri/React shell, local SQLite-backed state, consent-gated Supabase projection with RLS, native/browser notifications, local HL7 and optional DICOM parsing, review-before-schedule medication reminders, a sprite/Rive-ready duck renderer, and an agreed, bounded, emergency-escapable break flow.

Verified in this repository:

- Frontend type-check, Vite production build, Vitest unit tests, Playwright dashboard smoke coverage, Python parser tests, parser bytecode compilation, JSON configuration validation, and whitespace checks.
- Redacted HL7 fixtures, generated DICOM Structured Report coverage, conservative medication recurrence tests, and FHIR `MedicationRequest` export coverage when optional Python DICOM dependencies are installed.
- No raw document source retention by default, no medication-derived task upload through the ordinary task sync path, and no cloud task outbox without active purpose-specific consent.

Release validation still requires native Windows and Linux builds. Native input-region behavior, compositor behavior, native notification delivery, Python sidecar packaging, OS-wide usage providers, and installer signing cannot be honestly verified from a frontend-only environment. The repository now contains CI jobs for the native builds so those gates execute on the target runners.

## 2. Current repository assessment

Current files:

```text
assets/ducky_2_spritesheet.png
quack/yellow_duck_animate.py
yellow_duck_animation_test.py
tests/
README.md
requirements.txt
```

The existing implementation is a Tkinter prototype:

- `YellowDuck` loads a 192×128 sprite sheet as 32×32 frames.
- Frames are scaled by 3×.
- Supported states are `idle`, `walk`, `bounce`, and `bounce_walk`.
- The demo creates a borderless, always-on-top window and positions it near the bottom-left of the screen.
- Windows transparency uses a color key.
- Linux transparency uses X11 window shaping through `ctypes`.
- Animation timing uses Tkinter's `after` callback.

Current implementation boundaries:

- The native Tauri shell and installer configuration are present, but must be built on each target OS.
- Screen-time uses a Windows user-activity estimate while Quack runs and a focused-window fallback on Linux/Wayland; it is not a forensic OS-wide usage meter.
- Transparent per-pixel duck-only hit testing is supported only where the compositor/window manager honors it; explicit whole-window click-through is the safe fallback.
- A production Rive asset is optional; the bundled sprite sheet is the deterministic fallback.

Existing uncommitted changes must be inspected and preserved before implementation. The old demo location and current root-level demo should be reconciled deliberately rather than deleted as a side effect.

## 3. Goals and non-goals

### Goals

- Local-first operation for tasks, reminders, parsing, and duck behavior.
- Explicit, granular, revocable consent for every cloud-sync purpose.
- Safe medication extraction with source provenance and human confirmation.
- Reliable local scheduling and notification behavior when offline.
- A Windows-first overlay with documented platform limitations.
- Clear process boundaries between UI, parser, local database, and synchronization.
- Testable interfaces and deterministic failure handling.

### Non-goals

- Clinical decision support.
- Automatic medication prescribing or dose calculation.
- Sending raw HL7 or DICOM to external services.
- A security-grade OS lock or replacement for Windows security features.
- Blocking emergency access, Ctrl+Alt+Del, or medication notifications.
- Silent migration or deletion of existing user data.

## 4. Recommended architecture

### Recommendation

Use Tauri with a TypeScript/React frontend and a Rust host process for the desktop shell, notifications, window management, and secure local integration. Run the medical parser as a separate Python sidecar over local IPC.

This recommendation should be validated with a small overlay spike before committing to the full migration.

### Why Tauri

- Lower memory footprint than Electron.
- Stronger native process boundary for window and OS integration.
- Suitable for a Windows-first desktop app with a React UI.
- Supports multiple windows, including a dashboard and floating overlay.
- Makes it practical to keep parsing isolated in Python.

### Alternatives considered

| Option | Advantages | Risks / trade-offs | Decision |
|---|---|---|---|
| Tauri | Small footprint, native host, good window control | Rust learning curve; overlay edge cases need testing | Recommended |
| Electron | Mature desktop APIs, simpler JavaScript-only ecosystem | Larger footprint; broader attack surface | Fallback if overlay or packaging spikes fail |
| Tkinter expansion | Reuses current duck code and has no frontend migration | Weak dashboard/accessibility/packaging ecosystem; difficult modern overlay behavior | Retain only as prototype or temporary companion |

### High-level component diagram

```mermaid
flowchart LR
    UI[React dashboard] --> Host[Tauri host]
    Overlay[Duck overlay window] --> Host
    Host --> DB[(Local SQLite)]
    Host --> Scheduler[Local scheduler]
    Scheduler --> Notify[OS notifications]
    Host <--> IPC[Local IPC]
    IPC <--> Parser[Python parser sidecar]
    Host --> Consent[Consent gate]
    Consent --> Sync[Supabase sync]
    Sync --> Cloud[(Supabase Postgres + Auth)]
```

### Process boundaries

- **Frontend:** renders dashboard, review screens, settings, consent, and lockout UI. It must not hold Supabase service-role credentials.
- **Tauri host:** owns window lifecycle, OS notifications, local database access, scheduler coordination, consent enforcement, and IPC orchestration.
- **Python parser sidecar:** receives local file/message content, parses it locally, returns structured values with provenance, confidence, and errors. It has no network access by default.
- **Local SQLite:** authoritative store for local mode, pending sync records, consent history, tasks, schedules, and audit events.
- **Supabase:** optional synchronized projection of explicitly consented data, protected by RLS.
- **Duck overlay:** a separately managed window/state machine that consumes safe, local events from the host.

## 5. Core data flow

### Medical-document flow

```mermaid
sequenceDiagram
    actor User
    participant UI
    participant Host
    participant Parser
    participant DB
    User->>UI: Select HL7/DICOM file
    UI->>Host: Request local parse
    Host->>Parser: Send content over local IPC
    Parser-->>Host: Values + source locations + confidence + errors
    Host->>DB: Store review draft locally
    Host-->>UI: Show review screen
    User->>UI: Edit and confirm
    UI->>Host: Confirm schedule
    Host->>DB: Create medication reminder
    Host->>UI: Show disclaimer and active schedule
```

Raw source files should not be persisted by default. If the user opts into retention, storage must be explicit, encrypted where practical, and covered by export/deletion behavior.

### Synchronization flow

```mermaid
flowchart TD
    Local[Local record] --> Gate{Active consent for this data type?}
    Gate -->|No| Offline[Remain local]
    Gate -->|Yes| Queue[Encrypted/outbox sync queue]
    Queue --> Auth[Supabase authenticated session]
    Auth --> RLS[Postgres RLS]
    RLS --> Cloud[Cloud record]
    Revoke[Consent revoked] --> Stop[Stop sync and invalidate queue]
```

No record may enter the sync queue unless the consent gate confirms the applicable purpose and data category.

## 6. Proposed repository layout

The repository should transition from the current prototype without losing the existing sprite asset:

```text
.
├── apps/
│   ├── desktop/                 # Tauri + React application
│   │   ├── src/
│   │   │   ├── features/
│   │   │   │   ├── dashboard/
│   │   │   │   ├── medications/
│   │   │   │   ├── documents/
│   │   │   │   ├── consent/
│   │   │   │   ├── screen-time/
│   │   │   │   └── duck/
│   │   │   ├── shared/
│   │   │   └── app/
│   │   └── src-tauri/
│   └── parser/
│       ├── src/
│       │   ├── hl7/
│       │   ├── dicom/
│       │   ├── domain/
│       │   └── ipc/
│       └── tests/
├── assets/
│   └── ducky_2_spritesheet.png
├── db/
│   ├── migrations/
│   └── seeds/
├── supabase/
│   └── migrations/
├── tests/
│   ├── fixtures/
│   │   ├── hl7/
│   │   └── dicom/
│   ├── integration/
│   └── e2e/
├── docs/
│   └── adr/
├── README.md
└── IMPLEMENTATION_PLAN.md
```

The current `quack/yellow_duck_animate.py` should either be retained as a prototype/reference or moved into a clearly labeled legacy/prototype area after the new overlay spike is complete. It should not remain an ambiguous production entry point.

## 7. Domain model

### Local entities

- `UserProfile`: local preferences and installation identity; no health data by default.
- `Task`: title, notes, priority, status, due time, source, and sync metadata.
- `MedicationReview`: parsed candidate values, source references, confidence, parser version, and review status.
- `MedicationSchedule`: only created after explicit confirmation; includes dose text exactly as confirmed by the user.
- `Reminder`: scheduled local notification, status, snooze history, and source schedule.
- `ScreenTimeRule`: threshold, break duration, enabled state, and agreement policy.
- `LockoutSession`: start time, end time, user agreement timestamp, exit reason, and emergency override event.
- `ConsentRecord`: purpose, data category, scope, version, timestamp, revocation timestamp, and evidence.
- `AuditEvent`: security-sensitive local actions such as confirmation, export, deletion, consent change, and override.
- `SyncOutbox`: records eligible for cloud synchronization after consent verification.

### Medication review states

```text
parsed -> needs_review -> edited -> confirmed
                         └-> rejected
parsed --------------------> failed
```

Only `confirmed` reviews may produce active medication schedules.

### Confidence model

Use explicit confidence categories rather than implying clinical certainty:

- `high`: direct, unambiguous field from a supported segment/tag.
- `medium`: structured value requiring safe normalization.
- `low`: text extraction with ambiguity; requires especially careful review.
- `unknown`: unavailable, unsupported, or malformed.

## 8. Consent and privacy model

Consent must be granular and purpose-specific. At minimum, separate:

1. Local processing of imported documents.
2. Local retention of source documents.
3. Cloud synchronization of ordinary tasks.
4. Cloud synchronization of medication schedules.
5. Cloud synchronization of health-derived data.
6. Analytics or diagnostics, disabled by default.

Consent requirements:

- Explain the purpose and data categories in plain language.
- Record policy/version, timestamp, scope, and user action.
- Permit revocation without requiring account deletion.
- Stop future synchronization immediately after revocation.
- Make local-only mode a supported normal mode.
- Provide export and complete deletion flows.
- Ensure UI state cannot imply consent merely because the user is authenticated.

## 9. Security and threat model

| Threat | Mitigation |
|---|---|
| Raw HL7/DICOM uploaded accidentally | Local-only parser; no parser network access; explicit sync allowlist |
| Patient identifiers retained unintentionally | Strip by default; configurable redaction; retention review |
| Unauthorized cloud access | Supabase Auth, RLS on every table, least-privilege client access |
| Service-role key exposure | Never ship service-role credentials to the client |
| Sync after consent revocation | Central consent gate, outbox invalidation, server-side policy checks |
| Malformed medical files | Sandboxed/parser-sidecar validation, size limits, timeouts, safe errors |
| IPC abuse | Local authenticated channel or per-process secret, schema validation, bounded payloads |
| Notification leakage | Avoid medication details in lock-screen notification text by default; user setting |
| Lockout trapping the user | Fixed duration, emergency override, no OS security interference |
| Overlay click interception | Region-aware hit testing and explicit enable/disable interaction mode |
| Supply-chain risk | Locked dependencies, vulnerability scanning, signed releases where practical |
| Local database theft | Minimize stored health data; OS-protected storage/key management where available |

## 10. Phased implementation plan

### Phase 0 — Design and repository alignment

Deliverables:

- Confirm architecture and desktop-stack recommendation.
- Document current Tkinter behavior and migration strategy.
- Define domain model and consent model.
- Define IPC schemas.
- Define local SQLite schema and Supabase schema outline.
- Define threat model and platform limitations.
- Create initial ADRs.
- Reconcile the root demo and deleted test/demo file without losing user work.

Exit criteria:

- Architecture approved.
- Five or fewer blocking questions answered.
- No implementation changes required beyond documentation and agreed repository cleanup.

### Phase 1 — Foundation

Deliverables:

- Tauri/React project scaffold.
- Python parser package scaffold.
- TypeScript and Python linting/formatting.
- CI for type checks, linting, unit tests, and build validation.
- Environment configuration with validation and no hardcoded secrets.
- Local SQLite migrations and repository interfaces.
- Supabase migrations, Auth integration, RLS policies, and consent tables.
- Local-only mode and consent UI.
- Export and deletion design with initial implementation.

Exit criteria:

- App launches locally without Supabase credentials.
- Local database works offline.
- Tests prove no sync occurs without active consent.
- RLS migrations apply successfully in a disposable Supabase project.

### Phase 2 — Dashboard and notifications

Deliverables:

- Task CRUD.
- Priority and status handling.
- Reminder scheduler with timezone-aware timestamps.
- Snooze and complete actions.
- Windows native notifications.
- Notification permission-denied and offline behavior.
- Medication reminders represented as a distinct source type.

Exit criteria:

- Tasks and reminders survive restart.
- Scheduler tests cover missed, snoozed, completed, and recurring reminders.
- Notifications never expose sensitive content by default.

### Phase 3 — Medical parsing and review

Deliverables:

- HL7 parser for `ORC`, `RXO`, `RXE`, `RXR`, `RXA`, `OBX`, `TQ1`, and timing fields.
- Malformed-message handling and validation diagnostics.
- DICOM metadata and Structured Report extraction.
- Encapsulated-PDF handling with explicit unsupported/extraction outcomes.
- Source-location and confidence model.
- Review-and-confirm UI.
- Conversion of confirmed reviews into medication schedules.
- Optional FHIR `MedicationRequest` export with provenance preserved.

Exit criteria:

- Realistic and malformed fixtures pass.
- No missing medication field is guessed.
- No schedule can be activated without explicit confirmation.
- Raw files remain local unless retention is explicitly enabled.

### Phase 4 — Duck overlay

Deliverables:

- Overlay window spike on Windows.
- Transparent, borderless, always-on-top behavior.
- Click-through outside the duck and interactive hit region on the duck.
- Dragging and position persistence.
- Speech bubbles with accessible text alternative.
- Animation state machine:
  - `idle`
  - `walk`
  - `nudge`
  - `sleep`
  - `alert`
  - `lockout_guard`
- Reuse or convert the current sprite-sheet assets.
- Reduced-motion setting.

Exit criteria:

- Overlay does not prevent normal application use.
- Interaction can be disabled.
- Platform limitations are documented.
- Existing duck behavior is either migrated or explicitly retained as a fallback.

### Phase 5 — Screen-time and lockout

Deliverables:

- User-configurable screen-time rules.
- Agreement prompt before every lockout session unless the user explicitly enables a narrowly scoped recurring agreement.
- Time-bounded lockout screen.
- Remaining-time display.
- Emergency override with documented behavior.
- Medication and emergency notification exemptions.
- App-level enforcement disclaimer.
- Handling for sleep, restart, clock changes, and missed timers.

Exit criteria:

- Lockout cannot become indefinite.
- Emergency override always works.
- Ctrl+Alt+Del and OS security features are unaffected.
- Medication reminders remain available.
- Tests cover crash/restart and clock-change behavior.

### Phase 6 — Hardening and release

Deliverables:

- Privacy and data-retention review.
- Accessibility review and keyboard navigation.
- Screen-reader labels.
- Reduced-motion and high-contrast support where available.
- Error handling and recovery UX.
- Supabase outage and token-expiration behavior.
- Windows installer and signing plan.
- macOS/Linux capability matrix.
- Documentation and Mermaid architecture diagrams.
- Backup, export, deletion, and account closure documentation.
- Security review and dependency audit.

Exit criteria:

- Release checklist complete.
- No known critical privacy or lockout safety issue.
- Installation, upgrade, rollback, and deletion paths documented.

## 11. Testing strategy

### Unit tests

- HL7 segment and field parsing.
- Timing-field normalization.
- DICOM tag and Structured Report extraction.
- Provenance and confidence assignment.
- Consent evaluation.
- Scheduler calculations.
- Lockout bounds and emergency override.
- Sync eligibility.

### Integration tests

- Parser sidecar IPC.
- Local database migrations.
- Scheduler persistence across restart.
- Notification adapter behavior.
- Supabase RLS and consent-gated synchronization.
- Export and deletion.

### End-to-end tests

- Create, snooze, and complete a task.
- Import malformed and valid HL7.
- Review and confirm a medication schedule.
- Verify no schedule exists before confirmation.
- Configure a break and exit safely from lockout.
- Revoke consent and verify synchronization stops.

## 12. Failure handling requirements

- **Offline:** continue local operation; visibly indicate pending sync.
- **Supabase unavailable:** retain local changes and retry safely without duplication.
- **Expired auth:** require re-authentication without losing local data.
- **Parser failure:** preserve the original local review attempt and show actionable errors.
- **Unsupported DICOM content:** explain what was inspected and what could not be extracted.
- **Permission denial:** provide setup guidance and a functional degraded mode.
- **App crash during lockout:** never resume an unbounded lockout; recover to a safe, escapable state.
- **Clock changes:** use monotonic timers for active durations and flag inconsistent wall-clock changes.

## 13. Open questions for review

1. Should the first release retain the Python/Tkinter duck as a separate companion process, or should the duck be migrated into the Tauri overlay immediately after the spike?
2. Should source documents ever be retained locally, or should the default workflow discard them after parsing and review?
3. Which medication-related data, if any, should be eligible for cloud synchronization?
4. Should recurring screen-time agreements be allowed, or should every lockout require a fresh confirmation?
5. Is Windows-only support acceptable for the first production release, with macOS/Linux limited to documented best-effort support?

## 14. Initial ADR list

The following ADRs should be written during Phase 0 or Phase 1:

- ADR-001: Tauri versus Electron versus Tkinter expansion.
- ADR-002: Local-first storage and Supabase synchronization boundaries.
- ADR-003: Python parser sidecar and IPC contract.
- ADR-004: Medication provenance, confidence, and confirmation model.
- ADR-005: Overlay window and platform capability strategy.
- ADR-006: Lockout safety and emergency override behavior.
- ADR-007: Health-data retention and redaction defaults.

## 15. Definition of done for the first production release

The first production release is complete only when:

- The app works without a Supabase account.
- No health-derived data leaves the device without explicit applicable consent.
- Every medication schedule is reviewed and confirmed by the user.
- Parser uncertainty and provenance are visible.
- Local reminders work offline and survive restart.
- The duck overlay is optional, controllable, and does not block normal desktop use.
- Lockouts are bounded, escapable, and do not block medication or emergency access.
- Data export, consent revocation, and account/data deletion work as documented.
- Automated tests cover parser safety, scheduling, consent gating, and lockout safety.
- Windows packaging and known macOS/Linux limitations are documented.
