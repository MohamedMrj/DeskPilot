import argparse, asyncio, ipaddress, os, re, sys, threading, secrets, time
from pathlib import Path
from urllib.parse import urlsplit
import uvicorn
from .core import Windows
from .server import create_app
from .preview_indicator import PreviewIndicator

def submit_tray_action(server, icon, action, success_message):
    """Run a server action and report its result without exposing details."""
    loop=getattr(server,'desk_loop',None)
    if loop is None:
        icon.notify('Server is not ready.','DeskPilot')
        return
    operation=action()
    try: future=asyncio.run_coroutine_threadsafe(operation,loop)
    except RuntimeError:
        operation.close()
        icon.notify('Server is not ready.','DeskPilot')
        return
    def finished(result):
        try: result.result()
        except Exception: icon.notify('Action failed. Check the companion and try again.','DeskPilot')
        else: icon.notify(success_message,'DeskPilot')
    future.add_done_callback(finished)

def tray_devices(server,app):
    loop=getattr(server,'desk_loop',None)
    if loop is None: return None
    operation=app.state.list_devices()
    try: future=asyncio.run_coroutine_threadsafe(operation,loop)
    except RuntimeError:
        operation.close()
        return None
    try: return future.result(timeout=1)
    except Exception:
        future.cancel()
        return None

def tray_label(number,name):
    label=''.join(c for c in name if c.isprintable()).strip()[:40] if isinstance(name,str) else ''
    return f'{number}. '+(label or 'Unnamed device').replace('&','&&')

def tray_device_items(server, app, menu_item):
    """Build local revoke actions without exposing device token hashes."""
    devices=tray_devices(server,app)
    if devices is None: return [menu_item('Device list unavailable',None,enabled=False)]
    if not devices: return [menu_item('No paired devices',None,enabled=False)]
    def revoke_action(key):
        def action(icon,item):
            submit_tray_action(server,icon,lambda:app.state.revoke_devices(key),
                               'Device revoked. Refresh the device list.')
        return action
    items=[]
    for number,(key,name,grants) in enumerate(devices,1):
        items.append(menu_item(tray_label(number,name),revoke_action(key)))
    return items

def tray_permission_items(server,app,menu_item,menu):
    devices=tray_devices(server,app)
    if devices is None: return [menu_item('Device list unavailable',None,enabled=False)]
    if not devices: return [menu_item('No paired devices',None,enabled=False)]
    def permission_action(key,capability,enabled):
        def action(icon,item):
            submit_tray_action(server,icon,lambda:app.state.set_device_capability(key,capability,enabled),
                               'Device permission updated. Check PC settings and refresh the device list.')
        return action
    items=[]
    for number,(key,name,grants) in enumerate(devices,1):
        choices=[menu_item('PC setting must also be enabled',None,enabled=False)]
        for capability,label in [('clipboard','Clipboard'),('screen','Screen preview'),('files','File transfer'),('windows','App switcher (window titles)'),('power','Power controls')]:
            enabled=grants.get(capability) is True
            actions=menu(menu_item('Grant',permission_action(key,capability,True)),
                         menu_item('Remove grant',permission_action(key,capability,False)))
            choices.append(menu_item(f'{label} ({"granted" if enabled else "not granted"})',actions))
        items.append(menu_item(tray_label(number,name),menu(*choices)))
    return items

