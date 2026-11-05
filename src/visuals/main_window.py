import tkinter as tk
from tkinter import ttk

DEFAULT_CORNER_DWELL_MS = 30_000


def parse_corner_dwell_time(minutes_text, seconds_text):
    """Convert validated minutes and seconds fields into milliseconds."""
    try:
        minutes = int(str(minutes_text).strip())
        seconds = int(str(seconds_text).strip())
    except (TypeError, ValueError) as error:
        raise ValueError("Minutes and seconds must be whole numbers") from error

    if minutes < 0:
        raise ValueError("Minutes cannot be negative")
    if seconds < 0 or seconds > 59:
        raise ValueError("Seconds must be between 0 and 59")

    duration_ms = (minutes * 60 + seconds) * 1000
    if duration_ms <= 0:
        raise ValueError("Corner dwell time must be at least one second")
    return duration_ms


class MainWindow(tk.Toplevel):
    """The duck's notifications, tasks, and timer dashboard."""

    COLORS = {
        "background": "#f4f6fb",
        "surface": "#ffffff",
        "text": "#202637",
        "muted": "#737b8c",
        "accent": "#5967e8",
        "accent_dark": "#4653c9",
        "accent_light": "#e8eaff",
        "border": "#e3e6ef",
        "success": "#238a62",
        "error": "#b23a48",
    }

    def __init__(
        self,
        root,
        on_notification=None,
        corner_dwell_ms=DEFAULT_CORNER_DWELL_MS,
        on_dwell_time_changed=None,
        movement_enabled=True,
        on_movement_enabled_changed=None,
        drag_enabled=False,
        on_drag_enabled_changed=None,
    ):
        """Create the dashboard and initialize its callbacks and UI state."""
        super().__init__(root)
        self.on_notification = on_notification
        self.corner_dwell_ms = corner_dwell_ms
        self.on_dwell_time_changed = on_dwell_time_changed
        self.movement_enabled = movement_enabled
        self.on_movement_enabled_changed = on_movement_enabled_changed
        self.drag_enabled = drag_enabled
        self.on_drag_enabled_changed = on_drag_enabled_changed
        self.title("Quack")
        self.configure(bg=self.COLORS["background"])
        self.minsize(760, 520)

        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()
        self.geometry(f"{screen_width}x{screen_height}")

        self.todos = []
        self.notifications = []
        self.timer_seconds = 0
        self.timer_job = None
        self.timer_running = False
        self.timer_mode = "Timer"

        self._configure_styles()
        self._build_header()
        self._build_tabs()
        self._add_notification(
            "Welcome to Quack",
            "Your tasks, timers, and time outs will appear here.",
        )
        self.after_idle(self._maximize)

    def _configure_styles(self):
        """Configure the ttk styles used throughout the dashboard."""
        style = ttk.Style(self)
        style.configure(
            "App.TNotebook",
            background=self.COLORS["background"],
            borderwidth=0,
        )
        style.configure(
            "App.TNotebook.Tab",
            background=self.COLORS["background"],
            foreground=self.COLORS["muted"],
            padding=(18, 10),
        )
        style.map(
            "App.TNotebook.Tab",
            background=[("selected", self.COLORS["surface"])],
            foreground=[("selected", self.COLORS["accent"])],
        )
        style.configure(
            "Accent.TButton",
            background=self.COLORS["accent"],
            foreground="white",
            padding=(12, 8),
        )
        style.map(
            "Accent.TButton",
            background=[("active", self.COLORS["accent_dark"])],
        )
        style.configure(
            "Secondary.TButton",
            background=self.COLORS["accent_light"],
            foreground=self.COLORS["accent_dark"],
            padding=(10, 7),
        )
        style.configure(
            "App.TEntry",
            fieldbackground=self.COLORS["surface"],
            padding=8,
        )

    def _build_header(self):
        """Build the dashboard heading and notification count badge."""
        header = tk.Frame(self, bg=self.COLORS["background"])
        header.pack(fill="x", padx=32, pady=(28, 16))

        title_frame = tk.Frame(header, bg=self.COLORS["background"])
        title_frame.pack(side="left")
        tk.Label(
            title_frame,
            text="Quack",
            font=("TkDefaultFont", 24, "bold"),
            fg=self.COLORS["text"],
            bg=self.COLORS["background"],
        ).pack(anchor="w")
        tk.Label(
            title_frame,
            text="A quiet place for everything you want to remember",
            font=("TkDefaultFont", 10),
            fg=self.COLORS["muted"],
            bg=self.COLORS["background"],
        ).pack(anchor="w", pady=(3, 0))

        self.notification_badge = tk.Label(
            header,
            text="0 notifications",
            font=("TkDefaultFont", 10, "bold"),
            fg=self.COLORS["accent_dark"],
            bg=self.COLORS["accent_light"],
            padx=14,
            pady=8,
        )
        self.notification_badge.pack(side="right", anchor="n")

    def _build_tabs(self):
        """Create the notebook and populate all dashboard tabs."""
        self.tabs = ttk.Notebook(self, style="App.TNotebook")
        self.tabs.pack(fill="both", expand=True, padx=24, pady=(0, 24))

        self.notifications_tab = tk.Frame(
            self.tabs, bg=self.COLORS["surface"]
        )
        self.todos_tab = tk.Frame(self.tabs, bg=self.COLORS["surface"])
        self.timers_tab = tk.Frame(self.tabs, bg=self.COLORS["surface"])
        self.settings_tab = tk.Frame(self.tabs, bg=self.COLORS["surface"])

        self.tabs.add(self.notifications_tab, text="Notifications")
        self.tabs.add(self.todos_tab, text="To-do list")
        self.tabs.add(self.timers_tab, text="Timers & time outs")
        self.tabs.add(self.settings_tab, text="Settings")

        self._build_notifications_tab()
        self._build_todos_tab()
        self._build_timers_tab()
        self._build_settings_tab()

    def _section_heading(self, parent, title, subtitle):
        """Add a consistently styled title and subtitle to a tab section."""
        heading = tk.Frame(parent, bg=self.COLORS["surface"])
        heading.pack(fill="x", padx=28, pady=(26, 16))
        tk.Label(
            heading,
            text=title,
            font=("TkDefaultFont", 18, "bold"),
            fg=self.COLORS["text"],
            bg=self.COLORS["surface"],
        ).pack(anchor="w")
        tk.Label(
            heading,
            text=subtitle,
            font=("TkDefaultFont", 10),
            fg=self.COLORS["muted"],
            bg=self.COLORS["surface"],
        ).pack(anchor="w", pady=(4, 0))

    def _build_notifications_tab(self):
        """Build the notification list and its clear control."""
        self._section_heading(
            self.notifications_tab,
            "Notifications",
            "Small reminders from your tasks and timers.",
        )

        toolbar = tk.Frame(self.notifications_tab, bg=self.COLORS["surface"])
        toolbar.pack(fill="x", padx=28, pady=(0, 12))
        ttk.Button(
            toolbar,
            text="Clear all",
            style="Secondary.TButton",
            command=self._clear_notifications,
        ).pack(side="right")

        self.notification_list = tk.Frame(
            self.notifications_tab, bg=self.COLORS["surface"]
        )
        self.notification_list.pack(fill="both", expand=True, padx=28, pady=(0, 24))

    def _build_todos_tab(self):
        """Build the task entry, count, and task-list container."""
        self._section_heading(
            self.todos_tab,
            "To-do list",
            "Keep the next useful thing close at hand.",
        )

        add_bar = tk.Frame(self.todos_tab, bg=self.COLORS["surface"])
        add_bar.pack(fill="x", padx=28, pady=(0, 16))
        self.todo_entry = ttk.Entry(add_bar, style="App.TEntry")
        self.todo_entry.pack(side="left", fill="x", expand=True)
        self.todo_entry.insert(0, "Add a task...")
        self.todo_entry.bind("<FocusIn>", self._clear_todo_placeholder)
        self.todo_entry.bind("<Return>", lambda _event: self._add_todo())
        ttk.Button(
            add_bar,
            text="Add task",
            style="Accent.TButton",
            command=self._add_todo,
        ).pack(side="left", padx=(10, 0))

        self.todo_count = tk.Label(
            self.todos_tab,
            text="0 tasks",
            font=("TkDefaultFont", 10, "bold"),
            fg=self.COLORS["muted"],
            bg=self.COLORS["surface"],
        )
        self.todo_count.pack(anchor="w", padx=28, pady=(0, 8))

        self.todo_list = tk.Frame(self.todos_tab, bg=self.COLORS["surface"])
        self.todo_list.pack(fill="both", expand=True, padx=28, pady=(0, 24))
        self._render_todos()

    def _build_timers_tab(self):
        """Build focus-timer and time-out controls."""
        self._section_heading(
            self.timers_tab,
            "Timers & time outs",
            "Focus for a while, then give yourself permission to pause.",
        )

        content = tk.Frame(self.timers_tab, bg=self.COLORS["surface"])
        content.pack(fill="both", expand=True, padx=28, pady=(0, 24))
        content.columnconfigure(0, weight=3)
        content.columnconfigure(1, weight=2)
        content.rowconfigure(0, weight=1)

        timer_card = self._card(content)
        timer_card.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        timeout_card = self._card(content)
        timeout_card.grid(row=0, column=1, sticky="nsew", padx=(10, 0))

        tk.Label(
            timer_card,
            text="Focus timer",
            font=("TkDefaultFont", 15, "bold"),
            fg=self.COLORS["text"],
            bg=self.COLORS["surface"],
        ).pack(anchor="w", padx=24, pady=(22, 4))
        tk.Label(
            timer_card,
            text="A simple countdown for focused work.",
            fg=self.COLORS["muted"],
            bg=self.COLORS["surface"],
        ).pack(anchor="w", padx=24)

        self.timer_display = tk.Label(
            timer_card,
            text="00:00",
            font=("TkDefaultFont", 42, "bold"),
            fg=self.COLORS["accent"],
            bg=self.COLORS["surface"],
        )
        self.timer_display.pack(pady=(28, 4))
        self.timer_status = tk.Label(
            timer_card,
            text="Ready",
            fg=self.COLORS["muted"],
            bg=self.COLORS["surface"],
        )
        self.timer_status.pack()

        duration_row = tk.Frame(timer_card, bg=self.COLORS["surface"])
        duration_row.pack(pady=(24, 12))
        tk.Label(
            duration_row,
            text="Minutes",
            fg=self.COLORS["muted"],
            bg=self.COLORS["surface"],
        ).pack(side="left", padx=(0, 8))
        self.duration_entry = ttk.Entry(
            duration_row, width=7, style="App.TEntry"
        )
        self.duration_entry.insert(0, "25")
        self.duration_entry.pack(side="left")
        ttk.Button(
            duration_row,
            text="Set",
            style="Secondary.TButton",
            command=self._set_custom_timer,
        ).pack(side="left", padx=(8, 0))

        presets = tk.Frame(timer_card, bg=self.COLORS["surface"])
        presets.pack()
        for minutes in (5, 15, 25):
            ttk.Button(
                presets,
                text=f"{minutes} min",
                style="Secondary.TButton",
                command=lambda value=minutes: self._set_timer(value, "Timer"),
            ).pack(side="left", padx=3)

        controls = tk.Frame(timer_card, bg=self.COLORS["surface"])
        controls.pack(pady=(22, 24))
        ttk.Button(
            controls,
            text="Start",
            style="Accent.TButton",
            command=self._start_timer,
        ).pack(side="left", padx=3)
        ttk.Button(
            controls,
            text="Pause",
            style="Secondary.TButton",
            command=self._pause_timer,
        ).pack(side="left", padx=3)
        ttk.Button(
            controls,
            text="Reset",
            style="Secondary.TButton",
            command=self._reset_timer,
        ).pack(side="left", padx=3)

        tk.Label(
            timeout_card,
            text="Time out",
            font=("TkDefaultFont", 15, "bold"),
            fg=self.COLORS["text"],
            bg=self.COLORS["surface"],
        ).pack(anchor="w", padx=24, pady=(22, 4))
        tk.Label(
            timeout_card,
            text="Take a short break and come back refreshed.",
            wraplength=220,
            justify="left",
            fg=self.COLORS["muted"],
            bg=self.COLORS["surface"],
        ).pack(anchor="w", padx=24, pady=(0, 22))
        for minutes in (5, 10):
            ttk.Button(
                timeout_card,
                text=f"Start {minutes}-minute time out",
                style="Secondary.TButton",
                command=lambda value=minutes: self._set_and_start_timeout(value),
            ).pack(fill="x", padx=24, pady=5)

    def _build_settings_tab(self):
        """Build movement timing, automation, and drag settings controls."""
        self._section_heading(
            self.settings_tab,
            "Settings",
            "Adjust how Quack behaves while it waits for you.",
        )

        movement_card = self._card(self.settings_tab)
        movement_card.pack(fill="x", padx=28, pady=(0, 16))

        tk.Label(
            movement_card,
            text="Duck movement",
            font=("TkDefaultFont", 15, "bold"),
            fg=self.COLORS["text"],
            bg=self.COLORS["surface"],
        ).pack(anchor="w", padx=24, pady=(22, 4))
        tk.Label(
            movement_card,
            text="Choose how long the duck waits at each screen corner.",
            fg=self.COLORS["muted"],
            bg=self.COLORS["surface"],
        ).pack(anchor="w", padx=24)

        duration_row = tk.Frame(movement_card, bg=self.COLORS["surface"])
        duration_row.pack(anchor="w", padx=24, pady=(22, 8))
        tk.Label(
            duration_row,
            text="Minutes",
            fg=self.COLORS["muted"],
            bg=self.COLORS["surface"],
        ).pack(side="left", padx=(0, 8))
        self.dwell_minutes_entry = ttk.Entry(
            duration_row, width=7, style="App.TEntry"
        )
        self.dwell_minutes_entry.pack(side="left", padx=(0, 18))
        tk.Label(
            duration_row,
            text="Seconds",
            fg=self.COLORS["muted"],
            bg=self.COLORS["surface"],
        ).pack(side="left", padx=(0, 8))
        self.dwell_seconds_entry = ttk.Entry(
            duration_row, width=7, style="App.TEntry"
        )
        self.dwell_seconds_entry.pack(side="left")

        dwell_minutes, dwell_seconds = divmod(self.corner_dwell_ms // 1000, 60)
        self.dwell_minutes_entry.insert(0, str(dwell_minutes))
        self.dwell_seconds_entry.insert(0, str(dwell_seconds))

        controls = tk.Frame(movement_card, bg=self.COLORS["surface"])
        controls.pack(anchor="w", padx=24, pady=(0, 22))
        ttk.Button(
            controls,
            text="Apply",
            style="Accent.TButton",
            command=self._apply_dwell_time,
        ).pack(side="left")
        self.dwell_status = tk.Label(
            controls,
            text="Current setting loaded",
            fg=self.COLORS["muted"],
            bg=self.COLORS["surface"],
        )
        self.dwell_status.pack(side="left", padx=(14, 0))

        options = tk.Frame(movement_card, bg=self.COLORS["surface"])
        options.pack(fill="x", padx=24, pady=(0, 22))
        self.movement_enabled_var = tk.BooleanVar(value=self.movement_enabled)
        self.drag_enabled_var = tk.BooleanVar(value=self.drag_enabled)
        ttk.Checkbutton(
            options,
            text="Move between screen corners automatically",
            variable=self.movement_enabled_var,
            command=self._toggle_movement_enabled,
        ).pack(anchor="w", pady=(0, 8))
        ttk.Checkbutton(
            options,
            text="Allow left-button drag to reposition the duck",
            variable=self.drag_enabled_var,
            command=self._toggle_drag_enabled,
        ).pack(anchor="w")
        self.movement_option_status = tk.Label(
            options,
            text="Automatic movement is enabled"
            if self.movement_enabled
            else "Automatic movement is disabled",
            fg=self.COLORS["muted"],
            bg=self.COLORS["surface"],
        )
        self.movement_option_status.pack(anchor="w", pady=(10, 0))

    def _apply_dwell_time(self):
        """Validate, save, and publish the configured corner dwell duration."""
        try:
            duration_ms = parse_corner_dwell_time(
                self.dwell_minutes_entry.get(),
                self.dwell_seconds_entry.get(),
            )
        except ValueError as error:
            self.dwell_status.config(
                text=str(error),
                fg=self.COLORS["error"],
            )
            return False

        self.corner_dwell_ms = duration_ms
        if self.on_dwell_time_changed is not None:
            self.on_dwell_time_changed(duration_ms)

        minutes, seconds = divmod(duration_ms // 1000, 60)
        self.dwell_status.config(
            text=f"Saved: {minutes}m {seconds:02d}s",
            fg=self.COLORS["success"],
        )
        return True

    def _toggle_movement_enabled(self):
        """Publish the automatic-movement setting and update its status text."""
        self.movement_enabled = self.movement_enabled_var.get()
        if self.on_movement_enabled_changed is not None:
            self.on_movement_enabled_changed(self.movement_enabled)
        state = "enabled" if self.movement_enabled else "disabled"
        self.movement_option_status.config(
            text=f"Automatic movement is {state}",
            fg=self.COLORS["success"]
            if self.movement_enabled
            else self.COLORS["muted"],
        )

    def _toggle_drag_enabled(self):
        """Publish the drag setting and update its status text."""
        self.drag_enabled = self.drag_enabled_var.get()
        if self.on_drag_enabled_changed is not None:
            self.on_drag_enabled_changed(self.drag_enabled)
        state = "enabled" if self.drag_enabled else "disabled"
        self.movement_option_status.config(
            text=f"Drag repositioning is {state}",
            fg=self.COLORS["success"]
            if self.drag_enabled
            else self.COLORS["muted"],
        )

    def _card(self, parent):
        """Create a bordered surface frame for dashboard content."""
        return tk.Frame(
            parent,
            bg=self.COLORS["surface"],
            highlightbackground=self.COLORS["border"],
            highlightthickness=1,
        )

    def _clear_todo_placeholder(self, _event=None):
        """Remove the task-entry placeholder when it is currently displayed."""
        if self.todo_entry.get() == "Add a task...":
            self.todo_entry.delete(0, "end")

    def _add_todo(self):
        """Store a non-empty task, refresh the list, and add a notification."""
        self._clear_todo_placeholder()
        task = self.todo_entry.get().strip()
        if not task:
            return
        self.todos.append({"text": task, "done": False})
        self.todo_entry.delete(0, "end")
        self._render_todos()
        self._add_notification("Task added", task)

    def _render_todos(self):
        """Redraw the task list and its completed-task summary."""
        for child in self.todo_list.winfo_children():
            child.destroy()

        completed = sum(todo["done"] for todo in self.todos)
        self.todo_count.config(
            text=f"{len(self.todos)} tasks · {completed} completed"
        )
        if not self.todos:
            tk.Label(
                self.todo_list,
                text="No tasks yet. Add something small to get started.",
                fg=self.COLORS["muted"],
                bg=self.COLORS["surface"],
            ).pack(anchor="w", pady=18)
            return

        for index, todo in enumerate(self.todos):
            row = tk.Frame(
                self.todo_list,
                bg=self.COLORS["surface"],
                highlightbackground=self.COLORS["border"],
                highlightthickness=1,
            )
            row.pack(fill="x", pady=4)
            completed_var = tk.BooleanVar(value=todo["done"])
            ttk.Checkbutton(
                row,
                text=todo["text"],
                variable=completed_var,
                command=lambda i=index, var=completed_var: self._toggle_todo(i, var),
            ).pack(side="left", padx=12, pady=10)
            ttk.Button(
                row,
                text="Remove",
                style="Secondary.TButton",
                command=lambda i=index: self._remove_todo(i),
            ).pack(side="right", padx=8, pady=5)

    def _toggle_todo(self, index, completed_var):
        """Update one task's completion state and notify when it is completed."""
        self.todos[index]["done"] = completed_var.get()
        task = self.todos[index]["text"]
        self._render_todos()
        if completed_var.get():
            self._add_notification("Task completed", task)

    def _remove_todo(self, index):
        """Remove the task at the requested index and refresh the list."""
        self.todos.pop(index)
        self._render_todos()

    def _set_custom_timer(self):
        """Validate the custom minute field and set a focus timer."""
        try:
            minutes = int(self.duration_entry.get())
        except ValueError:
            self.timer_status.config(text="Enter a whole number of minutes")
            return
        if minutes <= 0:
            self.timer_status.config(text="Duration must be greater than zero")
            return
        self._set_timer(minutes, "Timer")

    def _set_timer(self, minutes, mode):
        """Reset the countdown to a duration and label it with its mode."""
        self._stop_timer_job()
        self.timer_mode = mode
        self.timer_seconds = minutes * 60
        self.timer_running = False
        self._update_timer_display()
        self.timer_status.config(text=f"{mode} ready")

    def _set_and_start_timeout(self, minutes):
        """Configure and start a time-out countdown."""
        self._set_timer(minutes, "Time out")
        self._start_timer()

    def _start_timer(self):
        """Start the active countdown when it has a positive duration."""
        if self.timer_seconds <= 0:
            self._set_custom_timer()
        if self.timer_seconds <= 0:
            return
        self._stop_timer_job()
        self.timer_running = True
        self.timer_status.config(text=f"{self.timer_mode} in progress")
        self.timer_job = self.after(1000, self._tick_timer)

    def _pause_timer(self):
        """Pause an active countdown and cancel its next scheduled tick."""
        if not self.timer_running:
            return
        self.timer_running = False
        self._stop_timer_job()
        self.timer_status.config(text="Paused")

    def _reset_timer(self):
        """Stop the countdown and return the timer display to zero."""
        self._stop_timer_job()
        self.timer_running = False
        self.timer_seconds = 0
        self._update_timer_display()
        self.timer_status.config(text="Ready")

    def _tick_timer(self):
        """Advance the countdown by one second and notify when it completes."""
        self.timer_job = None
        if not self.timer_running:
            return
        self.timer_seconds -= 1
        self._update_timer_display()
        if self.timer_seconds <= 0:
            self.timer_running = False
            self.timer_status.config(text=f"{self.timer_mode} complete")
            self._add_notification(
                f"{self.timer_mode} complete",
                "Your countdown has finished.",
            )
            self.bell()
            return
        self.timer_job = self.after(1000, self._tick_timer)

    def _update_timer_display(self):
        """Render the current countdown value in minutes and seconds."""
        minutes, seconds = divmod(max(0, self.timer_seconds), 60)
        self.timer_display.config(text=f"{minutes:02d}:{seconds:02d}")

    def _stop_timer_job(self):
        """Cancel the pending timer callback, if any."""
        if self.timer_job is not None:
            self.after_cancel(self.timer_job)
            self.timer_job = None

    def _add_notification(self, title, detail):
        """Prepend a notification, redraw its list, and notify the duck callback."""
        self.notifications.insert(0, (title, detail))
        if hasattr(self, "notification_list"):
            self._render_notifications()
        if (on_notification := getattr(self, "on_notification", None)) is not None:
            on_notification(title, detail)

    def _render_notifications(self):
        """Redraw notification cards and update the count badge."""
        for child in self.notification_list.winfo_children():
            child.destroy()
        self.notification_badge.config(
            text=f"{len(self.notifications)} notifications"
        )
        for title, detail in self.notifications:
            card = self._card(self.notification_list)
            card.pack(fill="x", pady=5)
            text_frame = tk.Frame(card, bg=self.COLORS["surface"])
            text_frame.pack(side="left", fill="x", expand=True, padx=16, pady=12)
            tk.Label(
                text_frame,
                text=title,
                font=("TkDefaultFont", 10, "bold"),
                fg=self.COLORS["text"],
                bg=self.COLORS["surface"],
            ).pack(anchor="w")
            tk.Label(
                text_frame,
                text=detail,
                fg=self.COLORS["muted"],
                bg=self.COLORS["surface"],
            ).pack(anchor="w", pady=(3, 0))

    def _clear_notifications(self):
        """Remove every notification and redraw the empty list."""
        self.notifications.clear()
        self._render_notifications()

    def _maximize(self):
        """Maximize after the window manager has created the window."""
        try:
            self.attributes("-zoomed", True)
        except tk.TclError:
            self.state("zoomed")
