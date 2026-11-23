import tkinter as tk
from PIL import Image, ImageTk, ImageOps
from quack.main_window import MainWindow
import ctypes
from ctypes import wintypes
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

    def __init__(self, root):
        self.root = root  # this is the window passed

        sheet = Image.open(r"assets\ducky_2_spritesheet.png").convert("RGBA")

        self.right = {}
        self.left = {}
        self.delays = {}
        for name, (row, count, delay) in ANIMATIONS.items():
            self.right[name] = self.cut_frames(sheet, row, count)
            self.left[name] = self.cut_frames(sheet, row, count, mirror=True)
            self.delays[name] = delay
        self.apply_scale(SCALE)

        self.current = "walk"
        self.index = 0  # track the current frame index
        self.dir = 1  # 1 = right, -1 = left
        self.x = 0
        self.y = root.winfo_screenheight() - FRAME_SIZE * SCALE - 50

        self.label = tk.Label(root, image=self.right[self.current][0], bd=0, bg="#010101") # windows should treat the bg color as transparent
        self.label.pack()
        self.main_window = None
        self.label.bind("<Button-1>", self.on_duck_click)

    def start(self):
        self.animate()
        self.move()

    def set_animation(self, name):
        self.current = name
        self.index = 0

    def move(self):
        if self.current in ("walk", "bounce_walk"):
            self.x += SPEED * self.dir
            if self.x <= 0 or self.x + FRAME_SIZE * SCALE >= self.root.winfo_screenwidth():
                self.dir = -self.dir
            self.root.geometry(f"+{self.x}+{self.y}")
        self.root.after(30, self.move)

    def animate(self):
        frames = (self.right if self.dir == 1 else self.left)[self.current]

        # loop back to the first frame if we reach the end
        self.index = (self.index + 1) % len(frames)

        self.label.config(image=frames[self.index])
        self.root.after(self.delays[self.current], self.animate)

    def on_duck_click(self, event):
        # If the window is already open, just bring it forward, prevents opening a million instances at once
        if self.main_window is not None and self.main_window.winfo_exists():
            self.main_window.lift()
            return
        self.main_window = MainWindow(self.root, self.apply_scale, self.scale)

    def apply_scale(self,scale):
        self.scale = scale
        self.animations = {
        name: [frame.zoom(scale) for frame in frames]
        for name, frames in self.raw_animations.items()
        }
        # update the label right away instead of waiting for the next tick
        if hasattr(self, "label"):
            self.label.config(image=self.animations[self.current][self.index])
        self.root.update_idletasks()
        w = self.root.winfo_reqwidth()
        h = self.root.winfo_reqheight()
        _, _, _, bottom = self.get_work_area()
        self.root.geometry(f"{w}x{h}+{self.root.winfo_x()}+{bottom - h}")

    # gets work area - taskbar, bottom of that area is where taskbar starts (where the quack sits)
    @staticmethod
    def get_work_area():
        rect = wintypes.RECT()
        ctypes.windll.user32.SystemParametersInfoW(48, 0, ctypes.byref(rect), 0)
        return rect.left, rect.top, rect.right, rect.bottom

