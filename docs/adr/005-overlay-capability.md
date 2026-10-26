# ADR-005: Overlay capability degradation

## Decision

Use a dedicated Tauri transparent, borderless, always-on-top window. Keep native window positioning and cursor-event control in Rust, use a Win32 hit-test hook and a GTK/X11 duck-shaped input region, expose an explicit interaction toggle, and fall back to whole-window click-through when the compositor does not honor input shaping. The Win32 hook avoids clipping speech bubbles, which would happen with a painting region.

## Alternatives

- Use a single dashboard window: rejected because it cannot provide a desktop companion overlay.
- Claim identical hit testing across all Linux compositors: rejected because Wayland and window-manager policies differ.

## Consequence

Windows and X11 require release validation at multiple scale factors. Wayland must expose its limitation visibly and never claim security or universal click-through behavior. The Win32 hook is scoped to the overlay window and delegates all non-duck hit tests to the underlying desktop.
