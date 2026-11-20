# Quack

Quack is a small desktop duck built with Tkinter. It sits above your desktop,
wanders between screen corners, and opens a dashboard for notifications,
to-do items, focus timers, and movement settings.

## Features

- Animated duck with idle, hover, notification, and movement states.
- Random corner-to-corner movement with direction-aware sprites.
- Configurable dwell time at each corner.
- Optional left-button drag repositioning.
- In-app and operating-system notifications for tasks and timers.
- To-do list, focus timers, and time-out timers.

## Requirements

- Python 3.10 or newer.
- Tkinter. It is usually bundled with Python on Windows and macOS. On
  Debian/Ubuntu, install it with `sudo apt install python3-tk` if needed.

## Setup

Clone the repository and enter the project directory:

```bash
git clone <repository-url>
cd Quack-the-shit
```

Create and activate a virtual environment:

```bash
python3 -m venv venv
source venv/bin/activate
```

On Windows PowerShell, activate it with:

```powershell
.\venv\Scripts\Activate.ps1
```

Install the development dependencies:

```bash
python -m pip install -r requirements.txt
```

## Run Quack

From the project root, run:

```bash
python main.py
```

The duck starts at the bottom-left of the available screen area. Close the
terminal with `Ctrl+C` to stop the app.

## Using the duck

- Hover over the duck to make it bounce. Automatic movement pauses while it
  is hovered.
- Click the duck to open the Quack dashboard.
- Open **Settings** in the dashboard to:
  - Set the time Quack waits at each corner in minutes and seconds.
  - Turn automatic corner movement on or off.
  - Enable left-button drag repositioning.
- When drag repositioning is enabled, click and hold the left mouse button on
  the duck, then drag it to a new position. A normal click without movement
  still opens the dashboard.
- Use the **To-do list** and **Timers & time outs** tabs to manage tasks,
  focus sessions, and breaks. Completing a task or timer creates a
  notification and triggers the duck's notification animation.

## Run tests

The tests run without a graphical display because they mock Tkinter widgets.

```bash
python -m pytest -q
```

## Platform notes

Quack uses a borderless, always-on-top Tk window. Windows supports the
transparent color used around the sprite. Some Linux Tk window managers do
not support color-key transparency, so the duck can appear with a dark square
background there.

System notifications use Windows toast notifications or Linux's `notify-send`.
On Debian/Ubuntu, install the latter with `sudo apt install libnotify-bin` if
it is not already available. Quack continues to run if desktop notifications
are unavailable.

## Project layout

```text
assets/                 Duck sprite sheet
src/visuals/            Animation and dashboard UI
src/utils/              Window and screen-area helpers
tests/                  Pytest test suite
main.py                 Application entry point
```

## Credits

The duck sprite is from [Ducky 2 by Caz Bee](https://caz-bee.itch.io/ducky-2).
