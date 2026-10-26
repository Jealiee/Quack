# ADR-001: Tauri with a native overlay boundary

## Decision

Use Tauri 2 with React for the application shell and a dedicated overlay window. Keep OS window behavior in Rust and keep animation behind a renderer interface. The current renderer is the supplied sprite sheet; an optional Rive renderer is available through `VITE_RIVE_ASSET_URL`.

## Alternatives

- Electron: mature APIs, but a larger runtime and broader surface area.
- Tkinter: preserves the prototype, but is a poor foundation for the dashboard, accessibility, and packaging requirements.
- A separate native Windows application: strongest Windows control, but would duplicate the application shell and complicate Linux support.

## Consequences

Tauri must be validated on Windows, X11, and Wayland. Native duck-only hit testing is implemented with a Win32 window-procedure hook and a GTK/X11 input region; Wayland and unsupported window managers retain whole-window click-through or explicit interaction mode as the safe fallback.
