# Platform capability matrix

| Capability | Windows 10/11 | Linux X11 | Linux Wayland |
|---|---|---|---|
| Tauri dashboard | Target | Target | Target |
| Transparent overlay | Supported by Tauri configuration; native validation required | Supported with window-manager caveats | Compositor-dependent |
| Always on top | Supported | Window-manager-dependent | Compositor-dependent |
| Whole-window click-through | Rust/Tauri command | Rust/Tauri command | Compositor-dependent |
| Duck-only hit testing | Native Win32 hit-test hook plus explicit fallback | GTK/X11 input region plus explicit fallback | Not guaranteed; use explicit interaction mode |
| Native notifications | Tauri notification plugin | Tauri notification plugin | Desktop-environment-dependent |
| Screen-time scope | Windows user-activity estimate while Quack runs | Focused Quack window fallback | Focused Quack window fallback; no portable provider assumed |
| App-level break screen | Supported and escapable | Supported and escapable | Supported and escapable |

The application must detect unsupported capabilities and degrade visibly. It must never claim that an app-level break screen is an OS security lock.
