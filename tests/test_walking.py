import sys
import unittest
from unittest.mock import patch

from quack.reminders import ReminderStore


@unittest.skipUnless(sys.platform == "win32", "The desktop duck uses Windows APIs")
class WalkingTest(unittest.TestCase):
    def setUp(self):
        import tkinter as tk
        from quack.yellow_duck_animate import YellowDuck

        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.store = ReminderStore(":memory:")
        self.addCleanup(self.store.close)
        self.duck = YellowDuck(self.root, self.store)
        self.duck.left_edge = 5
        self.duck.right_edge = 19
        self.duck.x = self.duck.left_edge

    def tick(self, now):
        with patch("time.monotonic", return_value=now), patch.object(self.root, "after"):
            self.duck.move()

    def test_round_trip_rests_then_walks_facing_the_return_direction(self):
        from quack.yellow_duck_animate import REST_SECONDS

        duck = self.duck
        now = 0
        for edge, direction, frames in [(19, -1, duck.left), (5, 1, duck.right)]:
            for _ in range(5):
                now += 0.03
                self.tick(now)
                if duck.x == edge:
                    break
            self.assertEqual((duck.x, duck.current), (edge, "idle"))
            now += REST_SECONDS
            self.tick(now - 0.01)
            self.assertEqual(duck.x, edge)
            self.tick(now)
            self.assertEqual((duck.dir, duck.current), (direction, "walk"))
            self.assertEqual(duck.label["image"], str(frames["walk"][0]))
            now += 0.11
            self.tick(now)
            self.assertEqual(duck.label["image"], str(frames["walk"][1]))

    def test_pause_survives_turn_reaction_and_restart(self):
        from quack.yellow_duck_animate import REST_SECONDS, YellowDuck

        duck = self.duck
        duck.x = duck.right_edge - 1
        self.tick(0)
        duck.toggle("walk")
        self.tick(REST_SECONDS + 1)
        self.assertEqual((duck.x, duck.current), (duck.right_edge, "idle"))
        duck.toggle("walk")
        self.tick(REST_SECONDS + 2)
        self.assertLess(duck.x, duck.right_edge)
        stopped_at = duck.x
        duck.start_reaction("heart")
        duck.toggle("walk")
        duck.hop(duck.reaction_id, 900, 900)
        self.tick(REST_SECONDS + 3)
        self.assertEqual((duck.x, duck.current), (stopped_at, "idle"))
        self.assertEqual(YellowDuck(self.root, self.store).current, "idle")
