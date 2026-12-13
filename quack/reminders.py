"""Persistent reminders. All times are Unix timestamps, intervals are in minutes."""
import random
import sqlite3
import time
import math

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
            CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY, name TEXT NOT NULL, amount REAL NOT NULL,
            dose REAL NOT NULL, per_day REAL NOT NULL, due REAL NOT NULL, remind_at REAL NOT NULL
);
        """)
        with self.db:
            for kind, (low, high) in DEFAULTS.items():
                self.db.execute("INSERT OR IGNORE INTO recurring(kind,enabled,low,high) VALUES (?,1,?,?)",
                                (kind, low, high))
            for row in self.settings():
                if row["state"] == "waiting":
                    self._restart_timer(row["kind"], row["low"], row["high"])

    def settings(self):
        return list(self.db.execute("SELECT * FROM recurring ORDER BY rowid"))

    def tasks_enabled(self):
        return bool(self.db.execute("SELECT enabled FROM preferences WHERE name='task'").fetchone()[0])

    def _restart_timer(self, kind, low, high):
        when = self.clock() + 60 * random.randint(low, high)
        self.db.execute("UPDATE recurring SET next_at=?,state='waiting',message=NULL WHERE kind=?", (when, kind))

    def save_item(self, name, amount, dose, per_day):
        name = name.strip()
        if not name or amount < 0 or dose <= 0 or per_day <= 0:
            raise ValueError("Enter a name, an amount, a dose and how many times per day.")
        due = self.clock() + 86400 / per_day
        with self.db:
            return self.db.execute(
                "INSERT INTO items(name,amount,dose,per_day,due,remind_at) VALUES (?,?,?,?,?,?)",
                (name, amount, dose, per_day, due, due)).lastrowid

    def items(self):
        return list(self.db.execute("SELECT * FROM items ORDER BY name"))

    def update_item(self, item_id, name, amount, dose, per_day):
        name = name.strip()
        if not name or amount < 0 or dose <= 0 or per_day <= 0:
            raise ValueError("Enter a name, an amount, a dose and how many times per day.")
        with self.db:
            self.db.execute("UPDATE items SET name=?,amount=?,dose=?,per_day=? WHERE id=?",
                            (name, amount, dose, per_day, item_id))

    def delete_item(self, item_id):
        with self.db:
            self.db.execute("DELETE FROM items WHERE id=?", (item_id,))
    
    def days_left(self, item_id):
        r = self.db.execute("SELECT amount,dose,per_day FROM items WHERE id=?", (item_id,)).fetchone()
        return math.floor(r["amount"] / (r["dose"] * r["per_day"]))
    
    def configure(self, tasks_enabled, values):
        with self.db:
            self.db.execute("UPDATE preferences SET enabled=? WHERE name='task'", (tasks_enabled,))
            for row in self.settings():
                kind = row["kind"]
                enabled, low, high = values[kind]
                if not 1 <= low <= high <= 525600:
                    raise ValueError("Intervals must be 1–525600 minutes, with minimum first.")
                if (enabled, low, high) == (row["enabled"], row["low"], row["high"]):
                    continue
                self.db.execute("UPDATE recurring SET enabled=?,low=?,high=? WHERE kind=?", (enabled, low, high, kind))
                if not enabled or row["state"] == "waiting":
                    self._restart_timer(kind, low, high)

    def save_task(self, title, due, lead, task_id=None):
        title = title.strip()
        if not title or not 0 <= lead <= 525600:
            raise ValueError("Enter a title and a lead time of 0–525600 minutes.")
        with self.db:
            if task_id is None:
                return self.db.execute("INSERT INTO tasks(title,due,lead,remind_at) VALUES (?,?,?,?)",
                                       (title, due, lead, due - lead * 60)).lastrowid
            self.db.execute("""UPDATE tasks SET title=?,remind_at=CASE WHEN due=? AND lead=? THEN remind_at
                               ELSE ? END,due=?,lead=? WHERE id=? AND done=0""",
                            (title, due, lead, due - lead * 60, due, lead, task_id))
            return task_id

    def tasks(self):
        return list(self.db.execute("SELECT * FROM tasks WHERE done=0 ORDER BY due,id"))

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
        if self.tasks_enabled():
            result.extend((f"item-{r['id']}", f"Time to take {r['name']}.", r["due"]) for r in self.db.execute(
    "SELECT * FROM items WHERE amount>0 AND remind_at<=? ORDER BY due,id", (now,)))
            result.extend((f"task-{r['id']}", r["title"], r["due"]) for r in self.db.execute(
                "SELECT * FROM tasks WHERE done=0 AND remind_at<=? ORDER BY due,id", (now,)))
        result.extend((r["kind"], r["message"], None) for r in self.db.execute(
            "SELECT * FROM recurring WHERE enabled AND state='pending' ORDER BY next_at,kind"))
        return result

    def resolve(self, key, snooze=False):
        when = self.clock() + 600
        with self.db:
            if key.startswith("task-"):
                task_id = int(key[5:])
                if snooze:
                    self.db.execute("UPDATE tasks SET remind_at=? WHERE id=?", (when, task_id))
                else:
                    self.db.execute("UPDATE tasks SET done=1 WHERE id=?", (task_id,))

            elif key.startswith("item-"):
                item_id = int(key[5:])
                if snooze:
                    self.db.execute("UPDATE items SET remind_at=? WHERE id=?", (when, item_id))
                else:
                    r = self.db.execute("SELECT per_day FROM items WHERE id=?", (item_id,)).fetchone()
                    nxt = self.clock() + 86400 / r["per_day"]
                    self.db.execute("UPDATE items SET amount=MAX(amount-dose,0),due=?,remind_at=? WHERE id=?",
                                    (nxt, nxt, item_id))
            
            elif snooze:
                self.db.execute("UPDATE recurring SET state='snoozed',next_at=? WHERE kind=?", (when, key))
            else:
                row = self.db.execute("SELECT low,high FROM recurring WHERE kind=?", (key,)).fetchone()
                self._restart_timer(key, *row)
