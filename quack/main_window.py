import tkinter as tk
from datetime import date,datetime, timedelta
from tkinter import messagebox, ttk

LABELS = {"fact": "Random fact", "water": "Drink water", "screen": "Screen break"}
DATE_FORMAT = "%Y-%m-%d %H:%M"


def local_time(timestamp):
    return datetime.fromtimestamp(timestamp).strftime(DATE_FORMAT)


def table(parent, columns):
    frame = ttk.Frame(parent)
    frame.pack(fill="both", expand=True, pady=(0, 10))
    tree = ttk.Treeview(frame, columns=[name for name, _ in columns], show="headings", selectmode="browse")
    for name, width in columns:
        tree.heading(name, text=name)
        tree.column(name, width=width, minwidth=60, stretch=name == "Task")
    scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    tree.pack(fill="both", expand=True)
    return tree


class MainWindow(tk.Toplevel):
    MIN_SCALE = 1
    MAX_SCALE = 6
    def __init__(self, root, store, changed, acknowledged=lambda: None,
             snoozed=lambda: None, on_scale_change=lambda scale: None,
             current_scale=3):
        super().__init__(root)
        self.store = store
        self.changed = changed
        self.acknowledged = acknowledged  # called when a reminder is done 
        self.snoozed = snoozed  # called when a reminder is snoozed
        self.title("Quack")
        self.geometry("620x420")
        self.minsize(540, 365)
        self.size_slider = tk.Scale(
        self, from_=self.MIN_SCALE, to=self.MAX_SCALE,
        orient="horizontal", label="Duck size",
        command=lambda value: on_scale_change(int(value)),
        )
        self.size_slider.set(current_scale)
        self.size_slider.pack(fill="x", padx=10)
        
        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True, padx=12, pady=12)
        self.inbox, self.tasks_tab, self.items_tab, self.settings_tab = [
            ttk.Frame(self.tabs, padding=12) for _ in range(4)]
        for tab, name in zip((self.inbox, self.tasks_tab, self.items_tab, self.settings_tab),
                            ("Reminders", "Tasks", "Items", "Settings")):
            self.tabs.add(tab, text=name)
        self.pending = {}
        self.reminders = table(self.inbox, [("Reminder", 145), ("Due", 160)])
        self.reminders.bind("<<TreeviewSelect>>", lambda _: self.select_reminder())
        self.detail = ttk.Label(self.inbox, wraplength=480)
        self.detail.pack(anchor="w", pady=(0, 10))
        actions = ttk.Frame(self.inbox)
        actions.pack(fill="x")
        self.done = ttk.Button(actions, command=self.resolve)
        self.done.pack(side="left")
        self.snooze = ttk.Button(actions, text="Snooze 10 min", command=lambda: self.resolve(True))
        self.snooze.pack(side="left", padx=6)
        self.select_reminder()

        self.tasks_view = table(self.tasks_tab, [("Task", 230), ("Due (local)", 155), ("Lead (min)", 85)])
        actions = ttk.Frame(self.tasks_tab)
        actions.pack(fill="x")
        ttk.Button(actions, text="Add task", command=self.task_form).pack(side="left")
        self.edit = ttk.Button(actions, text="Edit", command=lambda: self.task_form(self.tasks_view.selection()[0]))
        self.edit.pack(side="left", padx=6)
        self.complete = ttk.Button(actions, text="Complete", command=self.finish_task)
        self.complete.pack(side="left")
        self.tasks_view.bind("<<TreeviewSelect>>", lambda _: self.task_selection())
        self.refresh_tasks()
        self.items_view = table(self.items_tab, [("Item", 140), ("Left", 70), ("Days left", 80), ("Runs out", 110)])
        actions = ttk.Frame(self.items_tab)
        actions.pack(fill="x")
        ttk.Button(actions, text="Add item", command=self.item_form).pack(side="left")
        self.edit_item = ttk.Button(actions, text="Edit",
                                    command=lambda: self.item_form(self.items_view.selection()[0]))
        self.edit_item.pack(side="left", padx=6)
        self.delete_item = ttk.Button(actions, text="Delete", command=self.remove_item)
        self.delete_item.pack(side="left")
        self.items_view.bind("<<TreeviewSelect>>", lambda _: self.item_selection())
        self.refresh_items()
        self.make_settings()
        ttk.Button(self, text="Quit Quack", command=root.destroy).pack(anchor="e", padx=12, pady=(0, 10))

    def open_inbox(self):
        self.deiconify()
        self.lift()
        self.tabs.select(self.inbox)

    def show_pending(self, items):
        pending = {key: (message, due) for key, message, due in items}
        if list(pending.items()) == list(self.pending.items()):
            return
        selected = self.reminders.selection()
        self.pending = pending
        self.reminders.delete(*self.reminders.get_children())
        for key, (message, due) in pending.items():
            label = message if due is not None else LABELS[key]
            self.reminders.insert("", "end", iid=key, values=(label, local_time(due) if due is not None else ""))
        if pending:
            self.reminders.selection_set(selected[0] if selected and selected[0] in pending else next(iter(pending)))
        self.select_reminder()

    def select_reminder(self):
        selected = self.reminders.selection()
        key = selected[0] if selected else None
        self.detail.configure(text=self.pending[key][0] if key else "You’re all caught up.")
        label = "Complete" if key and key.startswith("task-") else "Dismiss" if key == "fact" else "Done"
        self.done.configure(text=label, state="normal" if key else "disabled")
        self.snooze.configure(state="normal" if key and key != "fact" else "disabled")

    def resolve(self, snooze=False):
        self.store.resolve(self.reminders.selection()[0], snooze)
        self.refresh_tasks()
        self.refresh_items()
        self.changed()
        if snooze:
            self.snoozed()
        else:
            self.acknowledged()

    def refresh_tasks(self):
        self.tasks_view.delete(*self.tasks_view.get_children())
        self.tasks = {str(r["id"]): r for r in self.store.tasks()}
        for key, row in self.tasks.items():
            self.tasks_view.insert("", "end", iid=key, values=(row["title"], local_time(row["due"]), row["lead"]))
        self.task_selection()

    def task_selection(self):
        state = "normal" if self.tasks_view.selection() else "disabled"
        self.edit.configure(state=state)
        self.complete.configure(state=state)

    def finish_task(self):
        self.store.resolve("task-" + self.tasks_view.selection()[0])
        self.refresh_tasks()
        self.changed()
        self.acknowledged()

    def task_form(self, key=None):
        row = self.tasks.get(key)
        dialog = tk.Toplevel(self)
        dialog.title("Edit task" if row else "Add task")
        dialog.transient(self)
        dialog.resizable(False, False)
        panel = ttk.Frame(dialog, padding=14)
        panel.pack()
        values = (row["title"], local_time(row["due"]), row["lead"]) if row else (
            "", (datetime.now() + timedelta(hours=1)).strftime(DATE_FORMAT), 10)
        fields = []
        for i, (label, value) in enumerate(zip(("Task", "Due locally (YYYY-MM-DD HH:MM)", "Remind me before (minutes)"), values)):
            ttk.Label(panel, text=label).grid(row=i, column=0, sticky="w", pady=5)
            entry = ttk.Entry(panel, width=32)
            entry.insert(0, value)
            entry.grid(row=i, column=1, padx=(10, 0))
            fields.append(entry)

        def save():
            try:
                due = datetime.strptime(fields[1].get(), DATE_FORMAT).timestamp()
                self.store.save_task(fields[0].get(), due, int(fields[2].get()), key)
            except (ValueError, OverflowError, OSError):
                messagebox.showerror("Check task", "Enter a title, a valid local date and time, and 0–525600 minutes of lead time.", parent=dialog)
                return
            dialog.destroy()
            self.refresh_tasks()
            self.changed()

        ttk.Button(panel, text="Save task", command=save).grid(row=3, column=1, sticky="e", pady=(10, 0))
        dialog.bind("<Return>", lambda _: save())
        dialog.bind("<Escape>", lambda _: dialog.destroy())
        dialog.grab_set()
        fields[0].focus_set()

    def make_settings(self):
        tab = self.settings_tab
        ttk.Label(tab, text="Reminder intervals (minutes)").grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 12))
        self.options = {}
        for i, row in enumerate(self.store.settings(), 1):
            kind = row["kind"]
            enabled = tk.BooleanVar(self, value=row["enabled"])
            label = "Screen break (time with Quack open)" if kind == "screen" else LABELS[kind]
            ttk.Checkbutton(tab, text=label, variable=enabled).grid(row=i, column=0, sticky="w", pady=5)
            low = tk.StringVar(self, value=row["low"])
            ttk.Entry(tab, width=7, textvariable=low).grid(row=i, column=1, padx=4)
            high = low
            if kind == "fact":
                ttk.Label(tab, text="to").grid(row=i, column=2)
                high = tk.StringVar(self, value=row["high"])
                ttk.Entry(tab, width=7, textvariable=high).grid(row=i, column=3, padx=4)
            self.options[kind] = enabled, low, high
        self.task_alerts = tk.BooleanVar(self, value=self.store.tasks_enabled())
        ttk.Checkbutton(tab, text="Upcoming task reminders", variable=self.task_alerts).grid(row=4, column=0, sticky="w", pady=5)
        ttk.Button(tab, text="Save settings", command=self.save_settings).grid(row=5, column=0, sticky="w", pady=10)
        self.status = ttk.Label(tab)
        self.status.grid(row=6, column=0, sticky="w", columnspan=4)

    def save_settings(self):
        try:
            values = {k: (e.get(), int(lo.get()), int(hi.get())) for k, (e, lo, hi) in self.options.items()}
            self.store.configure(self.task_alerts.get(), values)
        except ValueError:
            self.status.configure(text="Use whole minutes from 1 to 525600, with the smaller value first.")
            return
        self.changed()
        self.status.configure(text="Settings saved.")

    def refresh_items(self):
        self.items_view.delete(*self.items_view.get_children())
        self.item_rows = {str(r["id"]): r for r in self.store.items()}
        for key, r in self.item_rows.items():
            days = self.store.days_left(r["id"])
            runs_out = (date.today() + timedelta(days=days)).isoformat()
            self.items_view.insert("", "end", iid=key,
                                values=(r["name"], f"{r['amount']:g}", days, runs_out))
        self.item_selection()

    def item_selection(self):
        state = "normal" if self.items_view.selection() else "disabled"
        self.edit_item.configure(state=state)
        self.delete_item.configure(state=state)

    def remove_item(self):
        key = self.items_view.selection()[0]
        if messagebox.askyesno("Delete item", "Delete this item?", parent=self):
            self.store.delete_item(int(key))
            self.refresh_items()
            self.changed()

    def item_form(self, key=None):
        row = self.item_rows.get(key)
        dialog = tk.Toplevel(self)
        dialog.title("Edit item" if row else "Add item")
        dialog.transient(self)
        dialog.resizable(False, False)
        panel = ttk.Frame(dialog, padding=14)
        panel.pack()
        values = (row["name"], f"{row['amount']:g}", f"{row['dose']:g}", f"{row['per_day']:g}") \
            if row else ("", "30", "1", "1")
        labels = ("Name", "Amount in stock", "Amount per intake", "Intakes per day (0.5 = every other day)")
        fields = []
        for i, (label, value) in enumerate(zip(labels, values)):
            ttk.Label(panel, text=label).grid(row=i, column=0, sticky="w", pady=5)
            entry = ttk.Entry(panel, width=24)
            entry.insert(0, value)
            entry.grid(row=i, column=1, padx=(10, 0))
            fields.append(entry)

        def save():
            try:
                name = fields[0].get()
                amount, dose, per_day = (float(f.get()) for f in fields[1:])
                if row:
                    self.store.update_item(int(key), name, amount, dose, per_day)
                else:
                    self.store.save_item(name, amount, dose, per_day)
            except ValueError:
                messagebox.showerror("Check item", "Enter a name and positive numbers for dose and intakes per day.", parent=dialog)
                return
            dialog.destroy()
            self.refresh_items()
            self.changed()

        ttk.Button(panel, text="Save item", command=save).grid(row=4, column=1, sticky="e", pady=(10, 0))
        dialog.bind("<Return>", lambda _: save())
        dialog.bind("<Escape>", lambda _: dialog.destroy())
        dialog.grab_set()
        fields[0].focus_set()
