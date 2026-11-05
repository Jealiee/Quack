import tkinter as tk

class MainWindow(tk.Toplevel):
    def __init__(self, root):
        super().__init__(root)
        self.title("Quack")
        self.geometry("400x300")
        tk.Label(self, text="Hello!").pack()