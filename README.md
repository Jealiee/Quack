# Quack

Quack is a Windows desktop duck that manages your tasks, reminds you to take breaks, and keeps quiet during focus sessions. The duck hops when a new reminder arrives and keeps an exclamation mark above its head until you clear your alerts.

## Run on Windows

Open **Quack.exe** from the Windows build, or [build the executable yourself](#build-the-windows-executable).

To run from source, use Python 3.12 or later with Tkinter and pip. In PowerShell, run these commands from the project folder.

```powershell
py -m pip install -r requirements.txt
py -m quack
```

Quack opens **Today** alongside the duck. Close the window to leave the duck running. Click the duck or launch Quack again to reopen Today. Drag the duck to move it. Right-click for sound, walking, and **Quit Quack**.

The duck rests for two seconds at each end of the taskbar, then turns and walks back. Changing **Settings → Walk along the taskbar** takes effect immediately and carries over to the next launch.

## Focus time

Choose **Start focus** on Today for 15, 25, 45, or 60 minutes. The duck stops walking and holds alerts until the countdown ends or you select **End focus**. Closing the window keeps the timer running.

## Add your first task

1. Select **Add task** or press **Ctrl+N**.
2. Enter a task name, a local date in YYYY-MM-DD format, and a 24-hour time. You can also pick **Today**, **Tomorrow**, or **In a week**.
3. Choose how many minutes before the due time to receive the reminder, then select **Save task**. For example, a task due at 15:00 with a 10-minute lead appears at 14:50.
4. On Today, choose **Complete** or **Snooze**. A snooze delays the alert by 5, 10, 30, or 60 minutes and keeps the original due time.

Choose **Daily** or **Weekly** to repeat a task. Completing it moves the due date to the next occurrence at the same local time, skipping missed dates. One-time tasks move to **Tasks → Completed**, where you can reopen them. Search either list by name. Use **Ctrl+1**, **Ctrl+2**, and **Ctrl+3** to switch between Today, Tasks, and Settings.

## Reminder settings

Open **Settings** to enable or disable each reminder type, adjust the recurring intervals, and select **Save settings**.

| Reminder | Default timing | Available actions |
| --- | --- | --- |
| Upcoming task | 10 minutes before the due time, editable per task | Complete or snooze |
| Drink water | Every 60 minutes | Done or snooze |
| Screen break | Every 30 minutes with Quack open | Done or snooze |
| Random fact | A random interval between 45 and 90 minutes | Dismiss |

Marking a recurring reminder done or dismissing a fact starts its next timer. Facts cycle through the bundled collection before repeating.

## Local data

Quack saves tasks, settings, pending reminders, snoozes, and fact history in `%LOCALAPPDATA%\Quack\reminders.sqlite3`. On launch, the inbox restores pending reminders and shows unfinished tasks whose alert time has passed. Water, screen-break, and fact timers that were still counting down start fresh.

## Build the Windows executable

Build on Windows with PowerShell and [uv](https://docs.astral.sh/uv/getting-started/installation/). The first build needs an internet connection to download dependencies.

### One-time setup

Run `uv --version` in PowerShell. If Windows can’t find `uv`, install it with WinGet, then reopen PowerShell.

```powershell
winget install --id=astral-sh.uv -e
```

### Build and run

1. If Quack is running, right-click the duck and choose **Quit Quack**. Closing the controls leaves the executable in use.
2. In File Explorer, open the project folder containing `Quack.spec`, `pyproject.toml`, and `uv.lock`. Type `powershell` in the address bar and press **Enter**.
3. Run the build command. uv prepares the project environment and runs PyInstaller using the settings in [Quack.spec](Quack.spec).

```powershell
uv run --locked --with pyinstaller==6.22.3 pyinstaller Quack.spec
```

When the build finishes, open **`dist\Quack.exe`** in File Explorer or launch it from the same PowerShell window.

```powershell
.\dist\Quack.exe
```

The **Today** window should open and the duck should appear near the taskbar. To share the app, copy just `dist\Quack.exe`. It includes Python, the artwork, and the sound effect. Each user's tasks and settings stay in their [local database](#local-data).

After changing the code or assets, quit Quack and repeat the build command to update `dist\Quack.exe`.

## Tests and animation demo

Run the reminder scheduler tests from the project folder. They use a temporary database and a simulated clock.

```powershell
py -m unittest discover -s tests -p "test_*.py"
```

To preview the walking, bouncing, and reaction icons on Windows, run the animation demo.

```powershell
py -m tests.yellow_duck_animation_test
```

## Asset credits

- [Yellow duck by Caz Bee](https://caz-bee.itch.io/ducky-2)
- [Emotion icons by PaperPluto](https://paperpluto.itch.io/emotion-icons)
- [Soft duckling quack call by ElevenLabs](https://elevenlabs.io/sound-effects/quack), trimmed to the first quack
