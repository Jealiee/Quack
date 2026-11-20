import math
import random
import tkinter as tk

from src.visuals.main_window import MainWindow
from src.utils.notifications import send_os_notification


FRAME_SIZE = 32
SCALE = 3
DEFAULT_CORNER_DWELL_MS = 30_000
MOVE_INTERVAL_MS = 30
MOVE_STEP_PIXELS = 8
CORNER_NAMES = ("top-left", "top-right", "bottom-left", "bottom-right")

# name: (row in the sprite sheet, number of frames, milliseconds per frame)
ANIMATIONS = {
    "idle": (0, 2, 500),
    "walk": (1, 6, 100),
    "bounce": (2, 4, 150),
    "bounce_walk": (3, 6, 100),
}


class YellowDuck:
    # cut the frames from the sprite sheet and return a list with them
    def cut_frames(self, sheet, row, count, mirrored=False):
        """Crop, scale, and optionally mirror animation frames from a sprite row."""
        frames = []
        for col in range(count):
            x1 = col * FRAME_SIZE
            y1 = row * FRAME_SIZE
            frame = tk.PhotoImage(
                width=FRAME_SIZE * SCALE,
                height=FRAME_SIZE * SCALE,
            )
            copy_args = [
                frame,
                "copy",
                sheet,
                "-from",
                x1,
                y1,
                x1 + FRAME_SIZE,
                y1 + FRAME_SIZE,
                "-zoom",
                SCALE,
                SCALE,
            ]
            if mirrored:
                # A negative X subsample flips the image horizontally.
                copy_args.extend(("-subsample", -1, 1))
            frame.tk.call(
                *copy_args,
            )
            frames.append(frame)
        return frames

    def __init__(self, root):
        """Initialize the duck sprite, animation frames, and interaction state."""
        self.root = root
        self.hovering = False
        self.notification_active = False
        self.notification_job = None

        self.corner_dwell_ms = DEFAULT_CORNER_DWELL_MS
        self.movement_enabled = True
        self.drag_enabled = False
        self.drag_active = False
        self.dragging = False
        self.drag_start_pointer = None
        self.drag_start_window = None
        self.movement_started = False
        self.movement_paused = False
        self.movement_phase = None
        self.movement_job = None
        self.current_corner = "bottom-left"
        self.target_corner = None
        self.corner_positions = {}
        self.window_width = 0
        self.window_height = 0
        self.position_x = 0.0
        self.position_y = 0.0

        sheet = tk.PhotoImage(file=r"assets/ducky_2_spritesheet.png")

        self.animations = {}
        self.mirrored_animations = {}
        self.delays = {}
        for name, (row, count, delay) in ANIMATIONS.items():
            self.animations[name] = self.cut_frames(sheet, row, count)
            self.mirrored_animations[name] = self.cut_frames(
                sheet,
                row,
                count,
                mirrored=True,
            )
            self.delays[name] = delay

        self.current = "idle"
        self.facing = "right"
        self.index = 0
        self.label = tk.Label(
            root,
            image=self.animations[self.current][0],
            bd=0,
            bg="#010101",
        )
        self.label.pack()
        self.main_window = None
        self.label.bind("<ButtonPress-1>", self.on_left_button_press)
        self.label.bind("<B1-Motion>", self.on_left_button_drag)
        self.label.bind("<ButtonRelease-1>", self.on_left_button_release)
        self.label.bind("<Enter>", self.on_mouse_enter)
        self.label.bind("<Leave>", self.on_mouse_leave)

    def start(self):
        """Begin the recurring animation loop."""
        self.animate()

    def set_animation(self, name):
        """Switch to an animation and reset its frame index."""
        self.current = name
        self.index = 0

    def animate(self):
        """Display the next frame and schedule the following animation update."""
        frames = self._current_frames()
        self.index += 1

        if self.index >= len(frames):
            self.index = 0

        self.label.config(image=frames[self.index])
        self.root.after(self.delays[self.current], self.animate)

    def _current_frames(self):
        """Return frames for the current animation and facing direction."""
        if getattr(self, "facing", "right") == "left":
            return self.mirrored_animations[self.current]
        return self.animations[self.current]

    def _set_facing_from_horizontal_delta(self, delta_x):
        """Flip the duck when horizontal movement changes direction."""
        if delta_x == 0:
            return
        new_facing = "left" if delta_x < 0 else "right"
        if new_facing == self.facing:
            return
        self.facing = new_facing
        self.index = 0
        self.label.config(image=self._current_frames()[self.index])

    def start_movement(self, work_area, window_size, initial_corner="bottom-left"):
        """Start moving between screen corners after each dwell period."""
        left, top, right, bottom = work_area
        self.window_width, self.window_height = window_size
        self.corner_positions = {
            "top-left": (left, top),
            "top-right": (right - self.window_width, top),
            "bottom-left": (left, bottom - self.window_height),
            "bottom-right": (
                right - self.window_width,
                bottom - self.window_height,
            ),
        }
        self.current_corner = initial_corner
        self.target_corner = None
        self.position_x, self.position_y = self.corner_positions[initial_corner]
        self.root.geometry(
            f"{self.window_width}x{self.window_height}+"
            f"{round(self.position_x)}+{round(self.position_y)}"
        )
        self.movement_started = True
        self.movement_paused = False
        self._schedule_corner_dwell()

    def set_movement_enabled(self, enabled):
        """Turn automatic corner-to-corner movement on or off."""
        self.movement_enabled = bool(enabled)
        if not self.movement_started:
            return

        if not self.movement_enabled:
            self._cancel_movement_job()
            self.movement_phase = "dwell"
            self.target_corner = None
            self.movement_paused = False
            self._update_animation_state()
            return

        if self.hovering or self.drag_active:
            self.movement_paused = True
        else:
            self._schedule_corner_dwell()

    def set_drag_enabled(self, enabled):
        """Allow or disallow repositioning the duck with a left-button drag."""
        self.drag_enabled = bool(enabled)
        if not self.drag_enabled:
            self.drag_active = False
            self.dragging = False
            self.drag_start_pointer = None
            self.drag_start_window = None

    def set_corner_dwell_time(self, duration_ms):
        """Update the corner wait duration and restart an active dwell."""
        if not isinstance(duration_ms, int) or isinstance(duration_ms, bool):
            raise ValueError("Corner dwell time must be an integer")
        if duration_ms <= 0:
            raise ValueError("Corner dwell time must be greater than zero")

        self.corner_dwell_ms = duration_ms
        if (
            self.movement_started
            and self.movement_phase == "dwell"
            and not self.movement_paused
            and not self.hovering
        ):
            self._schedule_corner_dwell()

    def _schedule_corner_dwell(self):
        """Schedule the configured wait before choosing the next corner."""
        self._cancel_movement_job()
        self.movement_phase = "dwell"
        self.target_corner = None
        self._update_animation_state()
        if (
            self.movement_enabled
            and not self.hovering
            and not self.movement_paused
            and not self.drag_active
        ):
            self.movement_job = self.root.after(
                getattr(self, "corner_dwell_ms", DEFAULT_CORNER_DWELL_MS),
                self._begin_corner_move,
            )

    def _begin_corner_move(self):
        """Choose a different corner and begin smooth travel toward it."""
        self.movement_job = None
        if (
            not self.movement_started
            or not self.movement_enabled
            or self.hovering
            or self.movement_paused
            or self.drag_active
        ):
            return

        available_corners = [
            corner for corner in CORNER_NAMES if corner != self.current_corner
        ]
        self.target_corner = random.choice(available_corners)
        self.movement_phase = "move"
        self._update_animation_state()
        self._schedule_move_step()

    def _schedule_move_step(self):
        """Schedule one smooth movement update when movement is permitted."""
        if (
            self.movement_enabled
            and not self.movement_paused
            and not self.hovering
            and not self.drag_active
        ):
            self.movement_job = self.root.after(
                MOVE_INTERVAL_MS,
                self._move_step,
            )

    def _move_step(self):
        """Move the duck toward its target corner or begin the next dwell."""
        self.movement_job = None
        if (
            not self.movement_started
            or not self.movement_enabled
            or self.movement_phase != "move"
            or self.movement_paused
            or self.hovering
            or self.drag_active
        ):
            return

        target_x, target_y = self.corner_positions[self.target_corner]
        delta_x = target_x - self.position_x
        delta_y = target_y - self.position_y
        self._set_facing_from_horizontal_delta(delta_x)
        distance = math.hypot(delta_x, delta_y)

        if distance <= MOVE_STEP_PIXELS:
            self.position_x = target_x
            self.position_y = target_y
            self.current_corner = self.target_corner
            self.target_corner = None
            self.root.geometry(
                f"{self.window_width}x{self.window_height}+"
                f"{round(self.position_x)}+{round(self.position_y)}"
            )
            self._schedule_corner_dwell()
            return

        ratio = MOVE_STEP_PIXELS / distance
        self.position_x += delta_x * ratio
        self.position_y += delta_y * ratio
        self.root.geometry(
            f"{self.window_width}x{self.window_height}+"
            f"{round(self.position_x)}+{round(self.position_y)}"
        )
        self._schedule_move_step()

    def _cancel_movement_job(self):
        """Cancel the pending movement or dwell callback, if one exists."""
        if self.movement_job is not None:
            self.root.after_cancel(self.movement_job)
            self.movement_job = None

    def _pause_movement(self):
        """Pause automatic movement while retaining the current movement phase."""
        if not self.movement_started or not self.movement_enabled:
            return
        self.movement_paused = True
        self._cancel_movement_job()

    def _resume_movement(self):
        """Resume the paused dwell or movement phase when possible."""
        if (
            not self.movement_started
            or not self.movement_enabled
            or not self.movement_paused
            or self.drag_active
        ):
            return
        self.movement_paused = False
        if self.movement_phase == "move":
            self._schedule_move_step()
        else:
            self._schedule_corner_dwell()

    def _update_animation_state(self):
        """Select the animation matching hover, movement, and notification state."""
        if self.hovering:
            self.set_animation("bounce")
        elif (
            self.movement_enabled
            and getattr(self, "movement_phase", None) == "move"
            and not self.movement_paused
        ):
            self.set_animation("bounce_walk")
        elif self.notification_active:
            self.set_animation("bounce_walk")
        else:
            self.set_animation("idle")

    def on_duck_click(self, event):
        """Open the dashboard, or bring its existing window to the foreground."""
        if self.main_window is not None and self.main_window.winfo_exists():
            self.main_window.lift()
            return
        self.main_window = MainWindow(
            self.root,
            on_notification=self.notify,
            corner_dwell_ms=self.corner_dwell_ms,
            on_dwell_time_changed=self.set_corner_dwell_time,
            movement_enabled=self.movement_enabled,
            on_movement_enabled_changed=self.set_movement_enabled,
            drag_enabled=self.drag_enabled,
            on_drag_enabled_changed=self.set_drag_enabled,
        )

    def on_left_button_press(self, event):
        """Record drag origin and pause movement when dragging is enabled."""
        if not self.drag_enabled:
            return
        self.drag_active = True
        self.dragging = False
        self.drag_start_pointer = (event.x_root, event.y_root)
        self.drag_start_window = (self.root.winfo_x(), self.root.winfo_y())
        self._pause_movement()

    def on_left_button_drag(self, event):
        """Move the duck window to follow an active left-button drag."""
        if not self.drag_enabled or not self.drag_active:
            return

        delta_x = event.x_root - self.drag_start_pointer[0]
        delta_y = event.y_root - self.drag_start_pointer[1]
        if delta_x == 0 and delta_y == 0:
            return

        self.dragging = True
        self.position_x = self.drag_start_window[0] + delta_x
        self.position_y = self.drag_start_window[1] + delta_y
        self.root.geometry(
            f"{self.window_width}x{self.window_height}+"
            f"{round(self.position_x)}+{round(self.position_y)}"
        )

    def on_left_button_release(self, event):
        """Finish a drag or treat an unmoved press as a dashboard click."""
        if not self.drag_enabled or not self.drag_active:
            self.on_duck_click(event)
            return

        was_dragging = self.dragging
        self.drag_active = False
        self.dragging = False
        self.drag_start_pointer = None
        self.drag_start_window = None

        if was_dragging:
            self.target_corner = None
            self.movement_phase = "dwell"
            self.current_corner = self._nearest_corner()
            if not self.hovering:
                self._resume_movement()
            self._update_animation_state()
            return

        self.on_duck_click(event)

    def _nearest_corner(self):
        """Return the configured corner closest to the duck's current position."""
        return min(
            self.corner_positions,
            key=lambda corner: math.dist(
                (self.position_x, self.position_y),
                self.corner_positions[corner],
            ),
        )

    def on_mouse_enter(self, event=None):
        """Pause movement and show the hover animation."""
        self.hovering = True
        self._pause_movement()
        self._update_animation_state()

    def on_mouse_leave(self, event=None):
        """Restore normal animation behavior and resume automatic movement."""
        self.hovering = False
        if not self.drag_active:
            self._resume_movement()
        self._update_animation_state()

    def notify(self, title="Quack", detail="You have a new notification"):
        """Play the notification animation and reset its completion timer."""
        send_os_notification(title, detail)
        self.notification_active = True
        self._update_animation_state()

        if self.notification_job is not None:
            self.root.after_cancel(self.notification_job)
        self.notification_job = self.root.after(
            3000,
            self._finish_notification_animation,
        )

    def _finish_notification_animation(self):
        """End the notification animation and restore the appropriate state."""
        self.notification_job = None
        self.notification_active = False
        self._update_animation_state()
