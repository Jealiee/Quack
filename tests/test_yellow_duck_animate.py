from unittest.mock import Mock, call

from src.visuals import animation


class FakePhotoImage:
    """Small PhotoImage substitute used to test Tk calls without a display."""

    def __init__(self, *args, **kwargs):
        self.args = args
        self.kwargs = kwargs
        self.tk = Mock()


def test_cut_frames_crops_and_scales_each_frame(monkeypatch):
    duck = object.__new__(animation.YellowDuck)
    sheet = object()
    photo_image = Mock(side_effect=FakePhotoImage)
    monkeypatch.setattr(animation.tk, "PhotoImage", photo_image)

    frames = duck.cut_frames(sheet, row=2, count=2)

    assert len(frames) == 2
    assert photo_image.call_args_list == [
        call(
            width=animation.FRAME_SIZE * animation.SCALE,
            height=animation.FRAME_SIZE * animation.SCALE,
        ),
        call(
            width=animation.FRAME_SIZE * animation.SCALE,
            height=animation.FRAME_SIZE * animation.SCALE,
        ),
    ]
    frames[0].tk.call.assert_called_once_with(
        frames[0],
        "copy",
        sheet,
        "-from",
        0,
        2 * animation.FRAME_SIZE,
        animation.FRAME_SIZE,
        3 * animation.FRAME_SIZE,
        "-zoom",
        animation.SCALE,
        animation.SCALE,
    )
    frames[1].tk.call.assert_called_once_with(
        frames[1],
        "copy",
        sheet,
        "-from",
        animation.FRAME_SIZE,
        2 * animation.FRAME_SIZE,
        2 * animation.FRAME_SIZE,
        3 * animation.FRAME_SIZE,
        "-zoom",
        animation.SCALE,
        animation.SCALE,
    )


def test_cut_frames_mirrors_frames_when_requested(monkeypatch):
    duck = object.__new__(animation.YellowDuck)
    sheet = object()
    monkeypatch.setattr(animation.tk, "PhotoImage", FakePhotoImage)

    frames = duck.cut_frames(sheet, row=1, count=1, mirrored=True)

    frames[0].tk.call.assert_called_once_with(
        frames[0],
        "copy",
        sheet,
        "-from",
        0,
        animation.FRAME_SIZE,
        animation.FRAME_SIZE,
        2 * animation.FRAME_SIZE,
        "-zoom",
        animation.SCALE,
        animation.SCALE,
        "-subsample",
        -1,
        1,
    )


def test_init_loads_all_animation_frames_and_delays(monkeypatch):
    root = Mock()
    label = Mock()
    monkeypatch.setattr(animation.tk, "PhotoImage", FakePhotoImage)
    monkeypatch.setattr(animation.tk, "Label", Mock(return_value=label))

    duck = animation.YellowDuck(root)

    for name, (_, count, delay) in animation.ANIMATIONS.items():
        assert len(duck.animations[name]) == count
        assert duck.delays[name] == delay

    assert duck.current == "idle"
    assert duck.facing == "right"
    assert duck.index == 0
    label.pack.assert_called_once_with()
    assert label.bind.call_args_list == [
        call("<ButtonPress-1>", duck.on_left_button_press),
        call("<B1-Motion>", duck.on_left_button_drag),
        call("<ButtonRelease-1>", duck.on_left_button_release),
        call("<Enter>", duck.on_mouse_enter),
        call("<Leave>", duck.on_mouse_leave),
    ]


def test_set_animation_changes_animation_and_resets_index():
    duck = object.__new__(animation.YellowDuck)
    duck.current = "walk"
    duck.index = 4

    duck.set_animation("bounce")

    assert duck.current == "bounce"
    assert duck.index == 0


def test_animate_advances_and_wraps_frames():
    root = Mock()
    label = Mock()
    first_frame = object()
    second_frame = object()
    duck = object.__new__(animation.YellowDuck)
    duck.root = root
    duck.label = label
    duck.current = "walk"
    duck.index = 0
    duck.animations = {"walk": [first_frame, second_frame]}
    duck.mirrored_animations = {"walk": [first_frame, second_frame]}
    duck.facing = "right"
    duck.delays = {"walk": 100}

    duck.animate()
    assert duck.index == 1
    label.config.assert_called_once_with(image=second_frame)
    root.after.assert_called_once_with(100, duck.animate)

    label.reset_mock()
    root.after.reset_mock()
    duck.animate()
    assert duck.index == 0
    label.config.assert_called_once_with(image=first_frame)
    root.after.assert_called_once_with(100, duck.animate)


def test_horizontal_movement_changes_facing_direction():
    duck = object.__new__(animation.YellowDuck)
    duck.facing = "right"
    duck.current = "bounce_walk"
    duck.index = 2
    duck.animations = {"bounce_walk": [object(), object()]}
    duck.mirrored_animations = {"bounce_walk": [object(), object()]}
    duck.label = Mock()

    duck._set_facing_from_horizontal_delta(-10)

    assert duck.facing == "left"
    assert duck.index == 0
    duck.label.config.assert_called_once_with(
        image=duck.mirrored_animations["bounce_walk"][0]
    )


