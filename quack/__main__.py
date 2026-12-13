import ctypes
import os
import tkinter as tk
from ctypes import wintypes
from pathlib import Path

from quack.reminders import ReminderStore
from quack.yellow_duck_animate import TRANSPARENT, YellowDuck


def main():
    directory = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Quack"
    directory.mkdir(parents=True, exist_ok=True)
    store = ReminderStore(directory / "reminders.sqlite3")
    try:
        root = tk.Tk()
        root.overrideredirect(True)
        root.attributes("-topmost", True, "-transparentcolor", TRANSPARENT)
        root.configure(bg=TRANSPARENT)
        duck = YellowDuck(root, store)
        area = wintypes.RECT()
        if ctypes.windll.user32.SystemParametersInfoW(48, 0, ctypes.byref(area), 0):
            duck.x = area.left
            duck.y = area.bottom - duck.height
        root.geometry(f"{duck.width}x{duck.height}+{duck.x}+{duck.y}")
        duck.start()
        root.mainloop()
    finally:
        store.db.close()


if __name__ == "__main__":
    main()
