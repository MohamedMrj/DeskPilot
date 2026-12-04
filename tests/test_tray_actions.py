import asyncio
from concurrent.futures import Future
from types import SimpleNamespace

from deskpilot.__main__ import submit_tray_action, tray_device_items, tray_permission_items


class Icon:
    def __init__(self): self.notifications=[]
    def notify(self,message,title): self.notifications.append((message,title))


async def action():
    pass


def test_tray_action_reports_success_only_after_completion(monkeypatch):
    future=Future(); icon=Icon(); server=SimpleNamespace(desk_loop=object())
    def schedule(coro,loop):
        coro.close()
        return future
    monkeypatch.setattr(asyncio,'run_coroutine_threadsafe',schedule)
    submit_tray_action(server,icon,action,'All devices revoked.')
    assert icon.notifications==[]
    future.set_result(None)
    assert icon.notifications==[('All devices revoked.','DeskPilot')]


def test_tray_action_reports_failure_without_exception_details(monkeypatch):
    future=Future(); icon=Icon(); server=SimpleNamespace(desk_loop=object())
    def schedule(coro,loop):
        coro.close()
        return future
    monkeypatch.setattr(asyncio,'run_coroutine_threadsafe',schedule)
    submit_tray_action(server,icon,action,'All devices revoked.')
    future.set_exception(OSError('private filesystem details'))
    assert icon.notifications==[('Action failed. Check the companion and try again.','DeskPilot')]


def test_tray_action_handles_unavailable_or_closed_loop(monkeypatch):
    icon=Icon(); called=[]
    submit_tray_action(SimpleNamespace(),icon,lambda:called.append(True),'Done')
    assert called==[]
    def schedule(coro,loop): raise RuntimeError('loop closed')
    monkeypatch.setattr(asyncio,'run_coroutine_threadsafe',schedule)
    submit_tray_action(SimpleNamespace(desk_loop=object()),icon,action,'Done')
    assert icon.notifications==[('Server is not ready.','DeskPilot')]*2


def test_tray_device_list_revokes_only_selected_device(monkeypatch):
    revoked=[]
    async def list_devices(): return [('first-hash','Phone & tablet',{}),('second-hash','Other\nphone',{})]
    async def revoke_devices(key): revoked.append(key)
    app=SimpleNamespace(state=SimpleNamespace(list_devices=list_devices,revoke_devices=revoke_devices))
    server=SimpleNamespace(desk_loop=object()); icon=Icon()
    def schedule(coro,loop):
        future=Future()
        try: future.set_result(asyncio.run(coro))
        except Exception as exc: future.set_exception(exc)
        return future
    monkeypatch.setattr(asyncio,'run_coroutine_threadsafe',schedule)
    def item(text,action,enabled=True): return SimpleNamespace(text=text,action=action,enabled=enabled)
    items=tray_device_items(server,app,item)
    assert [entry.text for entry in items]==['1. Phone && tablet','2. Otherphone']
    assert all('hash' not in entry.text for entry in items)
    items[1].action(icon,None)
    assert revoked==['second-hash']
    assert icon.notifications==[('Device revoked. Refresh the device list.','DeskPilot')]


def test_tray_device_list_handles_unavailable_server():
    def item(text,action,enabled=True): return SimpleNamespace(text=text,action=action,enabled=enabled)
    items=tray_device_items(SimpleNamespace(),None,item)
    assert len(items)==1 and items[0].text=='Device list unavailable' and not items[0].enabled


def test_tray_permission_menu_toggles_only_selected_device_and_capability(monkeypatch):
    changed=[]
    async def list_devices(): return [('first-hash','Phone',{'power':True,'files':False})]
    async def set_capability(key,capability,enabled): changed.append((key,capability,enabled))
    app=SimpleNamespace(state=SimpleNamespace(list_devices=list_devices,set_device_capability=set_capability))
    server=SimpleNamespace(desk_loop=object()); icon=Icon()
    def schedule(coro,loop):
        future=Future()
        try: future.set_result(asyncio.run(coro))
        except Exception as exc: future.set_exception(exc)
        return future
    monkeypatch.setattr(asyncio,'run_coroutine_threadsafe',schedule)
    def item(text,action,enabled=True,checked=None): return SimpleNamespace(text=text,action=action,enabled=enabled,checked=checked)
    items=tray_permission_items(server,app,item,lambda *choices:list(choices))
    assert len(items)==1 and 'hash' not in items[0].text
    choices=items[0].action
    power=next(choice for choice in choices if choice.text=='Power controls (granted)')
    files=next(choice for choice in choices if choice.text=='File transfer (not granted)')
    next(choice for choice in files.action if choice.text=='Grant').action(icon,None)
    next(choice for choice in power.action if choice.text=='Remove grant').action(icon,None)
    assert changed==[('first-hash','files',True),('first-hash','power',False)]
    assert icon.notifications==[('Device permission updated. Check PC settings and refresh the device list.','DeskPilot')]*2