def test_vertical_movement_keeps_current_facing():
    duck = object.__new__(animation.YellowDuck)
    duck.facing = "left"
    duck.label = Mock()

    duck._set_facing_from_horizontal_delta(0)

    assert duck.facing == "left"
    duck.label.config.assert_not_called()


def test_start_starts_animation():
    duck = object.__new__(animation.YellowDuck)
    duck.animate = Mock()

    duck.start()

    duck.animate.assert_called_once_with()


def test_mouse_hover_uses_bounce_and_leaving_returns_to_idle():
    duck = object.__new__(animation.YellowDuck)
    duck.hovering = False
    duck.notification_active = False
    duck.movement_started = False
    duck.movement_paused = False
    duck.movement_enabled = True
    duck.drag_active = False
    duck.set_animation = Mock()

    duck.on_mouse_enter()
    assert duck.hovering is True
    duck.set_animation.assert_called_once_with("bounce")

    duck.set_animation.reset_mock()
    duck.on_mouse_leave()
    assert duck.hovering is False
    duck.set_animation.assert_called_once_with("idle")


def test_notification_uses_bounce_walk_then_returns_to_idle(monkeypatch):
    root = Mock()
    os_notification = Mock()
    monkeypatch.setattr(animation, "send_os_notification", os_notification)
    duck = object.__new__(animation.YellowDuck)
    duck.root = root
    duck.hovering = False
    duck.notification_active = False
    duck.movement_started = False
    duck.movement_paused = False
    duck.movement_enabled = True
    duck.drag_active = False
    duck.movement_phase = None
    duck.notification_job = None
    duck.set_animation = Mock()

    duck.notify("Timer complete", "The timer has finished")

    os_notification.assert_called_once_with(
        "Timer complete",
        "The timer has finished",
    )
    assert duck.notification_active is True
    duck.set_animation.assert_called_once_with("bounce_walk")
    root.after.assert_called_once_with(3000, duck._finish_notification_animation)

    duck.set_animation.reset_mock()
    duck._finish_notification_animation()
    assert duck.notification_active is False
    duck.set_animation.assert_called_once_with("idle")


def test_start_movement_places_duck_at_bottom_left_and_schedules_dwell():
    root = Mock()
    root.after.return_value = "dwell-job"
    duck = object.__new__(animation.YellowDuck)
    duck.root = root
    duck.hovering = False
    duck.notification_active = False
    duck.movement_job = None
    duck.movement_started = False
    duck.movement_paused = False
    duck.movement_enabled = True
    duck.drag_active = False
    duck.movement_phase = None
    duck.corner_dwell_ms = animation.DEFAULT_CORNER_DWELL_MS
    duck.current = "idle"
    duck.index = 0

    duck.start_movement((0, 0, 100, 100), (20, 20))

    assert duck.current_corner == "bottom-left"
    assert duck.corner_positions["top-right"] == (80, 0)
    root.geometry.assert_called_once_with("20x20+0+80")
    root.after.assert_called_once_with(30_000, duck._begin_corner_move)


def test_set_corner_dwell_time_restarts_current_dwell():
    root = Mock()
    root.after.return_value = "dwell-job"
    duck = object.__new__(animation.YellowDuck)
    duck.root = root
    duck.hovering = False
    duck.notification_active = False
    duck.movement_job = None
    duck.movement_started = False
    duck.movement_paused = False
    duck.movement_enabled = True
    duck.drag_active = False
    duck.movement_phase = None
    duck.corner_dwell_ms = animation.DEFAULT_CORNER_DWELL_MS
    duck.current = "idle"
    duck.index = 0

    duck.start_movement((0, 0, 100, 100), (20, 20))
    root.after.reset_mock()
    root.after_cancel.reset_mock()
    duck.set_corner_dwell_time(5_000)

    assert duck.corner_dwell_ms == 5_000
    root.after_cancel.assert_called_once_with("dwell-job")
    root.after.assert_called_once_with(5_000, duck._begin_corner_move)


def test_corner_move_uses_random_destination_and_bounce_walk(monkeypatch):
    root = Mock()
    root.after.return_value = "move-job"
    duck = object.__new__(animation.YellowDuck)
    duck.root = root
    duck.hovering = False
    duck.notification_active = False
    duck.movement_job = "dwell-job"
    duck.movement_started = True
    duck.movement_paused = False
    duck.movement_enabled = True
    duck.drag_active = False
    duck.movement_phase = "dwell"
    duck.current_corner = "bottom-left"
    duck.corner_positions = {
        "top-left": (0, 0),
        "top-right": (80, 0),
        "bottom-left": (0, 80),
        "bottom-right": (80, 80),
    }
    duck.position_x = 0
    duck.position_y = 80
    duck.window_width = 20
    duck.window_height = 20
    duck.set_animation = Mock()
    monkeypatch.setattr(animation.random, "choice", lambda choices: "top-right")

    duck._begin_corner_move()

    assert duck.target_corner == "top-right"
    assert duck.movement_phase == "move"
    duck.set_animation.assert_called_once_with("bounce_walk")
    root.after.assert_called_once_with(30, duck._move_step)


