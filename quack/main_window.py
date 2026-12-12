import math
import tkinter as tk
from datetime import datetime, timedelta
from tkinter import messagebox, ttk

from PIL import Image, ImageOps, ImageTk

from quack.reminders import REPEATS
from quack.widgets import (
    ASSETS, FONT, GREEN, INK, MUTED, PAPER, RED, WHITE,
    ScrollPage, button, card, field, frame, icon, label, popup, rounded, rule,
)

ROUTINES = {
    "water": ("Drink water", "water", "#2775a1", "#def2ff"),
    "screen": ("Screen break", "\ue7f4", "#7659ad", "#eee8fc"),
    "fact": ("Random fact", "\uea80", "#9d620a", "#fff1cd"),
}


def due_text(timestamp, today):
    due = datetime.fromtimestamp(timestamp)
    day = (due.date() - today).days
    prefix = {0: "Today", 1: "Tomorrow", -1: "Yesterday"}.get(day, due.strftime("%d %b %Y"))
    return f"{prefix}  ·  {due:%H:%M}"


def clear(parent):
    for child in parent.winfo_children():
        child.destroy()


class MainWindow(tk.Toplevel):
    def __init__(self, root, store, changed, acknowledged=lambda: None, snoozed=lambda: None):
        super().__init__(root, bg=PAPER)
        self.store = store
        self.changed = changed
        self.acknowledged = acknowledged
        self.snoozed = snoozed
        self.pending = []
        self.page = None
        self.completed = False
        self.alert_start = 0
        self.title("Quack")
        width = min(960, self.winfo_screenwidth() - 48)
        height = min(690, self.winfo_screenheight() - 100)
        self.geometry(f"{width}x{height}+{(self.winfo_screenwidth()-width)//2}+{(self.winfo_screenheight()-height)//2}")
        self.minsize(768, 480)
        with Image.open(ASSETS / "pond.png") as pond:
            self.pond = pond.convert("RGBA")
        with Image.open(ASSETS / "ducky_2_spritesheet.png") as sheet:
            duck = sheet.crop((0, 0, 32, 32))
        self.logo = ImageTk.PhotoImage(duck.resize((48, 48), Image.Resampling.NEAREST))
        self.empty_duck = ImageTk.PhotoImage(duck.resize((80, 80), Image.Resampling.NEAREST))
        self.iconphoto(True, self.logo)
        head = tk.Frame(self, bg=WHITE, height=72)
        head.pack(fill="x")
        label(head, "", image=self.logo).place(x=22, rely=0.46, anchor="w")
        label(head, "Quack", 24, bold=True).place(x=74, rely=0.48, anchor="w")
        self.tabs = frame(head)
        self.tabs.place(relx=0.5, rely=0.5, anchor="center")
        self.sound = frame(head)
        self.sound.place(relx=1, x=-24, rely=0.5, anchor="e")
        self.draw_sound()
        rule(self)
        self.scroll = ScrollPage(self)
        self.body = frame(self.scroll.body)
        self.body.pack(fill="x", padx=28, pady=24)
        self.bind("<Control-n>", lambda _: self.task_form())
        self.bind("<Escape>", lambda _: self.close())
        self.protocol("WM_DELETE_WINDOW", self.close)
        for index, name in enumerate(("Today", "Tasks", "Settings"), 1):
            self.bind(f"<Control-Key-{index}>", lambda _, page=name: self.navigate(page))

    def draw_sound(self):
        clear(self.sound)
        enabled = self.store.preference("sound")
        button(self.sound, "Sound on" if enabled else "Muted", self.toggle_sound,
               symbol="\ue767" if enabled else "\ue74f").pack()

    def toggle_sound(self):
        self.store.set_preference("sound", not self.store.preference("sound"))
        self.draw_sound()

    def open_inbox(self):
        self.deiconify()
        self.lift()
        if self.grab_current():
            return
        if self.page != "Settings" or not self.dirty:
            self.navigate("Today")

    def can_leave(self):
        return self.page != "Settings" or not self.dirty or messagebox.askyesno(
            "Leave settings?", "Discard your unsaved changes?", parent=self)

    def close(self):
        if self.can_leave():
            self.destroy()

    def navigate(self, page):
        if not self.can_leave():
            return
        self.page = page
        self.alert_start = 0
        clear(self.tabs)
        for name, symbol in (("Today", "\ue787"), ("Tasks", "\ue9d5"), ("Settings", "\ue713")):
            button(self.tabs, name, lambda p=name: self.navigate(p),
                   "soft" if self.page == name else "plain", symbol=symbol, pad=18).pack(side="left", padx=3)
        self.scroll.canvas.yview_moveto(0)
        self.render()

    def render(self):
        clear(self.body)
        if self.page == "Today":
            self.today()
        elif self.page == "Tasks":
            self.tasks_page()
        elif self.page == "Settings":
            self.settings_page()

    def show_pending(self, items):
        now = datetime.fromtimestamp(self.store.clock())
        refresh = self.pending != items
        self.pending = items
        if self.page == "Today":
            if refresh or self.hour != now.replace(minute=0, second=0, microsecond=0):
                self.render()
            else:
                self.tick()
        elif self.page == "Tasks" and self.tasks_day != now.date():
            self.task_list()

    def today(self):
        now = datetime.fromtimestamp(self.store.clock())
        self.hour = now.replace(minute=0, second=0, microsecond=0)
        self.banner(now)
        focusing = self.focus_end > self.store.clock()
        alerts_shown = self.pending if not focusing else []
        if alerts_shown:
            alerts = card(self.body, fill="x", pady=(16, 0), color="#fff9e9", border="#f3dfaa")
            self.alert_start = min(self.alert_start, (len(alerts_shown) - 1) // 5 * 5)
            for index, (key, message, due) in enumerate(alerts_shown[self.alert_start:self.alert_start + 5]):
                if index:
                    rule(alerts)
                self.alert(alerts, key, message, due)
            self.pager(alerts, self.alert_start, len(alerts_shown), 5, self.show_alerts)
        columns = frame(self.body)
        columns.pack(fill="x", pady=(18, 0))
        columns.columnconfigure(0, weight=3, uniform="panes")
        columns.columnconfigure(1, weight=2, uniform="panes")
        left, right = frame(columns), frame(columns)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 9))
        right.grid(row=0, column=1, sticky="nsew", padx=(9, 0))

        tasks = card(left, fill="both", expand=True)
        bar = frame(tasks)
        bar.pack(fill="x", pady=(0, 8))
        label(bar, "Today’s tasks", 20, bold=True).pack(side="left")
        button(bar, "Add task", self.task_form, "primary", symbol="\ue710").pack(side="right")
        alerted = {key for key, _, due in alerts_shown if due is not None}
        rows = [r for r in self.store.tasks() if datetime.fromtimestamp(r["due"]).date() <= now.date()
                and f'task-{r["id"]}' not in alerted]
        rule(tasks)
        if not rows:
            if alerted:
                self.empty(tasks, "Nothing else due", "See your active reminders above.")
            else:
                self.empty(tasks, "Your day is clear", "No tasks due today.")
        for row in rows[:3]:
            self.task_row(tasks, row)
        if rows or alerted:
            button(tasks, "View all tasks  →", lambda: self.navigate("Tasks"), pad=0).pack(anchor="w", pady=(4, 0))

        routines = card(right, fill="both", expand=True)
        bar = frame(routines)
        bar.pack(fill="x", pady=(0, 8))
        label(bar, "Routines", 20, bold=True).pack(side="left")
        button(bar, "Edit", lambda: self.navigate("Settings"), symbol="\ue70f", pad=6).pack(side="right")
        rule(routines)
        self.countdowns = []
        for row in self.store.settings():
            self.routine_row(routines, row)
        self.tick()

    def banner(self, now):
        cover = tk.Canvas(self.body, height=218, bg=PAPER, highlightthickness=0)
        cover.pack(fill="x")
        image = cover.create_image(0, 0, anchor="nw")

        def resize(event):
            w, h = event.width, event.height
            if w < 40:
                return
            # Keep the pond in frame on wide screens by extending the open sky.
            width = min(w, int(h * 4.25))
            art = ImageOps.fit(self.pond, (width, h), centering=(0.5, 0.62))
            background = rounded(w, h, 20, "#fff5c3")
            art.putalpha(background.getchannel("A").crop((w - width, 0, w, h)))
            background.paste(art, (w - width, 0))
            cover.photo = ImageTk.PhotoImage(background)
            cover.itemconfigure(image, image=cover.photo)

        cover.bind("<Configure>", resize)
        cover.create_text(32, 42, text=now.strftime("%A, %B %d").upper().replace(" 0", " "),
                          font=(FONT, -13, "bold"), fill="#556342", anchor="w")
        greeting = "morning" if now.hour < 12 else "afternoon" if now.hour < 18 else "evening"
        end = self.store.focus_until()
        focusing = end > self.store.clock()
        self.headline = cover.create_text(30, 86, text=f"Good {greeting}!", font=(FONT, -33, "bold"),
                                          fill=INK, anchor="w")
        self.cover = cover
        self.focus_end = end
        if end and not focusing:
            cover.itemconfigure(self.headline, text="Well done!")
            cover.create_text(32, 138, text="Your focus session is complete.", font=(FONT, -15), fill=INK, anchor="w")
            return
        controls = tk.Frame(cover, bg="#fff6c4")
        cover.create_window(32, 148, anchor="w", window=controls)
        if focusing:
            button(controls, "End focus", self.end_focus, "primary", symbol="\ue71a", height=40).pack(side="left")
            label(controls, "Alerts paused", 13, MUTED).pack(side="left", padx=(10, 0))
        else:
            start = button(controls, "Start focus  ▾", self.choose_focus, "primary", symbol="\ue768", height=40)
            start.pack()
            self.focus_button = start

    def choose_focus(self):
        popup(self.focus_button, [(f"{n} minutes", lambda m=n: self.start_focus(m)) for n in (15, 25, 45, 60)])

    def start_focus(self, minutes):
        self.store.start_focus(minutes)
        self.changed()
        if self.focus_end != self.store.focus_until():
            self.render()

    def end_focus(self):
        self.store.resolve("focus")
        self.changed()
        if self.focus_end:
            self.render()

    def routine_row(self, parent, row):
        name, code, fg, bg = ROUTINES[row["kind"]]
        line = frame(parent)
        line.pack(fill="x", pady=16)
        icon(line, code, 40, fg, bg).pack(side="left", padx=(0, 12))
        copy = frame(line)
        copy.pack(side="left", fill="x", expand=True)
        label(copy, name, 15, bold=True).pack(anchor="w")
        interval = str(row["low"]) if row["low"] == row["high"] else f'{row["low"]}–{row["high"]}'
        label(copy, f"Every {interval} min", 13, MUTED).pack(anchor="w")
        status = label(line, "", 13, GREEN, bold=True)
        status.pack(side="right")
        self.countdowns.append((row, status))
        if row["kind"] != "fact":
            rule(parent)

    def tick(self):
        now = self.store.clock()
        if self.focus_end > now:
            minutes, seconds = divmod(math.ceil(self.focus_end - now), 60)
            self.cover.itemconfigure(self.headline, text=f"Focus   {minutes:02}:{seconds:02}")
        for row, status in self.countdowns:
            if not row["enabled"]:
                status.configure(text="Off", fg=MUTED)
            elif row["state"] == "pending":
                status.configure(text="Ready", fg="#995a12")
            else:
                minutes = math.ceil((row["next_at"] - now) / 60)
                prefix = "Zz  " if row["state"] == "snoozed" else "In "
                status.configure(text=f"{prefix}{max(1, minutes)} min")

    def alert(self, parent, key, message, due):
        line = frame(parent)
        line.pack(fill="x", pady=6)
        icon(line, "\uea8f", 22, "#986518").pack(side="left", padx=(0, 12))
        action = "Complete" if due is not None else "Dismiss" if key in ("fact", "focus") else "Done"
        button(line, action, lambda: self.resolve(key), "primary").pack(side="right")
        if action != "Dismiss":
            snooze = button(line, "Snooze  ▾", lambda: popup(snooze, [
                (f"{n} minutes", lambda m=n: self.resolve(key, m)) for n in (5, 10, 30, 60)]))
            snooze.pack(side="right", padx=8)
        text = frame(line)
        text.pack(side="left", fill="x", expand=True)
        label(text, message, 15, bold=True, wraplength=380, justify="left").pack(anchor="w")
        if due is not None:
            label(text, f"Due {due_text(due, self.hour.date())}", 13, MUTED).pack(anchor="w")

    def resolve(self, key, minutes=0):
        previous = self.pending
        self.store.resolve(key, snooze=bool(minutes), minutes=minutes)
        self.changed()
        if self.page == "Tasks":
            self.task_list()
        elif self.page == "Today" and previous == self.pending:
            self.render()
        if minutes:
            self.snoozed()
        else:
            self.acknowledged()

    def empty(self, parent, title, subtitle):
        space = frame(parent)
        space.pack(fill="both", expand=True, pady=(18, 30))
        label(space, "", image=self.empty_duck).pack()
        label(space, title, 17, bold=True).pack(pady=(6, 2))
        label(space, subtitle, 14, MUTED).pack()

    def tasks_page(self):
        head = frame(self.body)
        head.pack(fill="x", pady=(0, 18))
        label(head, "Tasks", 28, bold=True).pack(side="left")
        button(head, "Add task", self.task_form, "primary", symbol="\ue710", height=40).pack(side="right")
        area = card(self.body, fill="x")
        filters = frame(area)
        filters.pack(fill="x", pady=(0, 14))
        self.filters = frame(filters)
        self.filters.pack(side="left")
        self.search = field(filters, width=23)
        self.search.pack(side="right")
        label(filters, "Search", 14, MUTED).pack(side="right", padx=10)
        self.query = tk.StringVar(self)
        self.search.configure(textvariable=self.query)
        self.query.trace_add("write", lambda *_: self.task_list(0))
        rule(area)
        self.rows = frame(area)
        self.rows.pack(fill="x")
        self.filter_tasks(self.completed)

    def filter_tasks(self, completed):
        self.completed = completed
        clear(self.filters)
        for done, title in ((False, "Open"), (True, "Completed")):
            button(self.filters, title, lambda d=done: self.filter_tasks(d),
                   "soft" if done == completed else "plain").pack(side="left", padx=(0, 6))
        self.task_list(0)

    def show_alerts(self, start):
        self.alert_start = start
        self.scroll.canvas.yview_moveto(0)
        self.render()

    def pager(self, parent, start, count, size, show):
        if count <= size:
            return
        bar = frame(parent)
        bar.pack(fill="x", pady=(8, 0))
        label(bar, f"{start + 1}–{min(start + size, count)} of {count}", 13, MUTED).pack(side="left")
        if start + size < count:
            button(bar, "Next  →", lambda: show(start + size)).pack(side="right")
        if start:
            button(bar, "←  Previous", lambda: show(start - size)).pack(side="right")

    def task_list(self, start=None):
        clear(self.rows)
        self.tasks_day = datetime.fromtimestamp(self.store.clock()).date()
        term = self.search.get().strip().casefold()
        rows = [r for r in self.store.tasks(self.completed) if term in r["title"].casefold()]
        if start is not None:
            self.scroll.canvas.yview_moveto(0)
            self.task_start = start
        self.task_start = min(self.task_start, max(0, len(rows) - 1) // 12 * 12)
        if not rows:
            if term:
                self.empty(self.rows, "No matching tasks", "Try a different search.")
            elif self.completed:
                self.empty(self.rows, "No completed tasks", "Finished one-time tasks will appear here.")
            else:
                self.empty(self.rows, "No open tasks", "Use Add task or press Ctrl+N to plan something.")
        for row in rows[self.task_start:self.task_start + 12]:
            self.task_row(self.rows, row)
        self.pager(self.rows, self.task_start, len(rows), 12, self.task_list)

    def task_row(self, parent, row):
        line = frame(parent)
        line.pack(fill="x", pady=10)
        key = f'task-{row["id"]}'
        if row["done"]:
            button(line, "Reopen", lambda: self.reopen(row), "soft").pack(side="right")
            button(line, "Delete", lambda: self.delete(row), "danger").pack(side="right", padx=6)
        else:
            button(line, "", lambda: self.resolve(key), symbol="\uecca", height=30).pack(side="left", padx=(0, 6))
            button(line, "Edit", lambda: self.task_form(row), pad=6).pack(side="right")
        copy = frame(line)
        copy.pack(side="left", fill="x", expand=True)
        label(copy, row["title"], 15, bold=True, justify="left",
              wraplength=280 if self.page == "Today" else 450).pack(anchor="w")
        now = self.store.clock()
        details = due_text(row["due"], datetime.fromtimestamp(now).date())
        if row["repeat_days"]:
            details += "  ·  Daily" if row["repeat_days"] == 1 else "  ·  Weekly"
        if not row["done"] and row["remind_at"] > max(row["due"] - row["lead"] * 60, now):
            details += f'  ·  Snoozed to {datetime.fromtimestamp(row["remind_at"]):%H:%M}'
        color = RED if not row["done"] and row["due"] < now else MUTED
        label(copy, details, 13, color, wraplength=275 if self.page == "Today" else 450, justify="left").pack(anchor="w")
        rule(parent)

    def reopen(self, row):
        self.store.reopen(row["id"])
        self.changed()
        self.filter_tasks(False)

    def delete(self, row, dialog=None):
        if messagebox.askyesno("Delete task?", f'Delete “{row["title"]}”?', parent=dialog or self):
            self.store.delete_task(row["id"])
            if dialog:
                dialog.destroy()
            self.changed()
            self.render()

    def task_form(self, row=None):
        dialog = tk.Toplevel(self, bg=WHITE)
        dialog.withdraw()
        dialog.title("Edit task" if row else "Add task")
        dialog.transient(self)
        dialog.resizable(False, False)
        panel = frame(dialog)
        panel.pack(fill="both", expand=True, padx=26, pady=22)
        label(panel, dialog.title(), 23, bold=True).pack(anchor="w", pady=(0, 18))
        label(panel, "Task name", bold=True).pack(anchor="w")
        title = field(panel, row["title"] if row else "", 42)
        title.pack(fill="x", pady=(6, 16))
        now = datetime.fromtimestamp(self.store.clock())
        due = datetime.fromtimestamp(row["due"]) if row else now + timedelta(hours=1)
        dates = frame(panel)
        dates.pack(fill="x")
        label(dates, "Due date", bold=True).grid(row=0, column=0, sticky="w")
        label(dates, "Local time", bold=True).grid(row=0, column=1, sticky="w")
        day = field(dates, due.strftime("%Y-%m-%d"), 19)
        clock = field(dates, due.strftime("%H:%M"))
        day.grid(row=1, column=0, pady=6, padx=(0, 12), sticky="ew")
        clock.grid(row=1, column=1, pady=6, sticky="ew")
        dates.columnconfigure(0, weight=1)
        dates.columnconfigure(1, weight=1)

        def set_day(offset):
            day.delete(0, "end")
            day.insert(0, (now.date() + timedelta(days=offset)).isoformat())

        shortcuts = frame(panel)
        shortcuts.pack(fill="x", pady=(0, 16))
        for name, days in (("Today", 0), ("Tomorrow", 1), ("In a week", 7)):
            button(shortcuts, name, lambda d=days: set_day(d), "soft", height=30, pad=10).pack(side="left", padx=(0, 6))
        label(panel, "Remind me", bold=True).pack(anchor="w")
        options = frame(panel)
        options.pack(fill="x", pady=(6, 16))
        lead = field(options, row["lead"] if row else 10, 7)
        lead.pack(side="left")
        label(options, "minutes before", color=MUTED).pack(side="left", padx=10)
        label(panel, "Repeat", bold=True).pack(anchor="w")
        repeat = ttk.Combobox(panel, values=list(REPEATS), state="readonly", font=(FONT, -15))
        repeat.current(list(REPEATS.values()).index(row["repeat_days"] if row else 0))
        repeat.pack(fill="x", pady=(6, 0), ipady=3)
        error = label(panel, "", 13, RED, wraplength=355, justify="left")
        error.pack(anchor="w", pady=6)

        def save():
            try:
                local = datetime.strptime(day.get().strip() + " " + clock.get().strip(), "%Y-%m-%d %H:%M")
                timestamp = local.timestamp()
                if datetime.fromtimestamp(timestamp) != local or local.year >= 9999:
                    raise ValueError
            except (ValueError, OverflowError, OSError):
                error.configure(text="Use a valid local date (YYYY-MM-DD) and time (HH:MM).")
                return
            try:
                minutes = int(lead.get())
            except ValueError:
                error.configure(text="Enter a whole number of minutes.")
                return
            try:
                self.store.save_task(title.get(), timestamp, minutes, row["id"] if row else None,
                                     REPEATS[repeat.get()])
            except ValueError as exc:
                error.configure(text=str(exc))
                return
            dialog.destroy()
            self.changed()
            self.completed = False
            if self.page == "Tasks" or (self.page == "Today" and local.date() > now.date()):
                self.navigate("Tasks")
            elif self.page == "Today":
                self.render()

        actions = frame(panel)
        actions.pack(fill="x")
        if row:
            button(actions, "Delete", lambda: self.delete(row, dialog), "danger", pad=6).pack(side="left")
        button(actions, "Save task", save, "primary").pack(side="right")
        button(actions, "Cancel", dialog.destroy).pack(side="right", padx=5)
        dialog.bind("<Escape>", lambda _: dialog.destroy())
        for entry in (title, day, clock, lead):
            entry.bind("<Return>", lambda _: save())
        dialog.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() - dialog.winfo_reqwidth()) // 2
        y = self.winfo_rooty() + (self.winfo_height() - dialog.winfo_reqheight()) // 2
        dialog.geometry(f"+{max(0, x)}+{max(0, y)}")
        dialog.deiconify()
        dialog.grab_set()
        title.focus_set()

    def settings_page(self):
        self.dirty = False
        head = frame(self.body)
        head.pack(fill="x", pady=(0, 18))
        label(head, "Settings", 28, bold=True).pack(side="left")
        button(head, "Save settings", self.save_settings, "primary", symbol="\ue73e", height=40).pack(side="right")
        settings = card(self.body, fill="x")
        label(settings, "Reminders", 20, bold=True).pack(anchor="w")
        label(settings, "Choose which reminders to show and how often they appear.", color=MUTED).pack(
            anchor="w", pady=(4, 14))
        rule(settings)

        def toggle(parent, name, enabled, command=None):
            value = tk.BooleanVar(self, bool(enabled))
            if command is None:
                value.trace_add("write", self.mark_dirty)
            tk.Checkbutton(parent, text=name, variable=value, command=command, bg=WHITE, fg=INK, activebackground=WHITE,
                           activeforeground=GREEN, font=(FONT, -15, "bold"), bd=0, cursor="hand2",
                           anchor="w").pack(side="left")
            return value

        self.options = {}
        for row in self.store.settings():
            kind = row["kind"]
            line = frame(settings)
            line.pack(fill="x", pady=10)
            enabled = toggle(line, ROUTINES[kind][0], row["enabled"])
            label(line, "min", color=MUTED).pack(side="right", padx=(10, 0))
            high = None
            if kind == "fact":
                high = field(line, row["high"], 7)
                high.pack(side="right")
                high.bind("<KeyRelease>", self.mark_dirty)
                label(line, "to", color=MUTED).pack(side="right", padx=10)
            low = field(line, row["low"], 7)
            low.pack(side="right")
            low.bind("<KeyRelease>", self.mark_dirty)
            label(line, "Every", color=MUTED).pack(side="right", padx=10)
            self.options[kind] = (enabled, low, high or low)
            rule(settings)
        line = frame(settings)
        line.pack(fill="x", pady=(12, 0))
        self.task_alerts = toggle(line, "Task alerts", self.store.tasks_enabled())
        label(line, "Set the lead time on each task.", color=MUTED).pack(side="right")
        companion = card(self.body, fill="x", pady=(16, 0))
        label(companion, "Desktop duck", 20, bold=True).pack(anchor="w", pady=(0, 12))
        row = frame(companion)
        row.pack(fill="x")
        self.roam = toggle(row, "Walk along the taskbar", self.store.preference("walk"), self.apply_walking)
        label(row, "Drag the duck to move it. Right-click for quick controls.", color=MUTED).pack(side="right")
        footer = frame(self.body)
        footer.pack(fill="x", pady=(14, 0))
        label(footer, "Closing this window keeps the duck running.", color=MUTED).pack(side="left")
        button(footer, "Quit Quack", self.master.destroy, "danger", symbol="\ue7e8").pack(side="right")

    def mark_dirty(self, *_):
        self.dirty = True

    def apply_walking(self):
        self.store.set_preference("walk", self.roam.get())
        self.changed()

    def save_settings(self):
        try:
            values = {kind: (on.get(), int(low.get()), int(high.get()))
                      for kind, (on, low, high) in self.options.items()}
            self.store.configure(self.task_alerts.get(), values, self.roam.get())
        except ValueError:
            messagebox.showerror("Check intervals", "Use 1–525600 whole minutes, with the smaller value first.",
                                 parent=self)
            return
        self.dirty = False
        self.changed()
        self.navigate("Today")
