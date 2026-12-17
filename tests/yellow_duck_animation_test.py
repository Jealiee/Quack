import tkinter as tk
import ctypes
from ctypes import wintypes
from quack.yellow_duck_animate import YellowDuck


# gets work area - taskbar, bottom of that area is where taskbar starts (where the quack sits)
def get_work_area():
    rect = wintypes.RECT()
    ctypes.windll.user32.SystemParametersInfoW(48, 0, ctypes.byref(rect), 0)
    return rect.left, rect.top, rect.right, rect.bottom

# Run as module from terminal to avoid issues with relative paths
def main():
    root = tk.Tk()
    root.overrideredirect(True) # remove title bar and border
    root.attributes("-topmost", True) # keep the window on top of others
    root.attributes("-transparentcolor", "#010101") # this color will be treated as transparent, so the duck can appear to float
    root.config(bg="#010101")

    duck = YellowDuck(root)

    left, top, right, bottom = get_work_area()
    root.update_idletasks() # calculates window size
    w = duck.width # duck window size (includes headroom for the icon + hop)
    h = duck.height
    y = bottom - h #(ye ik we don't use it but it doesn't work without it)
    root.geometry(f"{w}x{h}+{left}+{bottom - h}") # places duck on the taskbar (left bottom corner)
    x=left
    step=2 #pixels per one move
    def walk ():
        nonlocal x, step
        if duck.current in ("walk","bounce_walk"):
            x+= step
            if x + w >= right:
                x=right -w 
                step=-step
            elif x <= left:
                x =left
                step =-step
                #duck.flip()
            root.geometry(f"+{x}+{y}")
        root.after(30,walk)
                
    duck.set_animation("idle")
    duck.start()
    walk()
    

    root.after(3000, duck.set_animation, "walk")
    root.after(6000, duck.set_animation, "bounce")
    root.after(9000, duck.set_animation, "bounce_walk")

    # demo of the external call: duck.react("exclamation") for notifications, duck.react("heart") for ok
    root.after(12000, duck.react, "exclamation")
    root.after(16000, duck.react, "heart")

    root.mainloop()


if __name__ == "__main__":
    main()