def test_hover_pauses_corner_movement_and_leaving_resumes_it():
    root = Mock()
    duck = object.__new__(animation.YellowDuck)
    duck.root = root
    duck.hovering = False
    duck.notification_active = False
    duck.movement_started = True
    duck.movement_paused = False
    duck.movement_enabled = True
    duck.drag_active = False
    duck.movement_phase = "move"
    duck.movement_job = "move-job"
    duck.set_animation = Mock()

    duck.on_mouse_enter()

    assert duck.movement_paused is True
    root.after_cancel.assert_called_once_with("move-job")
    duck.set_animation.assert_called_once_with("bounce")

    root.after_cancel.reset_mock()
    root.after.reset_mock()
    duck.set_animation.reset_mock()
    duck.on_mouse_leave()

    assert duck.movement_paused is False
    root.after.assert_called_once_with(30, duck._move_step)
    duck.set_animation.assert_called_once_with("bounce_walk")


def test_disabling_movement_cancels_the_active_move():
    root = Mock()
    duck = object.__new__(animation.YellowDuck)
    duck.root = root
    duck.movement_enabled = True
    duck.movement_started = True
    duck.movement_paused = False
    duck.movement_phase = "move"
    duck.movement_job = "move-job"
    duck.target_corner = "top-right"
    duck.hovering = False
    duck.notification_active = False
    duck.drag_active = False
    duck.set_animation = Mock()

    duck.set_movement_enabled(False)

    assert duck.movement_enabled is False
    assert duck.movement_phase == "dwell"
    assert duck.target_corner is None
    root.after_cancel.assert_called_once_with("move-job")
    duck.set_animation.assert_called_once_with("idle")


def test_drag_repositions_duck_when_enabled():
    class Event:
        def __init__(self, x_root, y_root):
            self.x_root = x_root
            self.y_root = y_root

    root = Mock()
    root.winfo_x.return_value = 10
    root.winfo_y.return_value = 20
    root.after.return_value = "dwell-job"
    duck = object.__new__(animation.YellowDuck)
    duck.root = root
    duck.drag_enabled = True
    duck.drag_active = False
    duck.dragging = False
    duck.hovering = False
    duck.notification_active = False
    duck.movement_enabled = True
    duck.movement_started = True
    duck.movement_paused = False
    duck.movement_phase = "dwell"
    duck.movement_job = None
    duck.corner_dwell_ms = animation.DEFAULT_CORNER_DWELL_MS
    duck.window_width = 20
    duck.window_height = 20
    duck.position_x = 10
    duck.position_y = 20
    duck.current_corner = "bottom-left"
    duck.target_corner = None
    duck.corner_positions = {
        "top-left": (0, 0),
        "top-right": (80, 0),
        "bottom-left": (0, 80),
        "bottom-right": (80, 80),
    }
    duck.set_animation = Mock()

    duck.on_left_button_press(Event(100, 100))
    duck.on_left_button_drag(Event(115, 130))
    duck.on_left_button_release(Event(115, 130))

    root.geometry.assert_called_once_with("20x20+25+50")
    assert duck.position_x == 25
    assert duck.position_y == 50
    assert duck.drag_active is False
    assert duck.dragging is False


def test_click_lifts_existing_main_window(monkeypatch):
    duck = object.__new__(animation.YellowDuck)
    duck.root = Mock()
    duck.main_window = Mock()
    duck.main_window.winfo_exists.return_value = True
    main_window = Mock()

    monkeypatch.setattr(animation, "MainWindow", main_window)
    duck.on_duck_click(None)

    duck.main_window.lift.assert_called_once_with()
    main_window.assert_not_called()


def test_click_opens_main_window_when_none_exists(monkeypatch):
    root = Mock()
    duck = object.__new__(animation.YellowDuck)
    duck.root = root
    duck.main_window = None
    duck.corner_dwell_ms = animation.DEFAULT_CORNER_DWELL_MS
    duck.movement_enabled = True
    duck.drag_enabled = False
    new_window = Mock()
    main_window = Mock(return_value=new_window)
    monkeypatch.setattr(animation, "MainWindow", main_window)

    duck.on_duck_click(None)

    main_window.assert_called_once_with(
        root,
        on_notification=duck.notify,
        corner_dwell_ms=duck.corner_dwell_ms,
        on_dwell_time_changed=duck.set_corner_dwell_time,
        movement_enabled=duck.movement_enabled,
        on_movement_enabled_changed=duck.set_movement_enabled,
        drag_enabled=duck.drag_enabled,
        on_drag_enabled_changed=duck.set_drag_enabled,
    )
    assert duck.main_window is new_window
