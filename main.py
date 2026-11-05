import tkinter as tk

from src.visuals.animation import YellowDuck
from src.utils.aspect import get_work_area
from src.utils.window import configure_duck_window


# Run as module from terminal to avoid issues with relative paths
def main():
    """Create the desktop duck, place it on screen, and start Tk's event loop."""
    root = tk.Tk()
    configure_duck_window(root)

    duck = YellowDuck(root)

    left, top, right, bottom = get_work_area(root)
    root.update_idletasks() # calculates window size
    w = root.winfo_reqwidth() # get the width of the duck window
    h = root.winfo_reqheight() # get the height of the duck window
    root.geometry(f"{w}x{h}+{left}+{bottom - h}") # places duck on the taskbar (left bottom corner)

    duck.set_animation("idle")
    duck.start()
    duck.start_movement((left, top, right, bottom), (w, h))

    root.mainloop()


if __name__ == "__main__":
    main()
