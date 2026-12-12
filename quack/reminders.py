"""Persistent reminders. All times are Unix timestamps, intervals are in minutes."""
import random
import sqlite3
import time
from datetime import datetime, timedelta

FACTS = (
    "An octopus has three hearts.",
    "Light from the Sun takes about eight minutes to reach Earth.",
    "A group of stars that forms a familiar pattern is called an asterism.",
    "A day on Venus lasts longer than its year when measured by one full rotation.",
    "The smallest bones in the human body are in the middle ear.",
    "Butterflies have taste receptors on their feet.",
)
MESSAGES = {"water": "Time for a drink of water.", "screen": "Take a break from your screen."}
DEFAULTS = {"water": (60, 60), "screen": (30, 30), "fact": (45, 90)}
REPEATS = {"Once": 0, "Daily": 1, "Weekly": 7}


class ReminderStore:
    def __init__(self, path, clock=time.time):
        self.clock = clock
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY, title TEXT NOT NULL, due REAL NOT NULL,
                lead INTEGER NOT NULL, remind_at REAL NOT NULL, done INTEGER DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS recurring (
                kind TEXT PRIMARY KEY, enabled INTEGER, low INTEGER, high INTEGER,
                next_at REAL, state TEXT DEFAULT 'waiting', message TEXT
            );
            CREATE TABLE IF NOT EXISTS seen_facts (fact TEXT PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS preferences (name TEXT PRIMARY KEY, enabled INTEGER);
            INSERT OR IGNORE INTO preferences VALUES ('task', 1);
        """)
        with self.db:
            if "repeat_days" not in {row["name"] for row in self.db.execute("PRAGMA table_info(tasks)")}:
                self.db.execute("ALTER TABLE tasks ADD COLUMN repeat_days INTEGER NOT NULL DEFAULT 0")
            for kind, (low, high) in DEFAULTS.items():
                self.db.execute("INSERT OR IGNORE INTO recurring(kind,enabled,low,high) VALUES (?,1,?,?)",
                                (kind, low, high))
            for row in self.settings():
                if row["state"] == "waiting":
                    self._restart_timer(row["kind"], row["low"], row["high"])

    def close(self):
        self.db.close()

    def settings(self):
        return list(self.db.execute("SELECT * FROM recurring ORDER BY rowid"))

    def tasks_enabled(self):
        return bool(self.preference("task"))

    def preference(self, name, default=1):
        row = self.db.execute("SELECT enabled FROM preferences WHERE name=?", (name,)).fetchone()
        return row[0] if row else default

    def set_preference(self, name, value):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO preferences VALUES (?,?)", (name, value))

    def start_focus(self, minutes):
        if not 1 <= minutes <= 180:
            raise ValueError("Choose a focus session of 1–180 minutes.")
        self.set_preference("focus_until", int(self.clock()) + minutes * 60)

    def focus_until(self):
        return self.preference("focus_until", 0)

    def _restart_timer(self, kind, low, high):
        when = self.clock() + 60 * random.randint(low, high)
        self.db.execute("UPDATE recurring SET next_at=?,state='waiting',message=NULL WHERE kind=?", (when, kind))

    def configure(self, tasks_enabled, values, walk=None):
        with self.db:
            self.db.execute("UPDATE preferences SET enabled=? WHERE name='task'", (tasks_enabled,))
            if walk is not None:
                self.db.execute("INSERT OR REPLACE INTO preferences VALUES ('walk', ?)", (walk,))
            for row in self.settings():
                kind = row["kind"]
                enabled, low, high = values[kind]
                if not 1 <= low <= high <= 525600:
                    raise ValueError("Intervals must be 1–525600 minutes, with minimum first.")
                if (enabled, low, high) == (row["enabled"], row["low"], row["high"]):
                    continue
                self.db.execute("UPDATE recurring SET enabled=?,low=?,high=? WHERE kind=?", (enabled, low, high, kind))
                if not enabled or not row["enabled"] or row["state"] == "waiting":
                    self._restart_timer(kind, low, high)

    def save_task(self, title, due, lead, task_id=None, repeat_days=0):
        title = title.strip()
        if not title or not 0 <= lead <= 525600:
            raise ValueError("Enter a title and a lead time of 0–525600 minutes.")
        if repeat_days not in REPEATS.values() or (repeat_days and lead >= repeat_days * 1440):
            raise ValueError("The reminder must be closer to the due time than the repeat interval.")
        with self.db:
            if task_id is None:
                return self.db.execute("INSERT INTO tasks(title,due,lead,remind_at,repeat_days) VALUES (?,?,?,?,?)",
                                       (title, due, lead, due - lead * 60, repeat_days)).lastrowid
            self.db.execute("""UPDATE tasks SET title=?,remind_at=CASE WHEN due=? AND lead=? THEN remind_at
                               ELSE ? END,due=?,lead=?,repeat_days=? WHERE id=? AND done=0""",
                            (title, due, lead, due - lead * 60, due, lead, repeat_days, task_id))
            return task_id

    def tasks(self, completed=False):
        return list(self.db.execute("SELECT * FROM tasks WHERE done=? ORDER BY due,id", (completed,)))

    def reopen(self, task_id):
        with self.db:
            self.db.execute("UPDATE tasks SET done=0,remind_at=due-lead*60 WHERE id=? AND done=1", (task_id,))

    def delete_task(self, task_id):
        with self.db:
            self.db.execute("DELETE FROM tasks WHERE id=?", (task_id,))

    def _next_fact(self):
        seen = {row[0] for row in self.db.execute("SELECT fact FROM seen_facts")}
        choices = [f for f in FACTS if f not in seen]
        if not choices:
            self.db.execute("DELETE FROM seen_facts")
            choices = list(FACTS)
        fact = random.choice(choices)
        self.db.execute("INSERT INTO seen_facts VALUES (?)", (fact,))
        return fact

    def pending(self):
        now = self.clock()
        with self.db:
            for row in self.db.execute("SELECT * FROM recurring WHERE enabled AND state!='pending' AND next_at<=?", (now,)).fetchall():
                kind = row["kind"]
                message = self._next_fact() if kind == "fact" else MESSAGES[kind]
                self.db.execute("UPDATE recurring SET state='pending',message=? WHERE kind=?", (message, kind))
        result = []
        end = self.focus_until()
        if end and now >= end:
            result.append(("focus", "Focus complete. Time for a breather.", None))
        if self.tasks_enabled():
            result.extend((f"task-{r['id']}", r["title"], r["due"]) for r in self.db.execute(
                "SELECT * FROM tasks WHERE done=0 AND remind_at<=? ORDER BY due,id", (now,)))
        result.extend((r["kind"], r["message"], None) for r in self.db.execute(
            "SELECT * FROM recurring WHERE enabled AND state='pending' ORDER BY next_at,kind"))
        return result

    def resolve(self, key, snooze=False, minutes=10):
        if snooze and (minutes not in (5, 10, 30, 60) or key in ("fact", "focus")):
            raise ValueError("Choose 5, 10, 30 or 60 minutes for a task, water or screen reminder.")
        when = self.clock() + minutes * 60
        if key == "focus":
            self.set_preference("focus_until", 0)
            return
        with self.db:
            if key.startswith("task-"):
                task_id = int(key[5:])
                if snooze:
                    self.db.execute("UPDATE tasks SET remind_at=? WHERE id=? AND done=0", (when, task_id))
                else:
                    self._complete_task(task_id)
            elif snooze:
                self.db.execute("UPDATE recurring SET state='snoozed',next_at=? WHERE kind=?", (when, key))
            else:
                row = self.db.execute("SELECT low,high FROM recurring WHERE kind=?", (key,)).fetchone()
                self._restart_timer(key, *row)

    def _complete_task(self, task_id):
        task = self.db.execute("SELECT * FROM tasks WHERE id=? AND done=0", (task_id,)).fetchone()
        if not task:
            return
        days = task["repeat_days"]
        if not days:
            self.db.execute("UPDATE tasks SET done=1 WHERE id=?", (task_id,))
            return
        # Advance in local calendar days so a change of UTC offset keeps the chosen hour.
        due = datetime.fromtimestamp(task["due"])
        now = datetime.fromtimestamp(self.clock())
        periods = max(1, (now - due).days // days + 1)
        next_due = (due + timedelta(days=periods * days)).timestamp()
        self.db.execute("UPDATE tasks SET due=?,remind_at=? WHERE id=?",
                        (next_due, next_due - task["lead"] * 60, task_id))
