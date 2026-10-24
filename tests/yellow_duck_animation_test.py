import tkinter as tk
from yellow_duck_animate import YellowDuck


def main():
    root = tk.Tk()
    duck = YellowDuck(root)

    duck.set_animation("idle")
    duck.start()

    root.after(3000, duck.set_animation, "walk")
    root.after(6000, duck.set_animation, "bounce")
    root.after(9000, duck.set_animation, "bounce_walk")

    root.mainloop()


if __name__ == "__main__":
    main()
