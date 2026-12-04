import asyncio, hashlib, hmac, json, math, os, re, secrets, stat, time
import anyio
from pathlib import Path
from collections import deque
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request, HTTPException
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from .core import metrics
from .authorized_response import AuthorizedFileResponse

WEB=Path(__file__).parent/'web'
MAX_FILE=25*1024*1024
MAX_TRANSFER_TOTAL=250*1024*1024
UPLOAD_IDLE_TIMEOUT=15
UPLOAD_TOTAL_TIMEOUT=120
MAX_SOCKET_CONNECTIONS=8
MAX_AUTH_MESSAGE=1024
TOKEN_LIFETIME=30*24*60*60
METRICS_CACHE_SECONDS=4
class Pair(BaseModel):
    code: str=Field(pattern=r'^[0-9]{6}$')
    name: str=Field(min_length=1,max_length=60)

def create_app(adapter, directory, origins, *, clock=time.monotonic, wallclock=time.time, preview_indicator=None):
    root=Path(directory); root.mkdir(parents=True,exist_ok=True)
    statefile=root/'devices.json'; configfile=root/'config.json'
    defaults={'launcher':{},'power':False,'clipboard':False,'screen':False,'files':False}
    if not configfile.exists(): configfile.write_text(json.dumps(defaults,indent=2),encoding='utf-8')
    config={**defaults,**json.loads(configfile.read_text(encoding='utf-8'))}
    devices=json.loads(statefile.read_text(encoding='utf-8')) if statefile.exists() else {}
    def save():
        tmp=statefile.with_suffix('.tmp'); tmp.write_text(json.dumps(devices,indent=2),encoding='utf-8'); tmp.replace(statefile)
    code=secrets.randbelow(1000000); pairing={'code':f'{code:06d}','until':clock()+300}; attempts=deque()
    app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
    app.state.pairing=pairing; app.state.devices=devices
    app.state.origins=origins; active=None; socket_count=0; control_paused=False; cleanup_required=False; guard=asyncio.Lock(); preview_lock=asyncio.Lock()
    metrics_lock=asyncio.Lock(); metrics_cache={'value':None,'expires':0.0}; upload_lock=asyncio.Lock()
    def allowed(origin): return origin in origins
    def allowed_host(host):
        return host.lower() in ({o.split('://',1)[1].lower() for o in origins} | {'127.0.0.1:8765','localhost:8765'})
    def digest(token): return hashlib.sha256(token.encode()).hexdigest()
    def valid(token):
        if not isinstance(token,str) or len(token)>128: return False
        record=devices.get(digest(token))
        if not isinstance(record,dict): return False
        created=record.get('created')
        if type(created) not in (int,float) or not math.isfinite(created): return False
        age=wallclock()-created
        return 0<=age<TOKEN_LIFETIME
    def auth(req):
        if not allowed(req.headers.get('origin')) and req.headers.get('origin') is not None: raise HTTPException(403,'Origin denied')
        token=req.headers.get('authorization','').removeprefix('Bearer ')
        if not valid(token): raise HTTPException(401,'Pair first')
        return token
    async def revoke_devices(token_hash=None):
        # All mutations and session transitions happen on the server event loop.
        async with guard:
            previous=devices.copy()
            if token_hash is None: devices.clear()
            else: devices.pop(token_hash,None)
            try: save()
            except OSError:
                devices.clear(); devices.update(previous)
                raise
            session=active if active and (token_hash is None or active['token_hash']==token_hash) else None
            if session: session['revoked'].set()
        if session: await session['stopped'].wait()
    app.state.revoke_devices=revoke_devices
    async def pause_control():
        nonlocal control_paused
        async with guard:
            control_paused=True
            session=active
            if session: session['revoked'].set()
        if session: await session['stopped'].wait()
    async def resume_control():
        nonlocal control_paused
        async with guard: control_paused=False
    app.state.pause_control=pause_control
    app.state.resume_control=resume_control
    @app.middleware('http')
    async def headers(req, call_next):
        # Require a known external host; forwarded headers are not used for trust.
        if not allowed_host(req.headers.get('host','')):
            return Response('Unknown host',status_code=403)
        res=await call_next(req)
        res.headers['X-Content-Type-Options']='nosniff'; res.headers['Referrer-Policy']='no-referrer'
        res.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' blob: data:; connect-src 'self' "+" ".join(o.replace("https://","wss://").replace("http://","ws://") for o in sorted(origins))+"; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
        res.headers['Cache-Control']='no-store' if req.url.path.startswith('/api') else 'no-cache'
        return res
    @app.post('/api/pair')
    async def pair(req:Request,p:Pair):
        if not allowed(req.headers.get('origin')): raise HTTPException(403,'Origin denied')
        now=clock()
        while attempts and now-attempts[0]>300: attempts.popleft()
        if len(attempts)>=5: raise HTTPException(429,'Too many attempts; wait or restart locally')
        attempts.append(now)
        if now>pairing['until'] or not hmac.compare_digest(p.code,pairing['code']): raise HTTPException(401,'Invalid or expired code')
        token=secrets.token_urlsafe(32); devices[digest(token)]={'name':p.name,'created':wallclock()}; save(); pairing['until']=0; pairing['code']=''; attempts.clear()
        return {'token':token}
    @app.post('/api/unpair')
    async def unpair(req:Request):
        token=auth(req); await revoke_devices(digest(token)); return {'ok':True}
    @app.get('/api/status')
    async def status(req:Request):
        auth(req); caps={k:bool(config[k]) for k in ('power','clipboard','screen','files')}; caps['screen'] = caps['screen'] and preview_indicator is not None
        async with metrics_lock:
            if metrics_cache['value'] is None or clock()>=metrics_cache['expires']:
                # The worker cannot be cancelled; finish it before releasing the
                # lock so a cancelled request cannot start duplicate GPU queries.
                sample=asyncio.create_task(asyncio.to_thread(metrics))
                try: result=await asyncio.shield(sample)
                except asyncio.CancelledError:
                    await sample
                    raise
                metrics_cache.update(value=result,expires=clock()+METRICS_CACHE_SECONDS)
            result=metrics_cache['value']
        # Authorization may have changed while a slow sample was running.
        auth(req)
        return {'metrics':result,'capabilities':caps,'launcher':list(config['launcher'])}
    def preview_session(token):
        if not config['screen'] or preview_indicator is None: raise HTTPException(403,'Screen preview unavailable locally')
        if not active or active['token_hash']!=digest(token) or active['revoked'].is_set() or active['closing']: raise HTTPException(403,'Active controller session required')
        return active
    async def stop_preview(session):
        async with preview_lock:
            if session.get('preview'):
                session['preview']=False
                await asyncio.to_thread(preview_indicator.hide)
    @app.post('/api/screen/start')
    async def start_screen(req:Request):
        token=auth(req)
        async with preview_lock:
            session=preview_session(token)
            if not session['preview']:
                opening=asyncio.create_task(asyncio.to_thread(preview_indicator.show))
                try: await asyncio.shield(opening)
                except asyncio.CancelledError:
                    try:
                        await opening
                        await asyncio.to_thread(preview_indicator.hide)
                    finally: raise
                except Exception: raise HTTPException(503,'Screen preview indicator unavailable')
                if active is not session or session['revoked'].is_set() or session['closing'] or not valid(token):
                    await asyncio.to_thread(preview_indicator.hide)
                    raise HTTPException(403,'Controller session ended')
                session['preview']=True
        return {'ok':True}
    @app.post('/api/screen/stop')
    async def end_screen(req:Request):
        token=auth(req); session=preview_session(token)
        await stop_preview(session)
        return {'ok':True}
    @app.get('/api/screen')
    async def screen(req:Request):
        token=auth(req)
        async with preview_lock:
            session=preview_session(token)
            if not session['preview']: raise HTTPException(403,'Start screen preview first')
            if not preview_indicator.is_visible():
                session['preview']=False
                await asyncio.to_thread(preview_indicator.hide)
                raise HTTPException(503,'Screen preview indicator unavailable')
            capture=asyncio.create_task(asyncio.to_thread(adapter.screenshot))
            try: picture=await asyncio.shield(capture)
            except asyncio.CancelledError:
                # The worker cannot be cancelled; keep the indicator until it finishes.
                await capture
                raise
            except Exception:
                session['preview']=False
                await asyncio.to_thread(preview_indicator.hide)
                raise HTTPException(503,'Screen capture failed')
            if active is not session or session['revoked'].is_set() or session['closing'] or not valid(token): raise HTTPException(403,'Controller session ended')
            if not preview_indicator.is_visible():
                session['preview']=False
                await asyncio.to_thread(preview_indicator.hide)
                raise HTTPException(503,'Screen preview indicator unavailable')
            return Response(picture,media_type='image/jpeg')
    def is_reparse(path):
        try: info=path.lstat()
        except FileNotFoundError: return False
        return stat.S_ISLNK(info.st_mode) or bool(getattr(info,'st_file_attributes',0) & 0x400)
    def filedir():
        if not config['files']: raise HTTPException(403,'Files disabled locally')
        p=root/'transfers'
        if is_reparse(p): raise HTTPException(403,'Unsafe transfer directory')
        try: p.mkdir(exist_ok=True)
        except FileExistsError: raise HTTPException(403,'Unsafe transfer directory')
        if is_reparse(p) or not p.is_dir() or p.resolve()!=root.resolve()/'transfers': raise HTTPException(403,'Unsafe transfer directory')
        return p.resolve()
    def filename(name):
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._ -]{0,100}',name) or name.endswith(('.', ' ')) or name.split('.')[0].upper() in {'CON','PRN','AUX','NUL',*[f'COM{i}' for i in range(1,10)],*[f'LPT{i}' for i in range(1,10)]}: raise HTTPException(400,'Unsafe filename')
        p=filedir()/name
        if is_reparse(p) or p.resolve().parent!=filedir(): raise HTTPException(400,'Unsafe path')
        return p
    @app.get('/api/files')
    async def files(req:Request):
        auth(req); return [p.name for p in filedir().iterdir() if not p.name.startswith('.') and not is_reparse(p) and p.is_file()]
    def transfer_usage(directory):
        total=0
        with os.scandir(directory) as entries:
            for entry in entries:
                try: info=entry.stat(follow_symlinks=False)
                except FileNotFoundError: continue
                if stat.S_ISREG(info.st_mode) and not (getattr(info,'st_file_attributes',0) & 0x400):
                    total+=info.st_size
        return total
    @app.put('/api/files/{name}')
    async def upload(name:str,req:Request):
        auth(req); p=filename(name)
        if upload_lock.locked(): raise HTTPException(429,'Another upload is in progress')
        async with upload_lock:
            auth(req)
            if p.exists(): raise HTTPException(409,'File already exists')
            existing=transfer_usage(p.parent); total=0
            if existing>MAX_TRANSFER_TOTAL: raise HTTPException(413,'Transfer folder quota exceeded')
            tmp=p.parent/('.'+secrets.token_hex(16)+'.part')
            try:
                with tmp.open('xb') as f:
                    stream=req.stream(); loop=asyncio.get_running_loop(); deadline=loop.time()+UPLOAD_TOTAL_TIMEOUT
                    while True:
                        remaining=deadline-loop.time()
                        if remaining<=0: raise HTTPException(408,'Upload timed out')
                        try: chunk=await asyncio.wait_for(anext(stream),timeout=min(UPLOAD_IDLE_TIMEOUT,remaining))
                        except StopAsyncIteration: break
                        except asyncio.TimeoutError: raise HTTPException(408,'Upload timed out')
                        auth(req)
                        total+=len(chunk)
                        if total>MAX_FILE: raise HTTPException(413,'25 MiB limit')
                        if existing+total>MAX_TRANSFER_TOTAL: raise HTTPException(413,'Transfer folder quota exceeded')
                        f.write(chunk)
                if loop.time()>=deadline: raise HTTPException(408,'Upload timed out')
                auth(req)
                try: os.link(tmp,p)
                except FileExistsError: raise HTTPException(409,'File already exists')
            finally: tmp.unlink(missing_ok=True)
        return {'ok':True}
    @app.get('/api/files/{name}')
    async def download(name:str,req:Request):
        token=auth(req); p=filename(name)
        if not p.is_file(): raise HTTPException(404)
        return AuthorizedFileResponse(p,filename=p.name,media_type='application/octet-stream',authorized=lambda:valid(token))
    def num(value,limit):
        if type(value) not in (int,float) or not math.isfinite(value) or abs(value)>limit: raise ValueError('Invalid numeric input')
        return value
    def text(value,limit=4000):
        if not isinstance(value,str) or len(value)>limit: raise ValueError('Invalid text')
        return value
    def dispatch(msg):
        t=msg.get('type')
        if t=='move': adapter.move(num(msg.get('x'),500),num(msg.get('y'),500))
        elif t=='click':
            count=msg.get('count',1)
            if type(count)!=int or count not in (1,2): raise ValueError('Invalid click count')
            adapter.click(msg.get('button','left'),count)
        elif t=='hold':
            if type(msg.get('down'))!=bool: raise ValueError('Invalid hold')
            adapter.hold(msg.get('button','left'),msg['down'])
        elif t=='scroll': adapter.scroll(int(num(msg.get('x',0),20)),int(num(msg.get('y',0),20)))
        elif t=='keys':
            keys=msg.get('keys')
            if not isinstance(keys,list) or not 1<=len(keys)<=4 or any(not isinstance(k,str) or len(k)>30 for k in keys): raise ValueError('Invalid chord')
            adapter.chord(keys)
        elif t=='text': adapter.text(text(msg.get('text')))
        elif t=='release': adapter.release()
        elif t=='clipboard_set' and config['clipboard']: adapter.clipboard(text(msg.get('text'),20000))
        elif t=='clipboard_get' and config['clipboard']: return {'type':'clipboard','text':adapter.clipboard()}
        elif t=='launch' and msg.get('name') in config['launcher']: adapter.launch(config['launcher'][msg['name']])
        elif t=='ping': return {'type':'pong','id':msg.get('id')}
        else: raise ValueError('Unsupported or disabled command')
    async def ws_session(w:WebSocket):
        nonlocal active, cleanup_required
        await w.accept(); owns=False; pending=None; session=None
        try:
            raw=await asyncio.wait_for(w.receive_text(),5)
            if len(raw.encode('utf-8'))>MAX_AUTH_MESSAGE: await w.close(code=1009); return
            first=json.loads(raw)
            token=first.get('token') if isinstance(first,dict) else None
            if not valid(token): await w.close(code=1008); return
            async with guard:
                if control_paused: await w.close(code=1013); return
                if not valid(token): await w.close(code=1008); return
                if active is not None: await w.close(code=1013); return
                if cleanup_required:
                    try: adapter.release()
                    except Exception:
                        await w.close(code=1011); return
                    cleanup_required=False
                session={'token_hash':digest(token),'revoked':asyncio.Event(),'stopped':asyncio.Event(),'preview':False,'closing':False}
                active=session; owns=True
            await w.send_json({'type':'ready'}); times=deque()
            while True:
                receive=asyncio.create_task(w.receive_text())
                revoked=asyncio.create_task(session['revoked'].wait())
                try:
                    done,_=await asyncio.wait((receive,revoked),timeout=20,return_when=asyncio.FIRST_COMPLETED)
                    if revoked in done: await w.close(code=1008); return
                    if receive not in done: raise asyncio.TimeoutError
                    raw=receive.result()
                finally:
                    for task in (receive,revoked):
                        if not task.done(): task.cancel()
                    await asyncio.gather(receive,revoked,return_exceptions=True)
                if not valid(token): await w.close(code=1008); return
                if len(raw)>100000: await w.close(code=1009); return
                now=clock()
                while times and now-times[0]>1: times.popleft()
                if len(times)>=150: await w.close(code=1008); return
                times.append(now)
                try:
                    msg=json.loads(raw)
                    if not isinstance(msg,dict): raise ValueError('Invalid command')
                    if msg.get('type')=='power_prepare':
                        action=msg.get('action')
                        if not config['power'] or action not in ('lock','sleep','shutdown','restart'): raise ValueError('Power disabled or invalid')
                        pending=(action,secrets.token_urlsafe(18),now+15)
                        await w.send_json({'type':'power_confirm','action':action,'nonce':pending[1]}); continue
                    if msg.get('type')=='power_commit':
                        p=pending; pending=None
                        if not p or now>p[2] or msg.get('nonce')!=p[1]: raise ValueError('Expired confirmation')
                        adapter.release(); adapter.power(p[0]); continue
                    result=dispatch(msg)
                    if result: await w.send_json(result)
                except OSError as exc:
                    if msg.get('type') in ('keys','hold','release'):
                        await w.send_json({'type':'error','message':'Input error; connection stopped for safety'})
                        break
                    await w.send_json({'type':'error','message':str(exc)[:160]})
                except (ValueError,TypeError,KeyError,AttributeError) as exc:
                    await w.send_json({'type':'error','message':str(exc)[:160]})
        except (WebSocketDisconnect,asyncio.TimeoutError,ValueError,RuntimeError,KeyError): pass
        finally:
            if owns:
                session['closing']=True
                # Socket cancellation must not interrupt local input/preview cleanup.
                with anyio.CancelScope(shield=True):
                    try:
                        try:
                            adapter.release()
                            cleanup_required=False
                        except Exception:
                            cleanup_required=True
                    finally:
                        try: await stop_preview(session)
                        finally:
                            active=None
                            session['stopped'].set()
            try: await w.close()
            except RuntimeError: pass
    @app.websocket('/ws')
    async def ws(w:WebSocket):
        nonlocal socket_count
        if not allowed(w.headers.get('origin')) or not allowed_host(w.headers.get('host','')):
            await w.close(code=1008); return
        if control_paused:
            await w.close(code=1013); return
        if socket_count>=MAX_SOCKET_CONNECTIONS:
            await w.close(code=1013); return
        socket_count+=1
        try: await ws_session(w)
        finally: socket_count-=1
    app.mount('/',StaticFiles(directory=WEB,html=True),name='web')
    return app
