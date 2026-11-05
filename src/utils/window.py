import tkinter as tk


TRANSPARENT_COLOR = "#010101"


def configure_duck_window(root):
    """Configure a borderless, always-on-top window for the duck sprite."""
    """Configure the borderless, always-on-top duck window.

    Tk's ``-transparentcolor`` attribute is supported by the Windows window
    manager, but is not available in the X11/Wayland Tk builds commonly used
    on Linux. Keep using it when supported and let the window start normally
    when it is not.
    """
    root.overrideredirect(True)  # remove title bar and border
    root.attributes("-topmost", True)  # keep the window on top of other windows
    root.config(bg=TRANSPARENT_COLOR)

    try:
        root.attributes("-transparentcolor", TRANSPARENT_COLOR)
    except tk.TclError:
        # Color-key transparency is not portable. The fallback keeps the
        # application usable on platforms whose Tk does not implement it.
        pass
