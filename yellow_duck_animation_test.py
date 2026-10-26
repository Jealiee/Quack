import tkinter as tk
import ctypes
import sys
from ctypes import wintypes
from quack.yellow_duck_animate import YellowDuck


# gets work area - taskbar, bottom of that area is where taskbar starts (where the quack sits)
def get_work_area(root):
    """Return the usable screen area on Windows and Linux."""
    if sys.platform == "win32":
        rect = wintypes.RECT()
        ctypes.windll.user32.SystemParametersInfoW(
            48, 0, ctypes.byref(rect), 0
        )
        return rect.left, rect.top, rect.right, rect.bottom

    # Tk has no portable taskbar/work-area API. The full screen is a safe
    # fallback on Linux; the window manager handles any taskbar overlap.
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight()

# Run as module from terminal to avoid issues with relative paths
def main():
    root = tk.Tk()
    root.overrideredirect(True) # remove title bar and border
    root.attributes("-topmost", True) # keep the window on top of others
    if sys.platform == "win32":
        # Windows supports color-key transparency for borderless windows.
        root.attributes("-transparentcolor", "#010101")
        root.config(bg="#010101")

    duck = YellowDuck(root)

    left, top, right, bottom = get_work_area(root)
    root.update_idletasks() # calculates window size
    w = root.winfo_reqwidth() # get the width of the duck window
    h = root.winfo_reqheight() # get the height of the duck window
    root.geometry(f"{w}x{h}+{left}+{bottom - h}") # places duck on the taskbar (left bottom corner)

    duck.set_animation("idle")
    duck.start()

    root.after(3000, duck.set_animation, "walk")
    root.after(6000, duck.set_animation, "bounce")
    root.after(9000, duck.set_animation, "bounce_walk")

    root.mainloop()


if __name__ == "__main__":
    main()
