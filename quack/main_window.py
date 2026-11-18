import tkinter as tk

class MainWindow(tk.Toplevel):
    MIN_SCALE = 1
    MAX_SCALE = 6
    def __init__(self, root,on_scale_change, current_scale=3):
        super().__init__(root)

        self.title("Quack")
        self.geometry("400x300")

        self.size_slider = tk.Scale(
        self, from_=self.MIN_SCALE, to=self.MAX_SCALE,
        orient="horizontal", label="Duck size",
        command=lambda value: on_scale_change(int(value)),
        )
        self.size_slider.set(current_scale)
        self.size_slider.pack(fill="x", padx=10)
        
        tk.Label(self, text="Hello!").pack()
        tk.Button(self, text="Terminate", command=self.terminate).pack()

    def terminate(self):
        self.master.destroy()