def canonical_https_origin(origin):
    """Validate an HTTPS origin and match the browser's usual serialization."""
    if not origin or any(c.isspace() or ord(c)<32 or ord(c)==127 for c in origin):
        raise ValueError('Invalid HTTPS origin')
    try:
        parsed=urlsplit(origin)
        host=parsed.hostname
        port=parsed.port
    except ValueError as exc:
        raise ValueError('Invalid HTTPS origin') from exc
    if (parsed.scheme!='https' or not host or parsed.username is not None or
        parsed.password is not None or parsed.path or parsed.query or parsed.fragment or
        '?' in origin or '#' in origin or parsed.netloc.endswith(':') or port==0):
        raise ValueError('Use an exact HTTPS origin without a path or credentials')
    if ':' in host:
        try: host='['+ipaddress.IPv6Address(host).compressed+']'
        except ValueError as exc: raise ValueError('Invalid IPv6 host') from exc
        if '%' in host: raise ValueError('IPv6 scope identifiers are not supported')
    else:
        if not host.isascii() or len(host)>253 or not all(re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',label) for label in host.split('.')):
            raise ValueError('Invalid HTTPS hostname')
        if re.fullmatch(r'[0-9.]+',host):
            try: host=str(ipaddress.IPv4Address(host))
            except ValueError as exc: raise ValueError('Invalid IPv4 host') from exc
    return 'https://'+host+(f':{port}' if port not in (None,443) else '')

def main():
    p=argparse.ArgumentParser(); p.add_argument('--origin',action='append',default=[]); p.add_argument('--headless',action='store_true'); p.add_argument('--show-qr',action='store_true',help='open the one-time pairing QR when the tray starts'); a=p.parse_args()
    origins={'http://127.0.0.1:8765','http://localhost:8765'}
    try: a.origin=[canonical_https_origin(origin) for origin in a.origin]
    except ValueError as exc: p.error(str(exc))
    origins.update(a.origin)
    root=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'DeskPilot'
    app=create_app(Windows(),root,origins,preview_indicator=PreviewIndicator())
    server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=8765,ws_max_size=131072,access_log=False))
    def renew():
        app.state.pairing.update(code=f'{secrets.randbelow(1000000):06d}',until=time.monotonic()+300)
        if a.headless: print('Pairing code (5 minutes):',app.state.pairing['code'],flush=True)
    if a.headless: renew()
    else: app.state.pairing.update(code='',until=0)  # no code is printed in tray mode; use the tray's New pairing code
    print('Open http://127.0.0.1:8765 on PC. Phone origin:',a.origin or 'Not configured',flush=True)
    if not a.headless: print('To pair, choose "New pairing code" from the DeskPilot tray icon.',flush=True)
    if a.headless: server.run(); return
    import pystray
    from PIL import Image
    try: image=Image.open(Path(__file__).parent/'web'/'icon.png').convert('RGBA').resize((64,64))
    except OSError: image=Image.new('RGB',(64,64),'#2563eb')
    def pairing(icon,item):
        renew(); icon.notify('Code: '+app.state.pairing['code']+' (5 minutes)','DeskPilot pairing')
    qr_cleanup=[]
    for stale in ('pair-qr.png','pair-url.png'):
        try: (root/stale).unlink(missing_ok=True)
        except OSError: pass
    def clear_qr():
        while qr_cleanup: qr_cleanup.pop()()
    def qr(icon,item):
        if not a.origin:
            icon.notify('Start DeskPilot with --origin (your HTTPS address) to pair a phone by QR.','DeskPilot'); return
        from .pairing_qr import pair_url,write_qr,open_image
        clear_qr()
        try:
            path=root/'pair-qr.png'
            qr_cleanup.append(write_qr(path,pair_url(a.origin[0],app.state.new_ticket())))
            open_image(path)
        except Exception: icon.notify('Could not create the pairing QR code.','DeskPilot')
        else: icon.notify('Scan the QR with your phone camera within 5 minutes. Close the image afterwards.','DeskPilot')
    def revoke(icon,item):
        submit_tray_action(server,icon,app.state.revoke_devices,'All devices revoked.')
    def control(icon, paused):
        submit_tray_action(server,icon,app.state.pause_control if paused else app.state.resume_control,
                           'Remote input paused.' if paused else 'Remote input resumed.')
    def stop(icon,item): server.should_exit=True; icon.stop()
    def run():
        async def serve():
            server.desk_loop=asyncio.get_running_loop(); await server.serve()
        asyncio.run(serve())
    thread=threading.Thread(target=run,daemon=True); thread.start()
    icon=pystray.Icon('DeskPilot',image,'DeskPilot',menu=pystray.Menu(pystray.MenuItem('New pairing code',pairing),pystray.MenuItem('Pair phone with QR',qr),pystray.MenuItem('Open settings folder',lambda i,m:os.startfile(root)),pystray.MenuItem('Pause remote input',lambda i,m:control(i,True)),pystray.MenuItem('Resume remote input',lambda i,m:control(i,False)),pystray.MenuItem('Revoke a device',pystray.Menu(lambda:tray_device_items(server,app,pystray.MenuItem))),pystray.MenuItem('Device permissions',pystray.Menu(lambda:tray_permission_items(server,app,pystray.MenuItem,pystray.Menu))),pystray.MenuItem('Refresh device list',lambda i,m:None),pystray.MenuItem('Revoke all devices',revoke),pystray.MenuItem('Exit',stop)))
    def ready(icon):
        icon.visible=True
        if a.show_qr: qr(icon,None)
    try: icon.run(setup=ready)
    finally: clear_qr(); server.should_exit=True; thread.join(timeout=5)
if __name__=='__main__': main()
