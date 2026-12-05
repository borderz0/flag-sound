import os
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

if __package__:
    from . import flags, video
else:
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from flagsound import flags, video


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Flag Sound')
        self.geometry('560x560')
        self.minsize(480, 480)
        self.items = sorted(((n, c) for c, n in flags.NAMES.items()), key=lambda x: x[0])
        pad = dict(padx=10, pady=4)

        top = ttk.Frame(self)
        top.pack(fill='x', **pad)
        ttk.Label(top, text='Search').pack(side='left')
        self.q = tk.StringVar()
        self.q.trace_add('write', lambda *_: self.refill())
        ttk.Entry(top, textvariable=self.q).pack(side='left', fill='x', expand=True, padx=6)

        lists = ttk.Frame(self)
        lists.pack(fill='both', expand=True, **pad)
        self.all = tk.Listbox(lists, exportselection=False)
        self.all.pack(side='left', fill='both', expand=True)
        self.all.bind('<Double-Button-1>', lambda e: self.add())
        mid = ttk.Frame(lists)
        mid.pack(side='left', padx=6)
        ttk.Button(mid, text='Add >', command=self.add).pack(pady=2)
        ttk.Button(mid, text='Add local flag...', command=self.add_local).pack(pady=2)
        ttk.Button(mid, text='< Remove', command=self.remove).pack(pady=2)
        ttk.Button(mid, text='Up', command=lambda: self.move(-1)).pack(pady=2)
        ttk.Button(mid, text='Down', command=lambda: self.move(1)).pack(pady=2)
        self.chosen = tk.Listbox(lists, exportselection=False)
        self.chosen.pack(side='left', fill='both', expand=True)
        self.codes = []
        self.images = {}

        opts = ttk.Frame(self)
        opts.pack(fill='x', **pad)
        self.mode = tk.StringVar(value='trace')
        ttk.Radiobutton(opts, text='Trace (flag is drawn)', variable=self.mode, value='trace').grid(row=0, column=0, sticky='w')
        ttk.Radiobutton(opts, text='Guess (hidden, then revealed)', variable=self.mode, value='guess').grid(row=0, column=1, sticky='w')
        ttk.Label(opts, text='Title').grid(row=1, column=0, sticky='w')
        self.title_v = tk.StringVar()
        ttk.Entry(opts, textvariable=self.title_v).grid(row=1, column=1, sticky='ew')
        ttk.Label(opts, text='Watermark').grid(row=2, column=0, sticky='w')
        self.wm = tk.StringVar()
        ttk.Entry(opts, textvariable=self.wm).grid(row=2, column=1, sticky='ew')
        ttk.Label(opts, text='Seconds per flag').grid(row=3, column=0, sticky='w')
        self.draw = tk.DoubleVar(value=4.6)
        ttk.Spinbox(opts, from_=2, to=20, increment=0.5, textvariable=self.draw, width=6).grid(row=3, column=1, sticky='w')
        opts.columnconfigure(1, weight=1)

        bottom = ttk.Frame(self)
        bottom.pack(fill='x', **pad)
        self.bar = ttk.Progressbar(bottom, maximum=1.0)
        self.bar.pack(fill='x', pady=4)
        self.go = ttk.Button(bottom, text='Make video', command=self.start)
        self.go.pack()
        self.status = tk.StringVar(value='Pick some flags (or add your own image), then press Make video.')
        ttk.Label(bottom, textvariable=self.status).pack(pady=4)
        self.refill()

    def refill(self):
        q = self.q.get().lower()
        self.view = [(n, c) for n, c in self.items if q in n.lower() or q == c]
        self.all.delete(0, 'end')
        for n, c in self.view:
            self.all.insert('end', f'{n}  ({c})')

    def add(self):
        for i in self.all.curselection():
            c = self.view[i][1]
            if c not in self.codes:
                self.codes.append(c)
        self.redraw()

    def add_local(self):
        paths = filedialog.askopenfilenames(title='Choose flag images',
                                            filetypes=[('Images', '*.png *.jpg *.jpeg *.webp *.bmp *.gif'), ('All files', '*.*')])
        for path in paths:
            stem = os.path.splitext(os.path.basename(path))[0]
            name = simpledialog.askstring('Flag Sound', 'Name to show for this flag:', initialvalue=stem, parent=self)
            if name is None:
                continue
            n = 1
            while f'local{n}' in self.images:
                n += 1
            code = f'local{n}'
            self.images[code] = path
            flags.NAMES[code] = name.strip() or stem
            self.codes.append(code)
        self.redraw()

    def remove(self):
        for i in reversed(self.chosen.curselection()):
            self.images.pop(self.codes.pop(i), None)
        self.redraw()

    def move(self, step):
        sel = self.chosen.curselection()
        if not sel:
            return
        i = sel[0]
        j = i + step
        if 0 <= j < len(self.codes):
            self.codes[i], self.codes[j] = self.codes[j], self.codes[i]
            self.redraw()
            self.chosen.selection_set(j)

    def redraw(self):
        self.chosen.delete(0, 'end')
        for c in self.codes:
            self.chosen.insert('end', flags.NAMES.get(c, c) + ('  (your image)' if c in self.images else ''))

    def start(self):
        if not self.codes:
            messagebox.showinfo('Flag Sound', 'Add at least one flag first.')
            return
        out = filedialog.asksaveasfilename(defaultextension='.mp4', filetypes=[('MP4 video', '*.mp4')],
                                           initialfile=f'flagsound_{"_".join(self.codes[:5])}.mp4')
        if not out:
            return
        self.go.state(['disabled'])
        self.status.set('Rendering... (the first run downloads the flag images)')
        threading.Thread(target=self.work, args=(out,), daemon=True).start()

    def work(self, out):
        try:
            video.render(list(self.codes), out, self.mode.get(), self.title_v.get() or None, self.wm.get(),
                          float(self.draw.get()), progress=lambda p: self.after(0, self.bar.configure, {'value': p}),
                          images=dict(self.images))
            self.after(0, self.finish, f'Saved {os.path.basename(out)}', out)
        except Exception as e:
            self.after(0, self.finish, f'Error: {e}', None)

    def finish(self, msg, out):
        self.go.state(['!disabled'])
        self.status.set(msg)
        if out and messagebox.askyesno('Flag Sound', 'Done! Open the video?'):
            try:
                os.startfile(out)
            except AttributeError:
                import subprocess, sys
                subprocess.Popen(['open' if sys.platform == 'darwin' else 'xdg-open', out])


def main():
    App().mainloop()


if __name__ == '__main__':
    main()
