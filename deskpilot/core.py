"""Local Windows adapter. Never imported on a non-Windows test host."""
import os, subprocess, sys, shutil
from pathlib import Path

class Windows:
    def __init__(self):
        if sys.platform != 'win32':
            raise RuntimeError('Windows interactive session required')
        from pynput import mouse, keyboard
        self.m, self.k = mouse.Controller(), keyboard.Controller()
        self.mouse, self.keyboard = mouse, keyboard
        self.held = set()
        self.held_keys = set()
        self.rx = self.ry = 0.0

    def button(self, name):
        if name not in ('left','right','middle','x1','x2'):
            raise ValueError('Unknown mouse button')
        return getattr(self.mouse.Button, name)

    def key(self, name):
        aliases = {'win':'cmd','ctrl':'ctrl','alt':'alt','shift':'shift','esc':'esc','enter':'enter','space':'space','backspace':'backspace','delete':'delete','tab':'tab','page_up':'page_up','page_down':'page_down','media_play_pause':'media_play_pause','media_next':'media_next','media_previous':'media_previous','media_volume_up':'media_volume_up','media_volume_down':'media_volume_down','media_volume_mute':'media_volume_mute'}
        if len(name)==1 and name.isascii() and name.isalnum(): return name.lower()
        if name in aliases or name in ('up','down','left','right','home','end') or name in {f'f{i}' for i in range(1,13)}:
            return getattr(self.keyboard.Key, aliases.get(name,name))
        raise ValueError('Unsupported key')

    def move(self,x,y):
        self.rx+=x; self.ry+=y
        a,b=int(self.rx),int(self.ry)
        self.rx-=a; self.ry-=b
        if a or b: self.m.move(a,b)

    def click(self,name,count=1): self.m.click(self.button(name),count)
    def scroll(self,x,y): self.m.scroll(x,y)
    def hold(self,name,down):
        b=self.button(name)
        if down and b not in self.held: self.m.press(b); self.held.add(b)
        elif not down and b in self.held: self.m.release(b); self.held.discard(b)
    def release(self):
        failures=[]
        for b in list(self.held):
            try: self.m.release(b)
            except Exception as exc: failures.append(exc)
            else: self.held.discard(b)
        for key in list(self.held_keys):
            try: self.k.release(key)
            except Exception as exc: failures.append(exc)
            else: self.held_keys.discard(key)
        self.rx=self.ry=0.0
        if failures: raise OSError('Failed to release one or more inputs') from failures[0]
    def chord(self, names):
        keys=[self.key(n) for n in names]; pressed=[]
        try:
            for k in keys: self.k.press(k); pressed.append(k); self.held_keys.add(k)
        finally:
            failures=[]
            for k in reversed(pressed):
                try: self.k.release(k)
                except Exception as exc: failures.append(exc)
                else: self.held_keys.discard(k)
            if failures: raise OSError('Failed to release one or more keys') from failures[0]
    def text(self,text): self.k.type(text)
    def clipboard(self,text=None):
        import pyperclip
        if text is None: return pyperclip.paste()[:20000]
        pyperclip.copy(text)
    def launch(self,path):
        # Only locally configured absolute executable paths; no arguments or shell.
        p=Path(path)
        if not p.is_absolute() or p.suffix.lower()!='.exe' or not p.is_file(): raise ValueError('Invalid configured executable')
        subprocess.Popen([str(p)],shell=False)
    def power(self,action):
        import ctypes
        if action=='lock':
            if not ctypes.windll.user32.LockWorkStation(): raise OSError('Lock failed')
        elif action=='sleep':
            if not ctypes.windll.powrprof.SetSuspendState(False,False,False): raise OSError('Sleep failed')
        elif action in ('shutdown','restart'):
            exe=Path(os.environ['SystemRoot'])/'System32'/'shutdown.exe'
            subprocess.Popen([str(exe),'/s' if action=='shutdown' else '/r','/t','0'],shell=False)
        else: raise ValueError('Unknown power action')
    def screenshot(self):
        from PIL import ImageGrab
        import io
        im=ImageGrab.grab(); im.thumbnail((1280,720)); out=io.BytesIO(); im.convert('RGB').save(out,'JPEG',quality=65); return out.getvalue()

def metrics():
    import psutil
    m=psutil.virtual_memory(); d=psutil.disk_usage(str(Path.home().anchor or '/'))
    gpu=temperature=None
    if sys.platform=='win32':
        # Optional NVIDIA readings; no shell, and only a system-installed binary.
        for path in (Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32'/'nvidia-smi.exe', Path(os.environ.get('ProgramFiles',r'C:\Program Files'))/'NVIDIA Corporation'/'NVSMI'/'nvidia-smi.exe'):
            if path.is_file():
                try:
                    r=subprocess.run([str(path),'--query-gpu=utilization.gpu,temperature.gpu','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=2,creationflags=subprocess.CREATE_NO_WINDOW,check=True)
                    gpu,temperature=map(float,r.stdout.splitlines()[0].split(','))
                except (OSError,ValueError,IndexError,subprocess.SubprocessError): pass
                break
    return {'cpu':psutil.cpu_percent(), 'ram':m.percent,'storage':d.percent,'gpu':gpu,'temperature':temperature}
