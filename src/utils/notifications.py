"""Platform-specific helpers for delivering desktop notifications."""

import platform
import subprocess


def send_os_notification(title, message):
    """Send a non-blocking native notification and report whether it was started."""
    system = platform.system()
    try:
        if system == "Linux":
            subprocess.Popen(
                ["notify-send", "--app-name=Quack", title, message],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        elif system == "Windows":
            subprocess.Popen(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", _windows_toast_script(title, message)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        else:
            return False
    except OSError:
        return False
    return True


def _windows_toast_script(title, message):
    """Build a PowerShell command that displays a Windows toast notification."""
    escaped_title = title.replace("'", "''")
    escaped_message = message.replace("'", "''")
    return (
        "[Windows.UI.Notifications.ToastNotificationManager, "
        "Windows.UI.Notifications, ContentType = WindowsRuntime] > $null; "
        "$template = [Windows.UI.Notifications.ToastTemplateType]::ToastText02; "
        "$xml = [Windows.UI.Notifications.ToastNotificationManager]::"
        "GetTemplateContent($template); "
        "$text = $xml.GetElementsByTagName('text'); "
        f"$text.Item(0).AppendChild($xml.CreateTextNode('{escaped_title}')) > $null; "
        f"$text.Item(1).AppendChild($xml.CreateTextNode('{escaped_message}')) > $null; "
        "$toast = [Windows.UI.Notifications.ToastNotification]::new($xml); "
        "[Windows.UI.Notifications.ToastNotificationManager]::"
        "CreateToastNotifier('Quack').Show($toast)"
    )
