import math
import queue
import tkinter as tk
from quack.main_window import MainWindow
# settings
FRAME_SIZE = 32
SCALE = 3

# name: (row in the sprite sheet, number of frames, milliseconds per frame)
ANIMATIONS = {
    "idle": (0, 2, 500),
    "walk": (1, 6, 100),
    "bounce": (2, 4, 150),
    "bounce_walk": (3, 6, 100),
}

# reactions: name -> icon file shown above the duck
REACTIONS = {
    "exclamation": r"assets\exclamation_mark_icon.png",  # notification
    "heart": r"assets\heart_icon.png",  # "ok" / acknowledged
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
    def cut_frames(self, sheet, row, count):
        frames = []
        for col in range(count):
            x1 = col * FRAME_SIZE
            y1 = row * FRAME_SIZE
            frame = tk.PhotoImage(width=FRAME_SIZE, height=FRAME_SIZE)
            frame.tk.call(frame, "copy", sheet, "-from", x1, y1, x1 + FRAME_SIZE, y1 + FRAME_SIZE, "-to", 0, 0)
            frames.append(frame.zoom(SCALE))
        return frames

    def __init__(self, root):
        self.root = root  # this is the window passed

        sheet = tk.PhotoImage(file=r"assets\ducky_2_spritesheet.png")

        self.animations = {}
        self.delays = {}
        for name, (row, count, delay) in ANIMATIONS.items():
            self.animations[name] = self.cut_frames(sheet, row, count)
            self.delays[name] = delay

        self.current = "walk"
        self.index = 0  # track the current frame index
        self.label = tk.Label(root, image=self.animations[self.current][0], bd=0, bg=TRANSPARENT) # windows should treat the bg color as transparent
        # the window is the duck + HEADROOM on top, the duck is placed manually so it can hop
        self.width = FRAME_SIZE * SCALE
        self.height = FRAME_SIZE * SCALE + HEADROOM
        self.label.place(x=0, y=HEADROOM)

        self.icons = {}
        for name, path in REACTIONS.items():
            self.icons[name] = tk.PhotoImage(file=path).zoom(SCALE)
        self.icon_label = tk.Label(root, bd=0, bg=TRANSPARENT)

        self.reaction_queue = queue.Queue()
        self.reaction_id = 0  # lets a new reaction cancel the one in progress
        self.main_window = None
        self.label.bind("<Button-1>", self.on_duck_click)

    def start(self):
        self.animate()
        self.poll_reactions()

    # PUBLIC: call this from anywhere (even another thread) to make the duck bounce + show an icon
    # kind: "exclamation" for a notification, "heart" for ok / acknowledged
    def react(self, kind):
        if kind not in self.icons:
            raise ValueError(f"unknown reaction {kind!r}, use one of {list(self.icons)}")
        self.reaction_queue.put(kind)

    def notify(self):
        self.react("exclamation")

    def acknowledge(self):
        self.react("heart")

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
        # if we interrupt a running reaction, keep the animation from before it
        if not getattr(self, "reacting", False):
            self.previous = self.current
        self.reacting = True

        self.set_animation("bounce")
        icon = self.icons[kind]
        self.icon_label.config(image=icon)
        self.icon_label.place(x=(self.width - icon.width()) // 2, y=ICON_Y)

        total = HOP_MS * HOP_COUNT
        self.hop(rid, 0, total)

    def hop(self, rid, elapsed, total):
        if rid != self.reaction_id:  # a newer reaction took over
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

    def animate(self):
        frames = self.animations[self.current]
        self.index = self.index + 1

        # loop back to the first frame if we reach the end
        if self.index >= len(frames):
            self.index = 0

        self.label.config(image=frames[self.index])
        self.root.after(self.delays[self.current], self.animate) 
        

    def on_duck_click(self, event):
        # If the window is already open, just bring it forward, prevents opening a million instances at once
        if self.main_window is not None and self.main_window.winfo_exists():
            self.main_window.lift()
            return
        self.main_window = MainWindow(self.root)
