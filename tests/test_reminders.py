import tempfile
import unittest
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
