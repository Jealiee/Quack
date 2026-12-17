import math
import queue
import random
import winsound
from pathlib import Path
import tkinter as tk
import sv_ttk
from PIL import Image, ImageTk, ImageOps
from quack.main_window import MainWindow
import ctypes
from ctypes import wintypes
from quack.reminders import ReminderStore

ASSETS = Path(__file__).resolve().parents[1] / "assets"
# settings
FRAME_SIZE = 32
SCALE = 3
SPEED = 3

# name: (row in the sprite sheet, number of frames, milliseconds per frame)
ANIMATIONS = {
    "idle": (0, 2, 500),
    "walk": (1, 6, 100),
    "bounce": (2, 4, 150),
    "bounce_walk": (3, 6, 100),
}

REACTIONS = {
    "exclamation": ASSETS / "exclamation_mark_icon.png",  # notification
    "heart": ASSETS / "heart_icon.png",  # "ok" / acknowledged
    "anger": ASSETS / "anger_icon.png",  # annoyed duck
}

SOUNDS = {
    "exclamation": ASSETS / "quack.wav",
    "heart": ASSETS / "quack_heart.wav",
    "anger": ASSETS / "quack_snooze.wav",
}
HEADROOM = 70  # empty space above the duck inside the window for the icon and the hop
ICON_Y = 20  # px from the top of the window, bigger = icon lower / closer to the duck
HOP_HEIGHT = 18  # px
HOP_COUNT = 2
HOP_MS = 450  # duration of one hop
TICK_MS = 30
PAUSE_EVERY_MS = (4000, 12000)  # walk duration (random between these two values) 
PAUSE_FOR_MS = (1500, 3000) 
PAUSE_ANIMATIONS = ("bounce", "bounce", "bounce", "bounce_walk", "idle", "idle", "idle", "idle")  #repeated = more likely
TURN_CHANCE = 0.3
TRANSPARENT = "#010101"


