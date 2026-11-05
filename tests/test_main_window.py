from unittest.mock import Mock

import tkinter as tk

from src.visuals.main_window import (
    DEFAULT_CORNER_DWELL_MS,
    MainWindow,
    parse_corner_dwell_time,
)


def make_window():
    """Create a headless MainWindow object for testing its app logic."""
    window = object.__new__(MainWindow)
    window.todos = []
    window.notifications = []
    window.timer_seconds = 0
    window.timer_job = None
    window.timer_running = False
    window.timer_mode = "Timer"
    window.timer_display = Mock()
    window.timer_status = Mock()
    window.duration_entry = Mock()
    window.after = Mock(return_value="timer-job")
    window.after_cancel = Mock()
    window.bell = Mock()
    window._add_notification = Mock()
    return window


def test_add_todo_stores_task_and_creates_notification():
    window = make_window()
    window.todo_entry = Mock()
    window.todo_entry.get.return_value = "Write tests"
    window._render_todos = Mock()

    window._add_todo()

    assert window.todos == [{"text": "Write tests", "done": False}]
    window.todo_entry.delete.assert_called_once_with(0, "end")
    window._render_todos.assert_called_once_with()
    window._add_notification.assert_called_once_with("Task added", "Write tests")


def test_add_todo_ignores_empty_input():
    window = make_window()
    window.todo_entry = Mock()
    window.todo_entry.get.return_value = "   "
    window._render_todos = Mock()

    window._add_todo()

    assert window.todos == []
    window._render_todos.assert_not_called()
    window._add_notification.assert_not_called()


def test_toggle_todo_marks_task_complete_and_notifies():
    window = make_window()
    window.todos = [{"text": "Take a break", "done": False}]
    window._render_todos = Mock()
    completed = Mock()
    completed.get.return_value = True

    window._toggle_todo(0, completed)

    assert window.todos[0]["done"] is True
    window._render_todos.assert_called_once_with()
    window._add_notification.assert_called_once_with(
        "Task completed", "Take a break"
    )


def test_remove_todo_deletes_selected_task():
    window = make_window()
    window.todos = [
        {"text": "First task", "done": False},
        {"text": "Second task", "done": False},
    ]
    window._render_todos = Mock()

    window._remove_todo(0)

    assert window.todos == [{"text": "Second task", "done": False}]
    window._render_todos.assert_called_once_with()


def test_add_notification_puts_latest_notification_first():
    window = make_window()
    window._add_notification = MainWindow._add_notification.__get__(window)

    window._add_notification("Old", "First")
    window._add_notification("New", "Second")

    assert window.notifications == [
        ("New", "Second"),
        ("Old", "First"),
    ]


def test_add_notification_calls_duck_callback():
    window = make_window()
    window._add_notification = MainWindow._add_notification.__get__(window)
    window.on_notification = Mock()

    window._add_notification("Timer complete", "The countdown has finished")

    window.on_notification.assert_called_once_with(
        "Timer complete", "The countdown has finished"
    )


