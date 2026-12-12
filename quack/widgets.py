"""Shared Tk controls for the Quack window."""
from functools import cache
from pathlib import Path
import tkinter as tk
from tkinter import font, ttk

from PIL import Image, ImageDraw, ImageFont, ImageTk

ASSETS = Path(__file__).resolve().parents[1] / "assets"
PAPER = "#f6f8f5"
WHITE = "#ffffff"
INK = "#193831"
MUTED = "#586e67"
LINE = "#e3eae4"
GREEN = "#17644f"
MINT = "#e0f3e9"
RED = "#b3382d"
FONT = "Segoe UI"


def label(parent, text, size=14, color=INK, bold=False, **options):
    return tk.Label(parent, text=text, bg=parent["bg"], fg=color, padx=0, pady=0,
                    font=(FONT, -size, "bold" if bold else "normal"), **options)


def rule(parent):
    tk.Frame(parent, bg=LINE, height=1).pack(fill="x")


def frame(parent, **options):
    return tk.Frame(parent, bg=parent["bg"], **options)


@cache
def icon_font(size):
    return ImageFont.truetype("segmdl2.ttf", size)


def rounded(width, height, radius, fill, border=None):
    # Render only the corners at high resolution to keep window resizing cheap.
    picture = Image.new("RGBA", (width, height), fill)
    pen = ImageDraw.Draw(picture)
    if border:
        pen.rectangle((0, 0, width - 1, height - 1), outline=border)
    size = 2 * radius
    corner = Image.new("RGBA", (size * 3, size * 3))
    ImageDraw.Draw(corner).ellipse((0, 0, size * 3 - 1, size * 3 - 1), fill, border, 3)
    corner = corner.resize((size, size), Image.Resampling.LANCZOS)
    for x, y in ((0, 0), (0, radius), (radius, 0), (radius, radius)):
        picture.paste(corner.crop((x, y, x + radius, y + radius)),
                      (width - radius if x else 0, height - radius if y else 0))
    return picture


def card(parent, *, color=WHITE, border=LINE, **pack):
    shell = frame(parent)
    shell.pack(**pack)
    background = label(shell, "")
    background.place(relwidth=1, relheight=1)

    def resize(event):
        if min(event.width, event.height) >= 32:
            background.image = ImageTk.PhotoImage(rounded(event.width, event.height, 16, color, border))
            background.configure(image=background.image)

    shell.bind("<Configure>", resize)
    content = tk.Frame(shell, bg=color)
    content.pack(fill="both", expand=True, padx=20, pady=17)
    return content


def glyph(code, size, color, background=None):
    image = rounded(size, size, 10, background) if background else Image.new("RGBA", (size, size))
    pixels = size // 2 if background else size - 2
    if code == "water":
        drop = Image.new("RGBA", (80, 80))
        pen = ImageDraw.Draw(drop)
        pen.polygon([(40, 0), (16, 36), (64, 36)], fill=color)
        pen.ellipse((12, 24, 68, 79), fill=color)
        pen.arc((21, 33, 59, 70), 100, 170, fill=WHITE, width=5)
        image.alpha_composite(drop.resize((pixels, pixels), Image.Resampling.LANCZOS), (10, 10))
    else:
        face = icon_font(pixels)
        ImageDraw.Draw(image).text((size / 2, size / 2), code, color, font=face, anchor="mm")
    return ImageTk.PhotoImage(image)


def icon(parent, code, size, color, background=None):
    view = label(parent, "")
    view.image = glyph(code, size, color, background)
    view.configure(image=view.image)
    return view


def button(parent, text, command, style="plain", *, symbol=None, height=36, pad=14):
    bg, fg, hover = {
        "primary": (GREEN, WHITE, "#0b4d3c"),
        "soft": (MINT, GREEN, "#c8eada"),
        "plain": (parent["bg"], MUTED, "#eaf0ec"),
        "danger": (parent["bg"], RED, "#fcece9"),
    }[style]
    face = font.Font(family=FONT, size=-14, weight="bold")
    prefix = "     " if symbol and text else ""
    width = face.measure(prefix + text) + pad * 2 if text else height

    def skin(fill):
        picture = rounded(width, height, 10, fill)
        if symbol:
            pen = ImageDraw.Draw(picture)
            x = pad + 6 if text else width / 2
            code = "\ue73e" if symbol == "\uecca" and fill == hover else symbol
            pen.text((x, height / 2), code, fg, font=icon_font(15), anchor="mm")
        return ImageTk.PhotoImage(picture)

    normal, active = skin(bg), skin(hover)
    control = tk.Button(parent, text=prefix + text, image=normal, compound="center",
                        font=face, fg=fg, bg=parent["bg"], activeforeground=fg,
                        activebackground=parent["bg"], command=command, padx=0, pady=0,
                        relief="flat", overrelief="flat", bd=0, highlightthickness=0, cursor="hand2")
    control.face = face

    def highlight(event):
        selected = event.type in (tk.EventType.Enter, tk.EventType.FocusIn)
        control.configure(image=active if selected else normal)
        control.configure(underline=len(prefix) if event.type == tk.EventType.FocusIn and text else -1)

    for event in ("<Enter>", "<Leave>", "<FocusIn>", "<FocusOut>"):
        control.bind(event, highlight)
    control.bind("<Return>", lambda _: control.invoke())
    return control


def field(parent, value="", width=12):
    entry = tk.Entry(parent, font=(FONT, -15), width=width, fg=INK, bg=WHITE, bd=5,
                     relief="flat", highlightthickness=1, highlightbackground="#bfd0c7",
                     highlightcolor=GREEN, insertbackground=GREEN, selectbackground=GREEN)
    entry.insert(0, value)
    return entry


def popup(owner, items, position=None):
    if hasattr(owner, "popup_menu"):
        owner.popup_menu.destroy()
    menu = owner.popup_menu = tk.Menu(owner, tearoff=False)
    for name, command in items:
        if command is None:
            menu.add_separator()
        else:
            menu.add_command(label=name, command=command)
    if position is None:
        position = (owner.winfo_rootx(), owner.winfo_rooty() + owner.winfo_height())
    menu.tk_popup(*position)


class ScrollPage(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=PAPER)
        self.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(self, bg=PAPER, highlightthickness=0, yscrollincrement=16)
        self.bar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.bar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.body = frame(self)
        self.item = self.canvas.create_window(0, 0, window=self.body, anchor="nw")
        self.canvas.bind("<Configure>", self.resize)
        self.body.bind("<Configure>", self.resize)
        parent.bind("<MouseWheel>", self.scroll)
        parent.bind("<FocusIn>", self.reveal)

    def resize(self, _):
        width = self.canvas.winfo_width()
        height = self.body.winfo_reqheight()
        self.canvas.itemconfigure(self.item, width=width)
        self.canvas.configure(scrollregion=(0, 0, width, height))
        if height > self.canvas.winfo_height():
            self.bar.pack(side="right", fill="y")
        else:
            self.bar.pack_forget()

    def scroll(self, event):
        if self.bar.winfo_ismapped():
            self.canvas.yview_scroll(-int(event.delta / 120) * 3, "units")

    def reveal(self, event):
        widget = event.widget
        if not str(widget).startswith(str(self.body) + ".") or not self.bar.winfo_ismapped():
            return
        y = widget.winfo_rooty() - self.canvas.winfo_rooty()
        if y < 0 or y + widget.winfo_height() > self.canvas.winfo_height():
            offset = widget.winfo_rooty() - self.body.winfo_rooty()
            self.canvas.yview_moveto((offset - 30) / self.body.winfo_height())
