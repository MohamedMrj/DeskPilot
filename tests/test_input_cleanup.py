import pytest
from deskpilot.core import Windows


def test_release_attempts_all_buttons_and_retains_failed_button():
    class Mouse:
        def __init__(self): self.released=[]
        def release(self, button):
            self.released.append(button)
            if button == 'left': raise OSError('simulated')
    adapter=Windows.__new__(Windows)
    adapter.m=Mouse(); adapter.held={'left','right'}; adapter.held_keys=set(); adapter.rx=1; adapter.ry=2
    with pytest.raises(OSError): adapter.release()
    assert set(adapter.m.released)=={'left','right'}
    assert adapter.held=={'left'}
    assert (adapter.rx,adapter.ry)==(0,0)


def test_chord_attempts_release_of_every_pressed_key():
    class Keyboard:
        def __init__(self): self.released=[]
        def press(self, key): pass
        def release(self, key):
            self.released.append(key)
            if key=='b': raise OSError('simulated')
    adapter=Windows.__new__(Windows); adapter.k=Keyboard(); adapter.key=lambda key:key; adapter.held_keys=set()
    with pytest.raises(OSError): adapter.chord(['a','b'])
    assert adapter.k.released==['b','a']
    assert adapter.held_keys=={'b'}
    adapter.held=set(); adapter.rx=adapter.ry=0
    with pytest.raises(OSError): adapter.release()
    assert adapter.k.released==['b','a','b']
