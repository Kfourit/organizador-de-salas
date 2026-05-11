import tkinter as tk
import db
from ui import App


def main():
    db.init_db()
    root = tk.Tk()
    root.title("Organizador de Supervisão de Provas")
    root.geometry("1200x720")
    root.minsize(960, 600)
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
