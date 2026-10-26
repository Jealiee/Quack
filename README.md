# Quack

Quack is a privacy-first desktop companion. The implementation contains a cross-platform Tauri/React desktop shell, a local-first task dashboard, safe HL7 review parsing, consent records, and an escapable screen-time break flow. The original Tkinter duck prototype remains available for comparison.

The desktop direction is:

- Tauri + React for the dashboard and application shell.
- A dedicated transparent overlay window for the duck.
- A typed duck state-machine contract so the current sprite renderer can later be replaced by a Rive asset without changing application behavior.
- Rust-owned window positioning and cursor-event controls for Windows and Linux.

The current local MVP includes:

- Task creation, priorities, completion, and snoozing.
- Local notification permission handling.
- HL7 v2 parsing for medication-related segments with source locations and confidence.
- A review/edit/confirm gate before creating medication reminders.
- Conservative recurring reminder proposals for recognized frequencies, expanded only through explicit end times or durations.
- User-initiated FHIR `MedicationRequest` JSON export with field provenance and no raw document export.
- DICOM Structured Report extraction and safe encapsulated-PDF handling through `pydicom` and `pypdf`.
- Local consent records, JSON export, and local-data deletion.
- A bounded, agreed, emergency-escapable break session.
- Supabase SQL migrations with RLS and a consent-gated sync adapter.

## Run the current frontend

Install the JavaScript dependencies and build the frontend:

```bash
npm install
npm run build
npx playwright install chromium
npm run test:e2e
```

For the Python parser tests and optional DICOM support:

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python3 -m unittest discover -s tests -v
```

To run the desktop shell, install the Tauri prerequisites for your operating system, Rust, and Cargo, then run:

```bash
npm run tauri -- dev
```

The current environment can build the frontend but does not have Rust, Cargo, or the Linux WebKit/GTK development packages required to launch Tauri.

GitHub Actions also runs a Playwright dashboard smoke test and native Tauri build jobs for Ubuntu and Windows. Native build artifacts are the release gate for platform-specific overlay and notification behavior.

Production native builds package the local Python parser as a PyInstaller sidecar. Development runs may use the local Python interpreter as a fallback.

The dashboard can preview the duck and request the floating overlay. Win32 uses a native hit-test hook so the speech bubble remains visible while only the duck ellipse accepts input; GTK/X11 uses a duck-shaped input region. Wayland and unsupported window managers retain a dashboard-controlled whole-window click-through fallback. Full behavior still needs validation on Windows, X11, and Wayland.

On Windows, the screen-time MVP samples system idle activity while Quack is running. Linux currently uses the focused Quack window as a conservative fallback; neither mode claims to be a forensic measure of all operating-system usage.

## Existing prototype

The original Tkinter demo remains runnable independently:

```bash
python3 yellow_duck_animation_test.py
```

Its sprite asset is `assets/ducky_2_spritesheet.png`. The new frontend uses the same asset at 3× scale with nearest-neighbor rendering to preserve the pixel-art edges.

## Project plan

See [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) for the phased architecture, privacy model, medical parsing plan, overlay safety requirements, and testing strategy.

## Privacy and health-data boundaries

Raw HL7 and DICOM content is parsed locally. The parser does not infer missing values and returns `could not determine` through empty review fields. Medication schedules are created only after the user edits/reviews the extracted values and accepts the reminder disclaimer.

Import is disabled until the user grants the separate local-document-processing consent. Source filenames are not retained by default, and the browser preview refuses DICOM parsing rather than sending the file anywhere.

Supabase is optional. The client uses only the public anonymous key, never a service-role key. The sync adapter checks local consent before sending ordinary tasks, and the database migrations enforce ownership with Row Level Security. Health-derived values are not uploaded by the current UI.

The app is a reminder aid, not a medical device. Confirm medication instructions with the original document and a qualified clinician.

## Architecture at a glance

```mermaid
flowchart LR
  UI[React dashboard] --> Host[Tauri/Rust host]
  Overlay[Duck overlay] --> Host
  Host --> SQLite[(Local SQLite)]
  Host --> Notify[OS notifications]
  Host --> Parser[Local Python parser]
  Host --> Consent{Purpose consent}
  Consent --> Supabase[(Supabase + RLS)]
```

Platform details are in [docs/PLATFORM_MATRIX.md](docs/PLATFORM_MATRIX.md), and architectural decisions are in [docs/adr](docs/adr).
Release validation is documented in [docs/RELEASE.md](docs/RELEASE.md).

https://caz-bee.itch.io/ducky-2 - yellow duck asset

Structure:

Quack/
├── src/                           # React dashboard and duck renderer
├── src-tauri/                     # Tauri/Rust desktop host and overlay controls
├── quack/                         # Existing Tkinter prototype
├── assets/                        # Sprite assets
├── tests/                         # Test fixtures and future automated tests
├── IMPLEMENTATION_PLAN.md
├── package.json
├── README.md
└── requirements.txt