class YellowDuck:
    # cut the frames from the sprite sheet and return a list with them
    def cut_frames(self, sheet, row, count, size, mirror=False):
        frames = []
        for col in range(count):
            x1 = col * FRAME_SIZE
            y1 = row * FRAME_SIZE
            frame = sheet.crop((x1, y1, x1 + FRAME_SIZE, y1 + FRAME_SIZE))
            frame = frame.resize((size, size), Image.NEAREST)
            if mirror:
                frame = ImageOps.mirror(frame)
            frames.append(ImageTk.PhotoImage(frame))
        return frames

    def __init__(self, root, store=None):
        self.store = store
        self.pending_items = []
        self.root = root  # this is the window passed

        sheet = Image.open(ASSETS / "ducky_2_spritesheet.png").convert("RGBA")
        self.sheet = sheet
        self.right = {}
        self.left = {}
        self.delays = {name: delay for name, (row, count, delay) in ANIMATIONS.items()}
        self.apply_scale(SCALE)

        self.current = "walk"
        self.index = 0  # track the current frame index
        self.dir = 1  # 1 = right, -1 = left
        self.x = 0
        self.y = root.winfo_screenheight() - FRAME_SIZE * SCALE - 50

        self.label = tk.Label(root, image=self.right[self.current][0], bd=0, bg=TRANSPARENT)
        # the window is the duck + HEADROOM on top, the duck is placed manually so it can hop
        self.width = FRAME_SIZE * SCALE
        self.height = FRAME_SIZE * SCALE + HEADROOM
        self.label.place(x=0, y=HEADROOM)

        self.icons = {}
        for name, path in REACTIONS.items():
            self.icons[name] = tk.PhotoImage(file=path).zoom(SCALE)
        self.icon_label = tk.Label(root, bd=0, bg=TRANSPARENT)

        self.reaction_queue = queue.Queue()
        self.reaction_id = 0
        self.main_window = None
        self.label.bind("<Button-1>", self.on_duck_click)

    def start(self):
        self.animate()
        self.move()
        self.poll_reactions()
        self.schedule_pause()
        if self.store is not None:
            self.poll_reminders()

    # random duck behavior
    def schedule_pause(self):
        self.root.after(random.randint(*PAUSE_EVERY_MS), self.pause)

    def pause(self):
        if self.current == "walk" and not getattr(self, "reacting", False):
            name = random.choice(PAUSE_ANIMATIONS)
            self.set_animation(name)
            loop_ms = len(self.right[name]) * self.delays[name]
            loops = max(1, round(random.randint(*PAUSE_FOR_MS) / loop_ms))
            self.root.after(loops * loop_ms, self.resume)
        else:
            self.schedule_pause()

    def resume(self):
        if getattr(self, "reacting", False):
            self.previous = "walk"
        else:
            if random.random() < TURN_CHANCE:
                self.dir = -self.dir  # changed her mind, go the other way
            self.set_animation("walk")
        self.schedule_pause()

    # PUBLIC: call this from anywhere (even another thread) to make the duck react
    def react(self, kind):
        if kind not in self.icons:
            raise ValueError(f"unknown reaction {kind!r}, use one of {list(self.icons)}")
        self.reaction_queue.put(kind)

    def notify(self):
        self.react("exclamation")

    def acknowledge(self):
        self.react("heart")

    def angry(self):
        self.react("anger")

    # reactions are queued and picked up on the tk thread
    def poll_reactions(self):
        try:
            while True:
                self.start_reaction(self.reaction_queue.get_nowait())
        except queue.Empty:
            pass
        self.root.after(50, self.poll_reactions)

    def start_reaction(self, kind):
        self.reaction_id += 1
        rid = self.reaction_id
        if not getattr(self, "reacting", False):
            self.previous = self.current
        self.reacting = True

        self.set_animation("bounce")
        if kind in SOUNDS:
            winsound.PlaySound(str(SOUNDS[kind]), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        icon = self.icons[kind]
        self.icon_label.config(image=icon)
        self.icon_label.place(x=(self.width - icon.width()) // 2, y=min(ICON_Y, HEADROOM - icon.height()))

        total = HOP_MS * HOP_COUNT
        self.hop(rid, 0, total)

    def hop(self, rid, elapsed, total):
        if rid != self.reaction_id:
            return
        if elapsed >= total:
            self.label.place(x=0, y=HEADROOM)
            self.icon_label.place_forget()
            self.reacting = False
            self.set_animation(self.previous)
            return
        offset = round(HOP_HEIGHT * abs(math.sin(math.pi * elapsed / HOP_MS)))
        self.label.place(x=0, y=HEADROOM - offset)
        self.root.after(TICK_MS, self.hop, rid, elapsed + TICK_MS, total)

    def set_animation(self, name):
        self.current = name
        self.index = 0
        if getattr(self, "animate_job", None) is not None:
            self.root.after_cancel(self.animate_job)
            self.show_frame()

    def show_frame(self):
        frames = (self.right if self.dir == 1 else self.left)[self.current]
        self.label.config(image=frames[self.index])
        self.animate_job = self.root.after(self.delays[self.current], self.animate)

    def move(self):
        if self.current in ("walk", "bounce_walk"):
            self.x += SPEED * self.dir
            if self.x <= 0 or self.x + FRAME_SIZE * SCALE >= self.root.winfo_screenwidth():
                self.dir = -self.dir
            self.root.geometry(f"+{self.x}+{self.y}")
        self.root.after(30, self.move)

    def animate(self):
        # loop back to the first frame
        self.index = (self.index + 1) % len(self.right[self.current])
        self.show_frame()

    def refresh_reminders(self):
        items = self.store.pending()
        if items and not self.pending_items:
            self.notify()
        self.pending_items = items
        if self.main_window is not None and self.main_window.winfo_exists():
            self.main_window.show_pending(items)

    def poll_reminders(self):
        self.refresh_reminders()
        self.root.after(1000, self.poll_reminders)

    def on_duck_click(self, event):
        if self.store is None:
            self.store = ReminderStore(":memory:")
            self.poll_reminders()
        if self.main_window is None or not self.main_window.winfo_exists():
            self.main_window = MainWindow(
                        self.root, self.store, self.refresh_reminders,
                        self.acknowledge, self.angry,
                        self.apply_scale, self.scale,
                        #print(bottom, self.height, self.y, self.root.winfo_screenheight())
                    )
        self.refresh_reminders()
        self.main_window.open_inbox()
        

    def apply_scale(self, scale):
        self.scale = scale
        size = FRAME_SIZE * scale
        self.right = {}
        self.left = {}
        for name, (row, count, delay) in ANIMATIONS.items():
            self.right[name] = self.cut_frames(self.sheet, row, count, size)
            self.left[name] = self.cut_frames(self.sheet, row, count, size, mirror=True)

        self.width = size
        self.height = size + HEADROOM
        _, _, _, bottom = self.get_work_area()
        self.y = bottom - self.height
        x = self.root.winfo_x()
        self.root.geometry(f"{self.width}x{self.height}+{x}+{self.y}")

        if hasattr(self, "icons"):
            for name, path in REACTIONS.items():
                self.icons[name] = tk.PhotoImage(file=path).zoom(scale)
   
    def flip(self):
        self.dir = -self.dir
    

    # gets work area - taskbar, bottom of that area is where taskbar starts (where the quack sits)
    @staticmethod
    def get_work_area():
        rect = wintypes.RECT()
        ctypes.windll.user32.SystemParametersInfoW(48, 0, ctypes.byref(rect), 0)
        return rect.left, rect.top, rect.right, rect.bottom

