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
SENSITIVE_CAPABILITIES=('power','clipboard','screen','files','windows')
MAX_WINDOWS=40
class Pair(BaseModel):
    code: str|None=Field(default=None,pattern=r'^[0-9]{6}$')
    ticket: str|None=Field(default=None,pattern=r'^[A-Za-z0-9_-]{20,100}$')
    name: str=Field(min_length=1,max_length=60)

def create_app(adapter, directory, origins, *, clock=time.monotonic, wallclock=time.time, preview_indicator=None):
    root=Path(directory); root.mkdir(parents=True,exist_ok=True)
    statefile=root/'devices.json'; configfile=root/'config.json'
    defaults={'launcher':{},'power':False,'clipboard':False,'screen':False,'files':False,'windows':False}
    if not configfile.exists(): configfile.write_text(json.dumps(defaults,indent=2),encoding='utf-8')
    raw_config=json.loads(configfile.read_text(encoding='utf-8'))
    if not isinstance(raw_config,dict): raise ValueError('DeskPilot configuration must be a JSON object')
    config={**defaults,**raw_config}
    for capability in SENSITIVE_CAPABILITIES:
        if type(config[capability]) is not bool:
            raise ValueError(f'Configuration {capability} must be true or false')
    devices={}
    if statefile.exists():
        try:
            devices=json.loads(statefile.read_text(encoding='utf-8'))
            if not isinstance(devices,dict): raise ValueError('device state is not an object')
        except (ValueError,OSError):
            # Fail closed: keep the unreadable file for inspection and start with no paired devices.
            devices={}
            try: statefile.replace(statefile.with_name('devices.corrupt.json'))
            except OSError: pass
    def save():
        tmp=statefile.with_suffix('.tmp'); tmp.write_text(json.dumps(devices,indent=2),encoding='utf-8'); tmp.replace(statefile)
    code=secrets.randbelow(1000000); pairing={'code':f'{code:06d}','until':clock()+300,'ticket':'','ticket_until':0}; attempts=deque()
    app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
    app.state.pairing=pairing; app.state.devices=devices
    def new_ticket():
        # Single-use, five-minute QR pairing secret; replaces any earlier ticket.
        pairing['ticket']=secrets.token_urlsafe(32); pairing['ticket_until']=clock()+300
        return pairing['ticket']
    app.state.new_ticket=new_ticket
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
    def permitted(token,capability):
        if not valid(token) or config[capability] is not True: return False
        record=devices[digest(token)]
        grants=record.get('capabilities')
        return isinstance(grants,dict) and grants.get(capability) is True
    def require_capability(req,capability):
        token=auth(req)
        if not permitted(token,capability): raise HTTPException(403,'Capability not enabled for this device')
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
    async def list_devices():
        async with guard:
            return [(key,record.get('name','Unknown device'),
                     {cap:isinstance(record.get('capabilities'),dict) and record['capabilities'].get(cap) is True for cap in SENSITIVE_CAPABILITIES})
                    for key,record in devices.items() if isinstance(record,dict)]
    app.state.list_devices=list_devices
    async def set_device_capability(token_hash,capability,enabled):
        if capability not in SENSITIVE_CAPABILITIES or type(enabled) is not bool: raise ValueError('Invalid capability')
        async with guard:
            record=devices.get(token_hash)
            if not isinstance(record,dict): raise ValueError('Unknown device')
            previous=record.copy()
            grants=record.get('capabilities')
            grants=dict(grants) if isinstance(grants,dict) else {}
            grants[capability]=enabled
            record['capabilities']=grants
            try: save()
            except OSError:
                record.clear(); record.update(previous)
                raise
            session=active if active and active['token_hash']==token_hash and not enabled else None
            if session and capability=='power': session['pending_power']=None
        if session and capability=='screen': await stop_preview(session)
    app.state.set_device_capability=set_device_capability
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
        if (p.code is None)==(p.ticket is None): raise HTTPException(422,'Provide either a code or a ticket')
        if p.ticket is not None: good=bool(pairing['ticket']) and now<=pairing['ticket_until'] and hmac.compare_digest(p.ticket,pairing['ticket'])
        else: good=now<=pairing['until'] and hmac.compare_digest(p.code,pairing['code'])
        if not good: raise HTTPException(401,'Invalid or expired code')
        token=secrets.token_urlsafe(32); devices[digest(token)]={'name':p.name,'created':wallclock(),'capabilities':{cap:False for cap in SENSITIVE_CAPABILITIES}}; save(); pairing['until']=0; pairing['code']=''; pairing['ticket']=''; pairing['ticket_until']=0; attempts.clear()
        return {'token':token}
    @app.post('/api/unpair')
    async def unpair(req:Request):
        token=auth(req); await revoke_devices(digest(token)); return {'ok':True}
    @app.get('/api/status')
    async def status(req:Request):
        token=auth(req)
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
        caps={cap:permitted(token,cap) for cap in SENSITIVE_CAPABILITIES}; caps['screen']=caps['screen'] and preview_indicator is not None
        return {'metrics':result,'capabilities':caps,'launcher':list(config['launcher'])}
    def preview_session(token):
        if not permitted(token,'screen') or preview_indicator is None: raise HTTPException(403,'Screen preview unavailable for this device')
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
                if active is not session or session['revoked'].is_set() or session['closing'] or not permitted(token,'screen'):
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
            if active is not session or session['revoked'].is_set() or session['closing'] or not permitted(token,'screen'): raise HTTPException(403,'Controller session ended')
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
        require_capability(req,'files'); return [p.name for p in filedir().iterdir() if not p.name.startswith('.') and not is_reparse(p) and p.is_file()]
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
        require_capability(req,'files'); p=filename(name)
        if upload_lock.locked(): raise HTTPException(429,'Another upload is in progress')
        async with upload_lock:
            require_capability(req,'files')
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
                        require_capability(req,'files')
                        total+=len(chunk)
                        if total>MAX_FILE: raise HTTPException(413,'25 MiB limit')
                        if existing+total>MAX_TRANSFER_TOTAL: raise HTTPException(413,'Transfer folder quota exceeded')
                        f.write(chunk)
                if loop.time()>=deadline: raise HTTPException(408,'Upload timed out')
                require_capability(req,'files')
                try: os.link(tmp,p)
                except FileExistsError: raise HTTPException(409,'File already exists')
            finally: tmp.unlink(missing_ok=True)
        return {'ok':True}
    @app.get('/api/files/{name}')
    async def download(name:str,req:Request):
        token=require_capability(req,'files'); p=filename(name)
        if not p.is_file(): raise HTTPException(404)
        return AuthorizedFileResponse(p,filename=p.name,media_type='application/octet-stream',authorized=lambda:permitted(token,'files'))
    @app.get('/api/windows')
    async def list_windows(req:Request):
        token=require_capability(req,'windows')
        try: found=await asyncio.to_thread(adapter.windows)
        except Exception: raise HTTPException(503,'Window list unavailable')
        if not permitted(token,'windows'): raise HTTPException(403,'Capability not enabled for this device')
        out=[]
        for item in (found or [])[:MAX_WINDOWS]:
            if isinstance(item,dict) and type(item.get('id')) is int and isinstance(item.get('title'),str): out.append({'id':item['id'],'title':item['title'][:80]})
        return out
    @app.post('/api/windows/{window_id}/focus')
    async def focus_window(window_id:int,req:Request):
        token=require_capability(req,'windows')
        try: await asyncio.to_thread(adapter.focus_window,window_id)
        except ValueError: raise HTTPException(404,'Window no longer available')
        except Exception: raise HTTPException(503,'Could not switch to that window')
        return {'ok':True}
    def num(value,limit):
        if type(value) not in (int,float) or not math.isfinite(value) or abs(value)>limit: raise ValueError('Invalid numeric input')
        return value
    def text(value,limit=4000):
        if not isinstance(value,str) or len(value)>limit: raise ValueError('Invalid text')
        return value
    def dispatch(msg,token):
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
        elif t=='zoom':
            steps=int(num(msg.get('y',0),10))
            if steps: adapter.zoom(steps)
        elif t=='keys':
            keys=msg.get('keys')
            if not isinstance(keys,list) or not 1<=len(keys)<=4 or any(not isinstance(k,str) or len(k)>30 for k in keys): raise ValueError('Invalid chord')
            adapter.chord(keys)
        elif t=='text':
            request_id=msg.get('request_id')
            if request_id is not None and (type(request_id) is not int or not 1<=request_id<=9007199254740991): raise ValueError('Invalid text request')
            value=text(msg.get('text'))
            try: adapter.text(value)
            except Exception: raise OSError('Text input failed') from None
            if request_id is not None: return {'type':'text_ack','request_id':request_id}
        elif t=='release': adapter.release()
        elif t=='clipboard_set' and permitted(token,'clipboard'): adapter.clipboard(text(msg.get('text'),20000))
        elif t=='clipboard_get' and permitted(token,'clipboard'): return {'type':'clipboard','text':adapter.clipboard()}
        elif t=='launch' and msg.get('name') in config['launcher']: adapter.launch(config['launcher'][msg['name']])
        elif t=='ping': return {'type':'pong','id':msg.get('id')}
        else: raise ValueError('Unsupported or disabled command')
    async def ws_session(w:WebSocket):
        nonlocal active, cleanup_required
        await w.accept(); owns=False; session=None
        try:
            raw=await asyncio.wait_for(w.receive_text(),5)
            if len(raw.encode('utf-8'))>MAX_AUTH_MESSAGE: await w.close(code=1009,reason='too_large'); return
            first=json.loads(raw)
            token=first.get('token') if isinstance(first,dict) else None
            if not valid(token): await w.close(code=1008,reason='auth'); return
            async with guard:
                if control_paused: await w.close(code=1013,reason='paused'); return
                if not valid(token): await w.close(code=1008,reason='auth'); return
                if active is not None: await w.close(code=1013,reason='busy'); return
                if cleanup_required:
                    try: adapter.release()
                    except Exception:
                        await w.close(code=1011,reason='cleanup_failed'); return
                    cleanup_required=False
                session={'token_hash':digest(token),'revoked':asyncio.Event(),'stopped':asyncio.Event(),'preview':False,'closing':False,'pending_power':None}
                active=session; owns=True
            await w.send_json({'type':'ready'}); times=deque()
            while True:
                receive=asyncio.create_task(w.receive_text())
                revoked=asyncio.create_task(session['revoked'].wait())
                try:
                    done,_=await asyncio.wait((receive,revoked),timeout=20,return_when=asyncio.FIRST_COMPLETED)
                    if revoked in done: await w.close(code=1008,reason='revoked'); return
                    if receive not in done: raise asyncio.TimeoutError
                    raw=receive.result()
                finally:
                    for task in (receive,revoked):
                        if not task.done(): task.cancel()
                    await asyncio.gather(receive,revoked,return_exceptions=True)
                if not valid(token): await w.close(code=1008,reason='auth'); return
                if len(raw)>100000: await w.close(code=1009,reason='too_large'); return
                now=clock()
                while times and now-times[0]>1: times.popleft()
                if len(times)>=150: await w.close(code=1008,reason='rate_limited'); return
                times.append(now)
                msg=None
                try:
                    msg=json.loads(raw)
                    if not isinstance(msg,dict): raise ValueError('Invalid command')
                    if msg.get('type')=='power_prepare':
                        action=msg.get('action')
                        if not permitted(token,'power') or action not in ('lock','sleep','shutdown','restart'): raise ValueError('Power disabled or invalid')
                        session['pending_power']=(action,secrets.token_urlsafe(18),now+15)
                        await w.send_json({'type':'power_confirm','action':action,'nonce':session['pending_power'][1]}); continue
                    if msg.get('type')=='power_commit':
                        p=session['pending_power']; session['pending_power']=None
                        if not p or now>p[2] or msg.get('nonce')!=p[1] or not permitted(token,'power'): raise ValueError('Expired confirmation or power disabled')
                        adapter.release(); adapter.power(p[0]); continue
                    result=dispatch(msg,token)
                    if result: await w.send_json(result)
                except OSError as exc:
                    if isinstance(msg,dict) and msg.get('type') in ('keys','hold','release','zoom'):
                        await w.send_json({'type':'error','message':'Input error; connection stopped for safety'})
                        break
                    is_text=isinstance(msg,dict) and msg.get('type')=='text'
                    error={'type':'error','message':'Text may be partially sent; check the PC before retrying' if is_text else str(exc)[:160]}
                    request_id=msg.get('request_id') if is_text else None
                    if type(request_id) is int and 1<=request_id<=9007199254740991: error['request_id']=request_id
                    await w.send_json(error)
                except (ValueError,TypeError,KeyError,AttributeError) as exc:
                    is_text=isinstance(msg,dict) and msg.get('type')=='text'
                    error={'type':'error','message':'Text could not be sent; check the PC before retrying' if is_text else str(exc)[:160]}
                    request_id=msg.get('request_id') if is_text else None
                    if type(request_id) is int and 1<=request_id<=9007199254740991: error['request_id']=request_id
                    await w.send_json(error)
                except Exception:
                    # Unexpected adapter failure: report generically and stop the session (fails closed, releases input).
                    await w.send_json({'type':'error','message':'Input error; connection stopped for safety'})
                    break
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
            await w.close(code=1008,reason='origin'); return
        if control_paused:
            await w.close(code=1013,reason='paused'); return
        if socket_count>=MAX_SOCKET_CONNECTIONS:
            await w.close(code=1013,reason='connection_limit'); return
        socket_count+=1
        try: await ws_session(w)
        finally: socket_count-=1
    app.mount('/',StaticFiles(directory=WEB,html=True),name='web')
    return app