def test_default_corner_dwell_time_is_thirty_seconds():
    minutes, seconds = divmod(DEFAULT_CORNER_DWELL_MS // 1000, 60)

    assert (minutes, seconds) == (0, 30)


def test_parse_corner_dwell_time_converts_minutes_and_seconds():
    assert parse_corner_dwell_time("0", "30") == 30_000
    assert parse_corner_dwell_time("2", "5") == 125_000


def test_parse_corner_dwell_time_rejects_invalid_values():
    invalid_values = [
        ("abc", "5"),
        ("-1", "5"),
        ("1", "60"),
        ("0", "0"),
    ]

    for minutes, seconds in invalid_values:
        try:
            parse_corner_dwell_time(minutes, seconds)
        except ValueError:
            pass
        else:
            raise AssertionError("Expected invalid dwell time to be rejected")


def test_apply_dwell_time_calls_duck_callback():
    window = object.__new__(MainWindow)
    window.corner_dwell_ms = DEFAULT_CORNER_DWELL_MS
    window.on_dwell_time_changed = Mock()
    window.dwell_minutes_entry = Mock()
    window.dwell_seconds_entry = Mock()
    window.dwell_minutes_entry.get.return_value = "2"
    window.dwell_seconds_entry.get.return_value = "5"
    window.dwell_status = Mock()
    window.COLORS = MainWindow.COLORS

    assert MainWindow._apply_dwell_time(window) is True
    assert window.corner_dwell_ms == 125_000
    window.on_dwell_time_changed.assert_called_once_with(125_000)


def test_apply_dwell_time_keeps_previous_value_when_invalid():
    window = object.__new__(MainWindow)
    window.corner_dwell_ms = DEFAULT_CORNER_DWELL_MS
    window.on_dwell_time_changed = Mock()
    window.dwell_minutes_entry = Mock()
    window.dwell_seconds_entry = Mock()
    window.dwell_minutes_entry.get.return_value = "0"
    window.dwell_seconds_entry.get.return_value = "60"
    window.dwell_status = Mock()
    window.COLORS = MainWindow.COLORS

    assert MainWindow._apply_dwell_time(window) is False
    assert window.corner_dwell_ms == DEFAULT_CORNER_DWELL_MS
    window.on_dwell_time_changed.assert_not_called()
    window.dwell_status.config.assert_called_once()


def test_toggle_movement_setting_calls_duck_callback():
    window = object.__new__(MainWindow)
    window.movement_enabled = True
    window.movement_enabled_var = Mock()
    window.movement_enabled_var.get.return_value = False
    window.on_movement_enabled_changed = Mock()
    window.movement_option_status = Mock()
    window.COLORS = MainWindow.COLORS

    window._toggle_movement_enabled()

    assert window.movement_enabled is False
    window.on_movement_enabled_changed.assert_called_once_with(False)
    window.movement_option_status.config.assert_called_once()


def test_toggle_drag_setting_calls_duck_callback():
    window = object.__new__(MainWindow)
    window.drag_enabled = False
    window.drag_enabled_var = Mock()
    window.drag_enabled_var.get.return_value = True
    window.on_drag_enabled_changed = Mock()
    window.movement_option_status = Mock()
    window.COLORS = MainWindow.COLORS

    window._toggle_drag_enabled()

    assert window.drag_enabled is True
    window.on_drag_enabled_changed.assert_called_once_with(True)
    window.movement_option_status.config.assert_called_once()


def test_set_timer_updates_seconds_and_display():
    window = make_window()

    window._set_timer(5, "Timer")

    assert window.timer_seconds == 300
    assert window.timer_mode == "Timer"
    assert window.timer_running is False
    window.timer_display.config.assert_called_once_with(text="05:00")
    window.timer_status.config.assert_called_once_with(text="Timer ready")


def test_start_timer_schedules_countdown():
    window = make_window()
    window.timer_seconds = 60

    window._start_timer()

    assert window.timer_running is True
    window.timer_status.config.assert_called_once_with(text="Timer in progress")
    window.after.assert_called_once_with(1000, window._tick_timer)


def test_tick_timer_counts_down_and_finishes_with_notification():
    window = make_window()
    window.timer_seconds = 1
    window.timer_running = True

    window._tick_timer()

    assert window.timer_seconds == 0
    assert window.timer_running is False
    window.timer_status.config.assert_called_once_with(text="Timer complete")
    window._add_notification.assert_called_once_with(
        "Timer complete", "Your countdown has finished."
    )
    window.bell.assert_called_once_with()
    window.after.assert_not_called()


def test_timeout_starts_as_a_timer_with_timeout_mode():
    window = make_window()

    window._set_and_start_timeout(5)

    assert window.timer_seconds == 300
    assert window.timer_mode == "Time out"
    assert window.timer_running is True
    window.after.assert_called_once_with(1000, window._tick_timer)


def test_maximize_falls_back_to_window_state_when_attribute_is_unsupported():
    window = object.__new__(MainWindow)
    window.attributes = Mock(side_effect=tk.TclError("unsupported"))
    window.state = Mock()

    window._maximize()

    window.attributes.assert_called_once_with("-zoomed", True)
    window.state.assert_called_once_with("zoomed")
