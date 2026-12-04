"""A visible, fail-closed Windows indicator for an active screen preview."""
import gc
import queue
import threading


class PreviewIndicator:
    def __init__(self):
        self._stop = None
        self._thread = None

    def show(self):
        if self._thread is not None:
            raise RuntimeError('Screen preview indicator already exists')
        ready = queue.Queue(maxsize=1)
        stop = threading.Event()

        def display():
            root = None
            try:
                import tkinter as tk
                root = tk.Tk()
                root.title('DeskPilot screen preview')
                root.overrideredirect(True)
                root.attributes('-topmost', True)
                root.resizable(False, False)
                root.protocol('WM_DELETE_WINDOW', lambda: None)
                tk.Label(root, text='DeskPilot: screen preview active',
                         bg='#a51515', fg='white', font=('Segoe UI', 12, 'bold'),
                         padx=20, pady=12).pack()
                root.update_idletasks()
                root.geometry(f'+{max(0, root.winfo_screenwidth()-root.winfo_reqwidth()-20)}+20')
                root.deiconify()
                root.update()
                ready.put(None)
                def check():
                    if stop.is_set(): root.destroy()
                    else: root.after(100, check)
                root.after(100, check)
                root.mainloop()
            except Exception as exc:
                if ready.empty(): ready.put(exc)
            finally:
                if root:
                    try: root.destroy()
                    except Exception: pass
                # Tcl objects must be finalized on the thread that created them.
                root = None
                gc.collect()

        thread = threading.Thread(target=display, daemon=True)
        thread.start()
        try: result = ready.get(timeout=5)
        except queue.Empty:
            stop.set()
            raise RuntimeError('Screen preview indicator did not start')
        if result is not None:
            stop.set()
            raise RuntimeError('Screen preview indicator unavailable') from result
        self._stop, self._thread = stop, thread

    def is_visible(self):
        return bool(self._thread and self._thread.is_alive() and not self._stop.is_set())

    def hide(self):
        if self._stop:
            self._stop.set()
            self._thread.join(timeout=5)
            if self._thread.is_alive():
                raise RuntimeError('Screen preview indicator did not stop')
            self._stop = self._thread = None
