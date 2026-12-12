import tkinter as tk
from quack.yellow_duck_animate import TRANSPARENT, YellowDuck


def main():
    root = tk.Tk()
    root.overrideredirect(True)
    root.attributes("-topmost", True, "-transparentcolor", TRANSPARENT)
    root.configure(bg=TRANSPARENT)

    duck = YellowDuck(root)
    duck.set_animation("idle")
    duck.start()

    root.after(3000, duck.set_animation, "walk")
    root.after(6000, duck.set_animation, "bounce")
    root.after(9000, duck.set_animation, "bounce_walk")
    root.after(11000, duck.set_animation, "walk")

    # demo of the external call: duck.react("exclamation") for notifications, duck.react("heart") for ok
    root.after(12000, duck.react, "exclamation")
    root.after(16000, duck.react, "heart")

    root.mainloop()


if __name__ == "__main__":
    main()
