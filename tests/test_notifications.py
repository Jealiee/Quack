from unittest.mock import Mock

from src.utils import notifications


def test_send_os_notification_uses_notify_send_on_linux(monkeypatch):
    popen = Mock()
    monkeypatch.setattr(notifications.platform, "system", lambda: "Linux")
    monkeypatch.setattr(notifications.subprocess, "Popen", popen)

    assert notifications.send_os_notification("Timer complete", "Take a break")

    popen.assert_called_once_with(
        ["notify-send", "--app-name=Quack", "Timer complete", "Take a break"],
        stdout=notifications.subprocess.DEVNULL,
        stderr=notifications.subprocess.DEVNULL,
    )


def test_send_os_notification_uses_a_windows_toast(monkeypatch):
    popen = Mock()
    monkeypatch.setattr(notifications.platform, "system", lambda: "Windows")
    monkeypatch.setattr(notifications.subprocess, "Popen", popen)

    assert notifications.send_os_notification("Quack's task", "It's ready")

    command = popen.call_args.args[0]
    assert command[:4] == [
        "powershell.exe",
        "-NoProfile",
        "-NonInteractive",
        "-Command",
    ]
    assert "Quack''s task" in command[4]
    assert "It''s ready" in command[4]


def test_send_os_notification_fails_gracefully_when_unavailable(monkeypatch):
    monkeypatch.setattr(notifications.platform, "system", lambda: "Linux")
    monkeypatch.setattr(
        notifications.subprocess,
        "Popen",
        Mock(side_effect=FileNotFoundError),
    )

    assert not notifications.send_os_notification("Title", "Detail")
