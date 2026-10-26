# ADR-006: App-level break safety

## Decision

A break requires explicit agreement, is limited to one minute through 24 hours, has a visible remaining-time display, and can always be exited through an emergency override. The app never replaces the OS lock screen, intercepts Ctrl+Alt+Del, or suppresses medication/emergency notifications.

## Alternatives

- Enforce a non-escapable lock: rejected as unsafe for medication and emergency access.
- Use OS security APIs: rejected because the feature is a wellbeing reminder, not a security boundary.

## Consequence

Restart recovery cancels any unfinished app session rather than resuming an unbounded lockout. Clock rollback fails safe to an immediately escapable end state.
