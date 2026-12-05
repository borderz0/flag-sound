import os
import sys
import traceback

os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.getcwd())


def tell(text):
    import tkinter
    from tkinter import messagebox
    root = tkinter.Tk()
    root.withdraw()
    messagebox.showerror('Flag Sound', text)


try:
    from flagsound.gui import main
except ModuleNotFoundError as e:
    tell(f'Something Flag Sound needs is not installed yet ({e.name}).\n\nOpen a terminal in this folder and run:\n\n'
         f'"{sys.executable.replace("pythonw", "python")}" -m pip install -r requirements.txt\n\nThen open start.pyw again.')
else:
    try:
        main()
    except Exception:
        tell('Flag Sound hit a problem:\n\n' + traceback.format_exc()[-900:])
