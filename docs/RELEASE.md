# Release and deployment checklist

## Local development

```bash
npm install
npm run test
npx playwright install chromium
npm run test:e2e
npm run build
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python3 -m unittest discover -s tests -v
npm run tauri -- dev
```

Tauri requires Rust/Cargo and the platform WebView development libraries. Windows requires WebView2; Linux requires WebKitGTK, libsoup 3, and librsvg development packages. Native CI builds a PyInstaller parser sidecar so production installers do not depend on a user-installed Python runtime. Development builds fall back to `python`/`python3` when the sidecar is absent.

## Packaging and signing

The native workflow produces unsigned Windows and Linux bundle artifacts. Before distribution, configure the organization’s Windows code-signing certificate in the CI secret store and sign the generated installer/executable in a protected release job. Do not commit certificates or private keys. Verify the signed artifact on a clean Windows machine, and publish the SHA-256 checksum alongside Linux packages.

## Supabase deployment

1. Apply `supabase/migrations/202610260001_initial.sql`.
2. Deploy `supabase/functions/delete-account`.
3. Set `SUPABASE_URL`, `SUPABASE_ANON_KEY`, and `SUPABASE_SERVICE_ROLE_KEY` only in the Supabase function environment. Never put the service-role key in `.env`, the frontend, or the installer.
4. Set `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY` for the desktop build.
5. Verify RLS and consent policies in a disposable Supabase project before production use.

## Windows verification

- Test transparent overlay behavior at 100%, 125%, 150%, and 200% display scaling.
- Test multiple monitors and negative monitor coordinates.
- Test duck-only hit testing and whole-window click-through fallback.
- Test native notification permission denial.
- Test restart during an agreed break and emergency override.
- Confirm Ctrl+Alt+Del and OS security features are unaffected.

## Linux verification

- Test X11 shaped/transparent windows and native notifications.
- Test Wayland and record compositor-specific limitations.
- Test missing `python3`, missing WebKitGTK, and notification permission denial.
- Confirm the app degrades to dashboard-only mode without unsafe claims.

## Health-data verification

- Use redacted HL7 and DICOM fixtures only.
- Confirm raw source files are not persisted by default.
- Confirm document import is blocked until local-document-processing consent is active.
- Confirm no schedule exists before review confirmation.
- Confirm recurring reminder proposals use only explicit end/duration data and that FHIR export contains confirmed fields/provenance only.
- Confirm missing values remain “could not determine”.
- Confirm consent revocation stops future sync and account deletion removes cloud data.
