import argparse, os, sys, threading, secrets, time
from pathlib import Path
from urllib.parse import urlsplit
import uvicorn
from .core import Windows
from .server import create_app
from .preview_indicator import PreviewIndicator

def main():
    p=argparse.ArgumentParser(); p.add_argument('--origin',action='append',default=[]); p.add_argument('--headless',action='store_true'); a=p.parse_args()
    origins={'http://127.0.0.1:8765','http://localhost:8765'}
    for origin in a.origin:
        u=urlsplit(origin)
        if u.scheme!='https' or not u.hostname or u.username or u.password or u.path or u.query or u.fragment: p.error('Use an exact HTTPS origin without trailing slash')
        origins.add(origin)
    root=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'DeskPilot'
    app=create_app(Windows(),root,origins,preview_indicator=PreviewIndicator())
    server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=8765,ws_max_size=131072,access_log=False))
    def renew():
        app.state.pairing.update(code=f'{secrets.randbelow(1000000):06d}',until=time.monotonic()+300)
        print('Pairing code (5 minutes):',app.state.pairing['code'],flush=True)
    renew(); print('Open http://127.0.0.1:8765 on PC. Phone origin:',a.origin or 'Not configured',flush=True)
    if a.headless: server.run(); return
    import pystray
    from PIL import Image,ImageDraw
    image=Image.new('RGB',(64,64),'#17243a'); d=ImageDraw.Draw(image); d.rounded_rectangle((13,8,51,48),radius=7,outline='white',width=4); d.line((32,48,32,57),fill='white',width=4)
    def pairing(icon,item):
        renew(); icon.notify('Code: '+app.state.pairing['code']+' (5 minutes)','DeskPilot pairing')
    def qr(icon,item):
        import qrcode
        url=a.origin[0] if a.origin else 'http://127.0.0.1:8765'
        path=root/'pair-url.png'; qrcode.make(url).save(path); os.startfile(path)
    def revoke(icon,item):
        # Execute revocation on the server event loop, including active cleanup.
        if hasattr(server,'desk_loop'): __import__('asyncio').run_coroutine_threadsafe(app.state.revoke_devices(),server.desk_loop)
    def control(icon, paused):
        if not hasattr(server,'desk_loop'):
            icon.notify('Server is not ready.','DeskPilot')
            return
        operation=app.state.pause_control() if paused else app.state.resume_control()
        future=__import__('asyncio').run_coroutine_threadsafe(operation,server.desk_loop)
        def finished(result):
            try: result.result()
            except Exception: icon.notify('Could not change remote input state.','DeskPilot')
            else: icon.notify('Remote input paused.' if paused else 'Remote input resumed.','DeskPilot')
        future.add_done_callback(finished)
    def stop(icon,item): server.should_exit=True; icon.stop()
    def run():
        import asyncio
        async def serve():
            server.desk_loop=asyncio.get_running_loop(); await server.serve()
        asyncio.run(serve())
    thread=threading.Thread(target=run,daemon=True); thread.start()
    icon=pystray.Icon('DeskPilot',image,'DeskPilot',menu=pystray.Menu(pystray.MenuItem('New pairing code',pairing),pystray.MenuItem('Show connection QR',qr),pystray.MenuItem('Open settings folder',lambda i,m:os.startfile(root)),pystray.MenuItem('Pause remote input',lambda i,m:control(i,True)),pystray.MenuItem('Resume remote input',lambda i,m:control(i,False)),pystray.MenuItem('Revoke all devices',revoke),pystray.MenuItem('Exit',stop)))
    try: icon.run()
    finally: server.should_exit=True; thread.join(timeout=5)
if __name__=='__main__': main()
