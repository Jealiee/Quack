import ctypes
import math
import queue
import time
import winsound
from ctypes import wintypes
import tkinter as tk
from PIL import Image, ImageTk, ImageOps
from quack.main_window import MainWindow
from quack.reminders import ReminderStore
from quack.widgets import ASSETS, popup

# settings
FRAME_SIZE = 32
SCALE = 3
SPEED = 3
REST_SECONDS = 2

# name: (row in the sprite sheet, number of frames, milliseconds per frame)
ANIMATIONS = {
    "idle": (0, 2, 500),
    "walk": (1, 6, 100),
    "bounce": (2, 4, 150),
    "bounce_walk": (3, 6, 100),
}

# reactions: name -> icon file shown above the duck
REACTIONS = {
    "exclamation": ASSETS / "exclamation_mark_icon.png",  # notification
    "heart": ASSETS / "heart_icon.png",  # "ok" / acknowledged
    "anger": ASSETS / "anger_icon.png",  # annoyed duck
}
# sounds: reaction name -> wav file played when that reaction starts
SOUNDS = {
    "exclamation": ASSETS / "quack.wav",
}
HEADROOM = 70  # empty space above the duck inside the window for the icon and the hop
ICON_Y = 20  # px from the top of the window, bigger = icon lower / closer to the duck
HOP_HEIGHT = 18  # px
HOP_COUNT = 2
HOP_MS = 450  # duration of one hop
TICK_MS = 30
TRANSPARENT = "#010101"


