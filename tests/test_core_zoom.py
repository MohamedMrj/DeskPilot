import types, pytest
from deskpilot.core import Windows

def adapter(scroll_fails=False, release_fails=False):
    events=[]
    a=object.__new__(Windows)
    class K:
        def press(self,k): events.append(('press',k))
        def release(self,k):
            events.append(('release',k))
            if release_fails: raise RuntimeError('x')
    class M:
        def scroll(self,x,y):
            events.append(('scroll',x,y))
            if scroll_fails: raise RuntimeError('x')
    a.k,a.m=K(),M(); a.held_keys=set()
    a.keyboard=types.SimpleNamespace(Key=types.SimpleNamespace(ctrl='CTRL'))
    return a,events

def test_zoom_presses_scrolls_and_releases_ctrl():
    a,ev=adapter(); a.zoom(2)
    assert ev==[('press','CTRL'),('scroll',0,2),('release','CTRL')] and not a.held_keys

def test_zoom_releases_ctrl_when_scroll_fails():
    a,ev=adapter(scroll_fails=True)
    with pytest.raises(RuntimeError): a.zoom(1)
    assert ('release','CTRL') in ev and not a.held_keys

def test_zoom_reports_and_retains_stuck_ctrl():
    a,ev=adapter(release_fails=True)
    with pytest.raises(OSError): a.zoom(1)
    assert 'CTRL' in a.held_keys
