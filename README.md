# Quack

Quack is a Windows desktop duck that walks along the bottom of your screen. When the first reminder is ready, the duck hops and shows an exclamation mark. Click the duck to see what’s due, manage your to-do list, or change how often it reminds you to drink water and take a screen break.

## Run on Windows

You’ll need Python 3 with Tkinter and pip. Open PowerShell in the folder containing `requirements.txt`, install Pillow, and start Quack.

```powershell
py -m pip install -r requirements.txt
py -m quack
```

The duck appears near the taskbar. Click it to open the controls. Closing the controls keeps the duck running. Choose **Quit Quack** to exit.

## Add your first task

1. Click the duck, open **Tasks**, and choose **Add task**.
2. Enter a title and a local due date and time in `YYYY-MM-DD HH:MM` format.
3. Choose how many minutes before the due time to receive the reminder, then select **Save task**. For example, a task due at 15:00 with a 10-minute lead appears at 14:50.
4. When the duck alerts you, click it and select the task in **Reminders**. Choose **Complete** to finish it or **Snooze 10 min** to delay the alert. Snoozing keeps the original due time.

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
