import ctypes
import os
import sqlite3
import tkinter as tk
from contextlib import closing
from pathlib import Path
from tkinter import messagebox

from quack.reminders import ReminderStore
from quack.yellow_duck_animate import TRANSPARENT, YellowDuck


def run(kernel, reopen):
    directory = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Quack"
    directory.mkdir(parents=True, exist_ok=True)
    with closing(ReminderStore(directory / "reminders.sqlite3")) as store:
        root = tk.Tk()
        root.overrideredirect(True)
        root.attributes("-topmost", True, "-transparentcolor", TRANSPARENT)
        root.configure(bg=TRANSPARENT)
        duck = YellowDuck(root, store)
        duck.start()

        def check_launch():
            if kernel.WaitForSingleObject(reopen, 0) == 0:
                duck.on_duck_click()
            root.after(500, check_launch)

        check_launch()
        root.mainloop()


def main():
    # A second launch signals the first duck, avoiding duplicate alerts and timer resets.
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateEventW.restype = ctypes.c_void_p
    reopen = ctypes.c_void_p(kernel.CreateEventW(None, False, True, r"Local\Quack.OpenWindow"))
    if not reopen:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
            kernel.SetEvent(reopen)
            return
        run(kernel, reopen)
    except (OSError, sqlite3.Error) as exc:
        messagebox.showerror("Quack couldn't start", str(exc))
    finally:
        kernel.CloseHandle(reopen)


if __name__ == "__main__":
    main()
