import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from quack.reminders import FACTS, ReminderStore


class RemindersTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "reminders.db"
        self.now = 100000
        self.open_store()
        self.addCleanup(lambda: self.store.db.close())

    def open_store(self):
        self.store = ReminderStore(self.path, lambda: self.now)

    def restart(self):
        self.store.db.close()
        self.open_store()

    def keys(self):
        return [r[0] for r in self.store.pending()]

    def test_snooze_edit_and_complete(self):
        task = self.store.save_task("Call", self.now + 60, 1)
        key = f"task-{task}"
        self.assertEqual(self.keys(), [key])
        self.store.resolve(key, snooze=True)
        self.store.save_task("Call Pat", self.now + 60, 1, task)
        self.restart()
        self.now += 599
        self.assertEqual(self.keys(), [])
        self.now += 1
        self.assertEqual(self.keys(), [key])
        self.store.save_task("Call Pat", self.now + 1200, 0, task)
        self.assertEqual(self.keys(), [])
        self.store.resolve(key)
        self.now += 1200
        self.assertNotIn(key, self.keys())

    def test_simultaneous_and_offline(self):
        self.store.save_task("Return book", self.now + 60, 0)
        self.now += 10000
        self.restart()
        self.assertEqual(self.keys(), ["task-1"])
        self.now += 10000
        self.assertEqual(self.keys()[0], "task-1")
        self.assertEqual(set(self.keys()), {"task-1", "water", "screen", "fact"})
        first = self.store.pending()
        self.restart()
        self.assertEqual(self.store.pending(), first)
        self.store.resolve("water", snooze=True)
        self.restart()
        self.assertNotIn("water", self.keys())
        self.now += 600
        self.assertIn("water", self.keys())

    def test_fact_rotation_and_settings(self):
        self.store.configure(False, {"fact": (True, 1, 1), "screen": (False, 1, 1), "water": (False, 1, 1)})
        self.store.save_task("Hidden alert", self.now, 0)
        facts = set()
        for _ in FACTS:
            self.now += 60
            self.assertEqual(self.keys(), ["fact"])
            facts.add(self.store.pending()[0][1])
            self.store.resolve("fact")
            self.restart()
        self.assertEqual(facts, set(FACTS))

    def test_existing_database_keeps_snooze_after_upgrade(self):
        path = self.path.with_name("previous.db")
        legacy = sqlite3.connect(path)
        legacy.executescript("""
            CREATE TABLE tasks (id INTEGER PRIMARY KEY, title TEXT NOT NULL, due REAL NOT NULL,
                lead INTEGER NOT NULL, remind_at REAL NOT NULL, done INTEGER DEFAULT 0);
            INSERT INTO tasks VALUES (12, 'Existing', 99900, 0, 100300, 0);
        """)
        legacy.close()
        self.store.close()
        self.path = path
        self.open_store()
        self.assertEqual(self.store.tasks()[0]["repeat_days"], 0)
        self.assertEqual(self.keys(), [])
        self.now += 300
        self.assertEqual(self.keys(), ["task-12"])
        self.store.resolve("task-12")
        self.assertEqual(self.store.tasks(completed=True)[0]["title"], "Existing")
        self.store.reopen(12)
        self.assertEqual(self.keys(), ["task-12"])
        self.store.delete_task(12)
        self.restart()
        self.assertEqual(self.store.tasks(), [])

    def test_repeat_skips_missed_days_and_preserves_local_time(self):
        due = datetime(2026, 3, 27, 9, 15)
        self.now = (due + timedelta(days=3, hours=1)).timestamp()
        for days in (1, 7):
            task = self.store.save_task("Morning", due.timestamp(), 15, repeat_days=days)
            self.store.resolve(f"task-{task}")
        self.restart()
        daily, weekly = self.store.tasks()
        self.assertEqual(datetime.fromtimestamp(daily["due"]), due + timedelta(days=4))
        self.assertEqual(datetime.fromtimestamp(weekly["due"]), due + timedelta(days=7))
        self.assertEqual(daily["remind_at"], daily["due"] - 900)
        self.assertEqual(self.keys(), [])
        with self.assertRaises(ValueError):
            self.store.save_task("Too early", due.timestamp(), 1440, repeat_days=1)

    def test_focus_and_custom_snooze_survive_restart(self):
        self.store.save_task("Later", self.now, 0)
        self.store.resolve("task-1", snooze=True, minutes=5)
        self.store.start_focus(15)
        self.store.set_preference("sound", False)
        self.now += 299
        self.restart()
        self.assertFalse(self.store.preference("sound"))
        self.assertEqual(self.keys(), [])
        self.now += 1
        self.assertEqual(self.keys(), ["task-1"])
        self.now += 600
        self.assertEqual(self.keys(), ["focus", "task-1"])
        self.store.resolve("focus")
        self.assertEqual(self.keys(), ["task-1"])

    def test_settings_rollback_and_reenable(self):
        values = {"water": (True, 20, 20), "screen": (True, 10, 10), "fact": (True, 15, 5)}
        with self.assertRaises(ValueError):
            self.store.configure(False, values, walk=False)
        self.assertTrue(self.store.tasks_enabled())
        self.assertTrue(self.store.preference("walk"))
        self.assertEqual(self.store.settings()[0]["low"], 60)
        values["fact"] = (False, 1, 1)
        self.store.configure(True, values)
        self.now += 120
        values["fact"] = (True, 1, 1)
        self.store.configure(True, values)
        self.assertEqual(self.keys(), [])
        self.now += 60
        self.assertEqual(self.keys(), ["fact"])
