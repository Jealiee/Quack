import tkinter as tk
import ctypes
import sys
from pathlib import Path

# settings
FRAME_SIZE = 32
SCALE = 3
SPRITE_SHEET = Path(__file__).resolve().parent.parent / "assets" / "ducky_2_spritesheet.png"


class LinuxWindowShape:
    """Apply a per-pixel window shape to Tk's X11 window."""

    def __init__(self, root):
        self.root = root
        self.display = None
        self.previous_mask = None

        if sys.platform != "linux":
            return

        try:
            self.x11 = ctypes.CDLL("libX11.so.6")
            self.xext = ctypes.CDLL("libXext.so.6")
            self.x11.XOpenDisplay.restype = ctypes.c_void_p
            self.display = self.x11.XOpenDisplay(None)
            if not self.display:
                raise RuntimeError("XOpenDisplay returned no display")
        except (OSError, RuntimeError):
            self.display = None

    def apply(self, image):
        if not self.display:
            return

        self.root.update_idletasks()
        width = image.width()
        height = image.height()
        row_bytes = (width + 7) // 8
        bitmap = (ctypes.c_ubyte * (row_bytes * height))()

        for y in range(height):
            for x in range(width):
                if not image.transparency_get(x, y):
                    bitmap[y * row_bytes + x // 8] |= 1 << (x % 8)

        window = self.root.winfo_id()
        self.x11.XCreateBitmapFromData.restype = ctypes.c_ulong
        mask = self.x11.XCreateBitmapFromData(
            self.display, window, bitmap, width, height
        )
        if not mask:
            return

        # ShapeBounding = 0, ShapeSet = 0.
        self.xext.XShapeCombineMask(
            self.display, window, 0, 0, 0, mask, 0
        )
        self.x11.XFlush(self.display)

        if self.previous_mask:
            self.x11.XFreePixmap(self.display, self.previous_mask)
        self.previous_mask = mask

    def close(self):
        if self.display:
            if self.previous_mask:
                self.x11.XFreePixmap(self.display, self.previous_mask)
            self.x11.XCloseDisplay(self.display)
            self.previous_mask = None
            self.display = None

# name: (row in the sprite sheet, number of frames, milliseconds per frame)
ANIMATIONS = {
    "idle": (0, 2, 500),
    "walk": (1, 6, 100),
    "bounce": (2, 4, 150),
    "bounce_walk": (3, 6, 100),
}


class YellowDuck:
    # cut the frames from the sprite sheet and return a list with them
    def cut_frames(self, sheet, row, count):
        frames = []
        for col in range(count):
            x1 = col * FRAME_SIZE
            y1 = row * FRAME_SIZE
            frame = tk.PhotoImage(width=FRAME_SIZE, height=FRAME_SIZE)
            frame.tk.call(
                frame,
                "copy",
                sheet,
                "-from",
                x1,
                y1,
                x1 + FRAME_SIZE,
                y1 + FRAME_SIZE,
                "-to",
                0,
                0,
            )
            frames.append(frame.zoom(SCALE))
        return frames

    def __init__(self, root):
        self.root = root  # this is the window passed

        # Resolve the asset from this module's location instead of the process's
        # working directory. This works when launched from either the project
        # root, an IDE, or another directory.
        sheet = tk.PhotoImage(file=str(SPRITE_SHEET))

        self.animations = {}
        self.delays = {}
        for name, (row, count, delay) in ANIMATIONS.items():
            self.animations[name] = self.cut_frames(sheet, row, count)
            self.delays[name] = delay

        self.current = "walk"
        self.index = 0  # track the current frame index
        self.window_shape = LinuxWindowShape(root)
        self.label = tk.Label(
            root,
            image=self.animations[self.current][0],
            bd=0,
            bg=root.cget("bg"),
        )
        self.label.pack()
        self.window_shape.apply(self.animations[self.current][0])

    def start(self):
        self.animate()

    def set_animation(self, name):
        self.current = name
        self.index = 0
        self.label.config(image=self.animations[self.current][self.index])
        self.window_shape.apply(self.animations[self.current][self.index])

    def animate(self):
        frames = self.animations[self.current]
        self.index = self.index + 1

        # loop back to the first frame if we reach the end
        if self.index >= len(frames):
            self.index = 0

        self.label.config(image=frames[self.index])
        self.window_shape.apply(frames[self.index])
        self.root.after(self.delays[self.current], self.animate)