class YellowDuck:
    # cut the frames from the sprite sheet and return a list with them
    def cut_frames(self, sheet, row, count, mirror=False):
        frames = []
        size = FRAME_SIZE * SCALE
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
        self.root = root
        self.press = None
        self.dragging = False
        self.reacting = False
        self.rest_until = 0
        self.focused = bool(store and store.focus_until() > store.clock())
        self.roaming = not store or bool(store.preference("walk"))

        sheet = Image.open(ASSETS / "ducky_2_spritesheet.png").convert("RGBA")

        self.right = {}
        self.left = {}
        self.delays = {}
        for name, (row, count, delay) in ANIMATIONS.items():
            self.right[name] = self.cut_frames(sheet, row, count)
            self.left[name] = self.cut_frames(sheet, row, count, mirror=True)
            self.delays[name] = delay

        self.motion = "walk"
        self.shown = None
        self.index = 0  # track the current frame index
        self.dir = 1  # 1 = right, -1 = left

        self.label = tk.Label(root, image=self.right[self.current][0], bd=0, bg=TRANSPARENT)
        # the window is the duck + HEADROOM on top, the duck is placed manually so it can hop
        self.width = FRAME_SIZE * SCALE
        self.height = FRAME_SIZE * SCALE + HEADROOM
        self.work_area()
        self.x, self.y = self.left_edge, self.bottom
        self.label.place(x=0, y=HEADROOM)

        self.icons = {}
        for name, path in REACTIONS.items():
            self.icons[name] = tk.PhotoImage(file=path).zoom(SCALE)
        self.icon_label = tk.Label(root, bd=0, bg=TRANSPARENT)

        self.reaction_queue = queue.Queue()
        self.reaction_id = 0
        self.main_window = None
        self.label.configure(cursor="hand2")
        self.label.bind("<ButtonPress-1>", self.grab)
        self.label.bind("<B1-Motion>", self.drag)
        self.label.bind("<ButtonRelease-1>", self.release)
        self.label.bind("<Button-3>", self.quick_controls)
        self.icon_label.bind("<Button-1>", self.on_duck_click)

    def work_area(self):
        area = wintypes.RECT()
        if not ctypes.windll.user32.SystemParametersInfoW(48, 0, ctypes.byref(area), 0):
            area.right = self.root.winfo_screenwidth()
            area.bottom = self.root.winfo_screenheight()
        self.left_edge, self.top = area.left, area.top
        self.right_edge, self.bottom = area.right - self.width, area.bottom - self.height

    def place(self, x, y):
        self.x = min(max(self.left_edge, x), self.right_edge)
        self.y = min(max(self.top, y), self.bottom)
        self.root.geometry(f"{self.width}x{self.height}+{self.x}+{self.y}")

    def grab(self, event):
        self.press = event.x_root, event.y_root, self.x, self.y

    def drag(self, event):
        if not self.press:
            return
        x, y, start_x, start_y = self.press
        dx, dy = event.x_root - x, event.y_root - y
        if self.dragging or abs(dx) + abs(dy) > 5:
            self.dragging = True
            self.rest_until = 0
            self.place(start_x + dx, start_y + dy)

    def release(self, event):
        self.press = None
        if not self.dragging:
            self.on_duck_click(event)
        self.dragging = False

    def quick_controls(self, event):
        if not self.store:
            return
        popup(self.root, [
            ("Open Quack", self.on_duck_click),
            ("Pause walking" if self.roaming else "Resume walking", lambda: self.toggle("walk")),
            ("Mute" if self.store.preference("sound") else "Unmute", lambda: self.toggle("sound")),
            ("", None),
            ("Quit Quack", self.root.destroy),
        ], (event.x_root, event.y_root))

    def toggle(self, name):
        self.store.set_preference(name, not self.store.preference(name))
        self.refresh_reminders()
        if self.main_window and self.main_window.winfo_exists():
            if name == "sound":
                self.main_window.draw_sound()
            elif self.main_window.page == "Settings":
                self.main_window.roam.set(self.roaming)

    def start(self):
        self.place(self.x, self.y)
        self.move()
        self.poll_reactions()
        if self.store is not None:
            self.poll_reminders()

    # PUBLIC: call this from anywhere (even another thread) to make the duck bounce + show an icon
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

    # tkinter is not thread safe, so reactions are queued and picked up on the tk thread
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
        self.reacting = True

        if kind in SOUNDS and (not self.store or self.store.preference("sound")):
            try:
                winsound.PlaySound(str(SOUNDS[kind]), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
            except RuntimeError:
                self.root.bell()
        icon = self.icons[kind]
        self.icon_label.config(image=icon)
        self.icon_label.place(x=(self.width - icon.width()) // 2, y=min(ICON_Y, HEADROOM - icon.height()))

        total = HOP_MS * HOP_COUNT
        self.hop(rid, 0, total)

    def hop(self, rid, elapsed, total):
        if rid != self.reaction_id:  # a newer reaction took over
            return
        if elapsed >= total:
            self.label.place(x=0, y=HEADROOM)
            self.reacting = False
            self.show_alert()
            return
        offset = round(HOP_HEIGHT * abs(math.sin(math.pi * elapsed / HOP_MS)))
        self.label.place(x=0, y=HEADROOM - offset)
        self.root.after(TICK_MS, self.hop, rid, elapsed + TICK_MS, total)

    def set_animation(self, name):
        self.motion = name

    @property
    def current(self):
        if self.reacting:
            return "bounce"
        if not self.roaming or self.focused or self.press or self.rest_until:
            return "idle"
        return self.motion

    def move(self):
        now = time.monotonic()
        if self.rest_until and now >= self.rest_until and self.roaming and not self.focused:
            self.rest_until = 0
            self.dir = -self.dir
        if self.current in ("walk", "bounce_walk"):
            self.place(self.x + SPEED * self.dir, self.y)
            if self.x in (self.left_edge, self.right_edge):
                self.rest_until = now + REST_SECONDS
        # Draw on the same tick as movement so the first return step faces inward.
        self.animate(now)
        self.root.after(TICK_MS, self.move)

    def animate(self, now):
        name = self.current
        frames = (self.right if self.dir == 1 else self.left)[name]
        if self.shown != (name, self.dir):
            self.shown = name, self.dir
            self.index = 0
            self.next_frame = now + self.delays[name] / 1000
        elif now >= self.next_frame:
            self.index = (self.index + 1) % len(frames)
            self.next_frame = max(self.next_frame, now - TICK_MS / 1000) + self.delays[name] / 1000
        else:
            return
        self.label.config(image=frames[self.index])

    def show_alert(self):
        if self.pending_items and not self.focused:
            icon = self.icons["exclamation"]
            self.icon_label.configure(image=icon, cursor="hand2")
            self.icon_label.place(x=(self.width - icon.width()) // 2, y=ICON_Y)
        else:
            self.icon_label.place_forget()

    def refresh_reminders(self):
        items = self.store.pending()
        focused = self.store.focus_until() > self.store.clock()
        self.roaming = bool(self.store.preference("walk"))
        if items and not focused and (self.focused or {r[0] for r in items} - {r[0] for r in self.pending_items}):
            self.notify()
        self.focused = focused
        self.pending_items = items
        if not self.reacting:
            self.show_alert()
        if self.main_window is not None and self.main_window.winfo_exists():
            self.main_window.show_pending(items)

    def poll_reminders(self):
        self.root.after(1000, self.poll_reminders)
        self.work_area()
        if self.x > self.right_edge or self.y > self.bottom or self.x < self.left_edge or self.y < self.top:
            self.place(self.x, self.y)
        self.refresh_reminders()

    def on_duck_click(self, event=None):
        if self.store is None:  # standalone animation demo
            self.store = ReminderStore(":memory:")
            self.poll_reminders()
        if self.main_window is None or not self.main_window.winfo_exists():
            self.main_window = MainWindow(self.root, self.store, self.refresh_reminders, self.acknowledge, self.angry)
        self.refresh_reminders()
        self.main_window.open_inbox()
