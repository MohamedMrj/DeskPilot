import pytest
from fastapi.testclient import TestClient as StarletteTestClient
from starlette.websockets import WebSocketDisconnect
from deskpilot.server import create_app
import json
ORIGIN='http://localhost:8765'
class TestClient(StarletteTestClient):
    # Starlette's relative WebSocket URL defaults to testserver, independently
    # of base_url. Use the actual host expected by the application's allowlist.
    def websocket_connect(self, url, subprotocols=None, **kwargs):
        headers=dict(kwargs.pop('headers', {}))
        if not any(k.lower()=='host' for k in headers): headers['Host']='localhost:8765'
        return super().websocket_connect(url, subprotocols=subprotocols, headers=headers, **kwargs)
class Fake:
    def __init__(self): self.events=[]
    def __getattr__(self,n): return lambda *a:self.events.append((n,*a))
@pytest.fixture
def env(tmp_path):
    fake=Fake(); app=create_app(fake,tmp_path,{ORIGIN}); client=TestClient(app,base_url=ORIGIN); return app,client,fake,tmp_path

def pair(app,c):
    r=c.post('/api/pair',json={'name':'iPhone','code':app.state.pairing['code']},headers={'Origin':ORIGIN}); assert r.status_code==200,r.text; return r.json()['token']

def test_auth_and_origin(env):
    a,c,f,p=env
    assert c.get('/api/status').status_code==401
    assert c.post('/api/pair',json={'name':'x','code':a.state.pairing['code']},headers={'Origin':'https://evil.example'}).status_code==403
    t=pair(a,c); assert t not in (p/'devices.json').read_text(); assert c.get('/api/status',headers={'Authorization':'Bearer '+t}).status_code==200
    assert c.get('/api/status',headers={'Authorization':'Bearer '+t,'Origin':'https://evil.example'}).status_code==403
    assert c.get('/api/status',headers={'Host':'evil.example'}).status_code==403

def test_ws_and_validation(env):
    a,c,f,p=env;t=pair(a,c)
    with c.websocket_connect('/ws',headers={'Origin':ORIGIN}) as w:
        w.send_json({'token':t}); assert w.receive_json()['type']=='ready'
        w.send_json({'type':'move','x':12,'y':-2}); w.send_json({'type':'move','x':9999,'y':0}); assert w.receive_json()['type']=='error'
        w.send_json({'type':'power_prepare','action':'shutdown'}); assert w.receive_json()['type']=='error'
        w.send_json({'type':'keys','keys':['ctrl','c']}); w.send_json({'type':'ping','id':1}); assert w.receive_json()['id']==1
    assert ('move',12,-2) in f.events and ('chord',['ctrl','c']) in f.events and ('release',) in f.events
    assert not any(e[0]=='power' for e in f.events)

def test_bad_token(env):
    a,c,f,p=env
    with c.websocket_connect('/ws',headers={'Origin':ORIGIN}) as w:
        w.send_json({'token':'no'});
        with pytest.raises(WebSocketDisconnect): w.receive_json()
    assert f.events==[]

def test_keyboard_chord_limit_and_function_key(env):
    a,c,f,p=env; t=pair(a,c)
    with c.websocket_connect('/ws',headers={'Origin':ORIGIN}) as w:
        w.send_json({'token':t}); assert w.receive_json()['type']=='ready'
        w.send_json({'type':'keys','keys':['ctrl','alt','shift','f12']})
        w.send_json({'type':'keys','keys':['ctrl','alt','shift','win','f12']})
        assert w.receive_json()['type']=='error'
    assert ('chord',['ctrl','alt','shift','f12']) in f.events
    assert not any(e[0]=='chord' and len(e[1])>4 for e in f.events)

def test_websocket_rejects_bad_host_and_oversized_auth(tmp_path):
    f=Fake(); a=create_app(f,tmp_path,{ORIGIN})
    with TestClient(a,base_url=ORIGIN) as c:
        t=pair(a,c)
        with pytest.raises(WebSocketDisconnect):
            with c.websocket_connect('/ws',headers={'Origin':ORIGIN,'Host':'evil.example'}): pass
        with c.websocket_connect('/ws',headers={'Origin':ORIGIN}) as w:
            w.send_json({'token':t,'padding':'x'*1024})
            with pytest.raises(WebSocketDisconnect) as closed: w.receive_json()
            assert closed.value.code==1009
        with c.websocket_connect('/ws',headers={'Origin':ORIGIN}) as w:
            w.send_text('{')
            with pytest.raises(WebSocketDisconnect): w.receive_json()
        with c.websocket_connect('/ws',headers={'Origin':ORIGIN}) as w:
            w.send_json({'token':t}); assert w.receive_json()['type']=='ready'

def test_websocket_connection_limit_releases_slots(tmp_path):
    from contextlib import ExitStack
    from deskpilot.server import MAX_SOCKET_CONNECTIONS
    f=Fake(); a=create_app(f,tmp_path,{ORIGIN})
    with TestClient(a,base_url=ORIGIN) as c:
        with ExitStack() as stack:
            for _ in range(MAX_SOCKET_CONNECTIONS):
                stack.enter_context(c.websocket_connect('/ws',headers={'Origin':ORIGIN}))
            with pytest.raises(WebSocketDisconnect) as closed:
                with c.websocket_connect('/ws',headers={'Origin':ORIGIN}): pass
            assert closed.value.code==1013
        t=pair(a,c)
        with c.websocket_connect('/ws',headers={'Origin':ORIGIN}) as w:
            w.send_json({'token':t}); assert w.receive_json()['type']=='ready'

@pytest.mark.parametrize('proxy_host',['deskpilot.example.ts.net','127.0.0.1:8765'])
def test_private_https_proxy_headers_require_exact_origin_and_allowed_host(tmp_path,proxy_host):
    remote='https://deskpilot.example.ts.net'
    fake=Fake(); app=create_app(fake,tmp_path,{ORIGIN,remote})
    with TestClient(app,base_url=ORIGIN) as client:
        code=app.state.pairing['code']; data={'name':'phone','code':code}
        assert client.post('/api/pair',json=data,headers={'Host':proxy_host,'Origin':remote+'.evil.example'}).status_code==403
        response=client.post('/api/pair',json=data,headers={'Host':proxy_host,'Origin':remote})
        assert response.status_code==200
        token=response.json()['token']
        assert client.get('/api/status',headers={'Host':proxy_host,'Origin':remote,'Authorization':'Bearer '+token}).status_code==200
        for bad_origin in ('https://evil.example',remote+':443','null'):
            with pytest.raises(WebSocketDisconnect):
                with client.websocket_connect('/ws',headers={'Host':proxy_host,'Origin':bad_origin}): pass
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect('/ws',headers={'Host':'evil.example','Origin':remote}): pass
        with client.websocket_connect('/ws',headers={'Host':proxy_host,'Origin':remote}) as ws:
            ws.send_json({'token':token}); assert ws.receive_json()['type']=='ready'
            ws.send_json({'type':'ping','id':42}); assert ws.receive_json()['id']==42

def test_unpair(env):
    a,c,f,p=env;t=pair(a,c);h={'Authorization':'Bearer '+t}; assert c.post('/api/unpair',headers=h).status_code==200; assert c.get('/api/status',headers=h).status_code==401

def test_pair_limits(env):
    a,c,f,p=env; wrong='000000' if a.state.pairing['code']!='000000' else '000001'
    for _ in range(5): assert c.post('/api/pair',json={'name':'x','code':wrong},headers={'Origin':ORIGIN}).status_code==401
    assert c.post('/api/pair',json={'name':'x','code':a.state.pairing['code']},headers={'Origin':ORIGIN}).status_code==429

def test_pair_rejects_non_ascii_digits(env):
    a,c,f,p=env
    assert c.post('/api/pair',json={'name':'x','code':'١٢٣٤٥٦'},headers={'Origin':ORIGIN}).status_code==422

def test_pairing_code_expires_and_cannot_be_reused(tmp_path):
    now=[1000.0]; a=create_app(Fake(),tmp_path,{ORIGIN},clock=lambda:now[0])
    with TestClient(a,base_url=ORIGIN) as c:
        code=a.state.pairing['code']; headers={'Origin':ORIGIN}
        now[0]+=301
        assert c.post('/api/pair',json={'name':'x','code':code},headers=headers).status_code==401
        a.state.pairing.update(code=code,until=now[0]+300)
        assert c.post('/api/pair',json={'name':'x','code':code},headers=headers).status_code==200
        assert c.post('/api/pair',json={'name':'x','code':code},headers=headers).status_code==401

def test_token_expiry_denies_http_and_closes_active_socket(tmp_path):
    from deskpilot.server import TOKEN_LIFETIME
    now=[1000.0]; f=Fake(); a=create_app(f,tmp_path,{ORIGIN},wallclock=lambda:now[0])
    with TestClient(a,base_url=ORIGIN) as c:
        token=pair(a,c); headers={'Authorization':'Bearer '+token}
        with c.websocket_connect('/ws',headers={'Origin':ORIGIN}) as w:
            w.send_json({'token':token}); assert w.receive_json()['type']=='ready'
            w.send_json({'type':'hold','down':True}); w.send_json({'type':'ping'}); w.receive_json()
            now[0]+=TOKEN_LIFETIME
            assert c.get('/api/status',headers=headers).status_code==401
            w.send_json({'type':'ping'})
            with pytest.raises(WebSocketDisconnect): w.receive_json()
        assert ('release',) in f.events

def test_file_and_power(tmp_path):
    (tmp_path/'config.json').write_text(json.dumps({'files':True,'power':True}));f=Fake();a=create_app(f,tmp_path,{ORIGIN});c=TestClient(a,base_url=ORIGIN);t=pair(a,c);h={'Authorization':'Bearer '+t}
    assert c.put('/api/files/CON.txt',headers=h,content=b'a').status_code==400
    assert c.put('/api/files/example.txt',headers=h,content=b'hello').status_code==200
    assert c.put('/api/files/example.txt',headers=h,content=b'overwrite').status_code==409
    assert c.get('/api/files/example.txt',headers=h).content==b'hello'
    partial=c.get('/api/files/example.txt',headers={**h,'Range':'bytes=1-3'})
    assert partial.status_code==206 and partial.content==b'ell'
    with c.websocket_connect('/ws',headers={'Origin':ORIGIN}) as w:
        w.send_json({'token':t});w.receive_json();w.send_json({'type':'power_commit','nonce':'fake'});assert w.receive_json()['type']=='error'
        w.send_json({'type':'power_prepare','action':'lock'});m=w.receive_json();w.send_json({'type':'power_commit','nonce':m['nonce']});w.send_json({'type':'ping'});w.receive_json();assert ('power','lock') in f.events
        w.send_json({'type':'power_commit','nonce':m['nonce']});assert w.receive_json()['type']=='error'

def test_file_transfer_rejects_linked_transfer_directory(tmp_path):
    import os
    import sys
    root=tmp_path/'app'; root.mkdir()
    (root/'config.json').write_text(json.dumps({'files':True}))
    outside=tmp_path/'outside'; outside.mkdir(); (outside/'private.txt').write_text('private')
    link=root/'transfers'
    if sys.platform=='win32':
        import _winapi
        _winapi.CreateJunction(str(outside),str(link))
    else: link.symlink_to(outside,target_is_directory=True)
    try:
        a=create_app(Fake(),root,{ORIGIN})
        with TestClient(a,base_url=ORIGIN) as c:
            t=pair(a,c); headers={'Authorization':'Bearer '+t}
            assert c.get('/api/files',headers=headers).status_code==403
            assert c.get('/api/files/private.txt',headers=headers).status_code==403
            assert c.put('/api/files/new.txt',headers=headers,content=b'no').status_code==403
        assert not (outside/'new.txt').exists()
    finally:
        if os.name=='nt': link.rmdir()
        else: link.unlink()

def test_static(env):
    a,c,f,p=env
    assert c.get('/').status_code==200 and c.get('/manifest.webmanifest').status_code==200 and c.get('/app.js').status_code==200

def test_status_metrics_are_shared_and_refresh_after_cache_expiry(tmp_path,monkeypatch):
    import deskpilot.server as server
    now=[1000.0]; calls=[]
    def sample():
        calls.append(True)
        return {'cpu':len(calls)}
    monkeypatch.setattr(server,'metrics',sample)
    a=create_app(Fake(),tmp_path,{ORIGIN},clock=lambda:now[0])
    with TestClient(a,base_url=ORIGIN) as c:
        assert c.get('/api/status').status_code==401
        assert calls==[]
        t=pair(a,c); headers={'Authorization':'Bearer '+t}
        assert c.get('/api/status',headers=headers).json()['metrics']=={'cpu':1}
        assert c.get('/api/status',headers=headers).json()['metrics']=={'cpu':1}
        now[0]+=server.METRICS_CACHE_SECONDS
        assert c.get('/api/status',headers=headers).json()['metrics']=={'cpu':2}
        assert len(calls)==2

def test_concurrent_status_requests_share_one_metrics_sample(tmp_path,monkeypatch):
    import threading
    from concurrent.futures import ThreadPoolExecutor
    import deskpilot.server as server
    entered=threading.Event(); finish=threading.Event(); calls=[]
    def sample():
        calls.append(True); entered.set()
        if not finish.wait(5): raise RuntimeError('metrics test timed out')
        return {'cpu':42}
    monkeypatch.setattr(server,'metrics',sample)
    a=create_app(Fake(),tmp_path,{ORIGIN})
    with TestClient(a,base_url=ORIGIN) as c:
        t=pair(a,c); headers={'Authorization':'Bearer '+t}
        with ThreadPoolExecutor(max_workers=2) as pool:
            first=pool.submit(c.get,'/api/status',headers=headers)
            try:
                assert entered.wait(2)
                second=pool.submit(c.get,'/api/status',headers=headers)
            finally: finish.set()
            assert first.result(timeout=5).json()['metrics']=={'cpu':42}
            assert second.result(timeout=5).json()['metrics']=={'cpu':42}
        assert len(calls)==1

def test_unpair_disconnects_active_session_and_releases(tmp_path):
    f=Fake(); a=create_app(f,tmp_path,{ORIGIN})
    with TestClient(a,base_url=ORIGIN) as c:
        t=pair(a,c)
        with c.websocket_connect('/ws',headers={'Origin':ORIGIN}) as w:
            w.send_json({'token':t}); assert w.receive_json()['type']=='ready'
            w.send_json({'type':'hold','button':'left','down':True})
            w.send_json({'type':'ping'}); assert w.receive_json()['type']=='pong'
            assert c.post('/api/unpair',headers={'Authorization':'Bearer '+t}).status_code==200
            assert ('release',) in f.events
            with pytest.raises(WebSocketDisconnect) as closed: w.receive_json()
            assert closed.value.code==1008
        assert c.get('/api/status',headers={'Authorization':'Bearer '+t}).status_code==401

def test_revoke_all_closes_active_session_and_persists(tmp_path):
    f=Fake(); a=create_app(f,tmp_path,{ORIGIN})
    with TestClient(a,base_url=ORIGIN) as c:
        t=pair(a,c)
        with c.websocket_connect('/ws',headers={'Origin':ORIGIN}) as w:
            w.send_json({'token':t}); assert w.receive_json()['type']=='ready'
            w.send_json({'type':'hold','button':'left','down':True})
            w.send_json({'type':'ping'}); w.receive_json()
            c.portal.call(a.state.revoke_devices)
            assert ('release',) in f.events
            with pytest.raises(WebSocketDisconnect): w.receive_json()
        assert json.loads((tmp_path/'devices.json').read_text())=={}
        assert c.get('/api/status',headers={'Authorization':'Bearer '+t}).status_code==401

def test_pause_disconnects_releases_and_blocks_reconnect_until_resume(tmp_path):
    f=Fake(); a=create_app(f,tmp_path,{ORIGIN})
    with TestClient(a,base_url=ORIGIN) as c:
        t=pair(a,c); headers={'Authorization':'Bearer '+t}
        with c.websocket_connect('/ws',headers={'Origin':ORIGIN}) as w:
            w.send_json({'token':t}); assert w.receive_json()['type']=='ready'
            w.send_json({'type':'hold','button':'left','down':True})
            w.send_json({'type':'ping'}); w.receive_json()
            c.portal.call(a.state.pause_control)
            assert ('release',) in f.events
            with pytest.raises(WebSocketDisconnect): w.receive_json()
        assert c.get('/api/status',headers=headers).status_code==200
        with pytest.raises(WebSocketDisconnect) as closed:
            with c.websocket_connect('/ws',headers={'Origin':ORIGIN}): pass
        assert closed.value.code==1013
        c.portal.call(a.state.resume_control)
        with c.websocket_connect('/ws',headers={'Origin':ORIGIN}) as w:
            w.send_json({'token':t}); assert w.receive_json()['type']=='ready'

def test_failed_input_cleanup_blocks_new_session_until_retry_succeeds(tmp_path):
    class FailingRelease(Fake):
        failing=True
        def release(self):
            self.events.append(('release',))
            if self.failing: raise OSError('simulated input release failure')
    f=FailingRelease(); a=create_app(f,tmp_path,{ORIGIN})
    with TestClient(a,base_url=ORIGIN) as c:
        t=pair(a,c)
        with c.websocket_connect('/ws',headers={'Origin':ORIGIN}) as w:
            w.send_json({'token':t}); assert w.receive_json()['type']=='ready'
            w.send_json({'type':'release'})
            assert w.receive_json()['message']=='Input error; connection stopped for safety'
            with pytest.raises(WebSocketDisconnect): w.receive_json()
        with c.websocket_connect('/ws',headers={'Origin':ORIGIN}) as w:
            w.send_json({'token':t})
            with pytest.raises(WebSocketDisconnect) as closed: w.receive_json()
            assert closed.value.code==1011
        f.failing=False
        with c.websocket_connect('/ws',headers={'Origin':ORIGIN}) as w:
            w.send_json({'token':t}); assert w.receive_json()['type']=='ready'

def test_unpair_other_device_preserves_active_session_and_reconnect(tmp_path):
    import time
    f=Fake(); a=create_app(f,tmp_path,{ORIGIN})
    with TestClient(a,base_url=ORIGIN) as c:
        first=pair(a,c)
        a.state.pairing.update(code='123456',until=time.monotonic()+300)
        second=pair(a,c)
        with c.websocket_connect('/ws',headers={'Origin':ORIGIN}) as w:
            w.send_json({'token':first}); assert w.receive_json()['type']=='ready'
            assert c.post('/api/unpair',headers={'Authorization':'Bearer '+second}).status_code==200
            w.send_json({'type':'ping','id':42}); assert w.receive_json()['id']==42
        with c.websocket_connect('/ws',headers={'Origin':ORIGIN}) as w:
            w.send_json({'token':first}); assert w.receive_json()['type']=='ready'

class FakeIndicator:
    def __init__(self):
        import threading
        self.visible=False; self.events=[]; self.fail=False; self.hidden=threading.Event(); self.hidden.set()
    def show(self):
        if self.fail: raise RuntimeError('unavailable')
        self.visible=True; self.hidden.clear(); self.events.append('show')
    def hide(self): self.visible=False; self.events.append('hide'); self.hidden.set()
    def is_visible(self): return self.visible

class ScreenFake(Fake):
    def screenshot(self):
        self.events.append(('screenshot',))
        return b'fake jpeg'

def test_screen_requires_enabled_indicator_active_session_and_explicit_start(tmp_path):
    import time
    (tmp_path/'config.json').write_text(json.dumps({'screen':True}))
    f=ScreenFake(); indicator=FakeIndicator(); a=create_app(f,tmp_path,{ORIGIN},preview_indicator=indicator)
    with TestClient(a,base_url=ORIGIN) as c:
        first=pair(a,c); a.state.pairing.update(code='123456',until=time.monotonic()+300); second=pair(a,c)
        h={'Authorization':'Bearer '+first}; other={'Authorization':'Bearer '+second}
        assert c.get('/api/screen',headers=h).status_code==403
        assert c.post('/api/screen/start',headers=h).status_code==403
        with c.websocket_connect('/ws',headers={'Origin':ORIGIN}) as w:
            w.send_json({'token':first}); assert w.receive_json()['type']=='ready'
            assert c.get('/api/screen',headers=h).status_code==403
            assert c.post('/api/screen/start',headers=other).status_code==403
            assert c.post('/api/screen/start',headers=h).status_code==200
            assert indicator.visible
            assert c.get('/api/screen',headers=other).status_code==403
            assert c.get('/api/screen',headers=h).content==b'fake jpeg'
            assert c.post('/api/screen/stop',headers=h).status_code==200
            assert not indicator.visible
            assert c.get('/api/screen',headers=h).status_code==403
            assert c.post('/api/screen/start',headers=h).status_code==200
        assert indicator.hidden.wait(2)
        assert not indicator.visible
        assert c.get('/api/screen',headers=h).status_code==403
        assert indicator.events==['show','hide','show','hide']

def test_screen_fails_closed_when_disabled_or_indicator_fails(tmp_path):
    f=ScreenFake(); indicator=FakeIndicator(); a=create_app(f,tmp_path,{ORIGIN},preview_indicator=indicator)
    with TestClient(a,base_url=ORIGIN) as c:
        t=pair(a,c); h={'Authorization':'Bearer '+t}
        with c.websocket_connect('/ws',headers={'Origin':ORIGIN}) as w:
            w.send_json({'token':t}); w.receive_json()
            assert c.post('/api/screen/start',headers=h).status_code==403
            assert c.get('/api/screen',headers=h).status_code==403
    assert ('screenshot',) not in f.events
    (tmp_path/'config.json').write_text(json.dumps({'screen':True}))
    indicator.fail=True; a=create_app(f,tmp_path,{ORIGIN},preview_indicator=indicator)
    with TestClient(a,base_url=ORIGIN) as c:
        with c.websocket_connect('/ws',headers={'Origin':ORIGIN}) as w:
            w.send_json({'token':t}); w.receive_json()
            assert c.post('/api/screen/start',headers=h).status_code==503
            assert c.get('/api/screen',headers=h).status_code==403
    assert ('screenshot',) not in f.events

def test_screen_revocation_stops_preview(tmp_path):
    (tmp_path/'config.json').write_text(json.dumps({'screen':True}))
    f=ScreenFake(); indicator=FakeIndicator(); a=create_app(f,tmp_path,{ORIGIN},preview_indicator=indicator)
    with TestClient(a,base_url=ORIGIN) as c:
        t=pair(a,c); h={'Authorization':'Bearer '+t}
        with c.websocket_connect('/ws',headers={'Origin':ORIGIN}) as w:
            w.send_json({'token':t}); w.receive_json()
            assert c.post('/api/screen/start',headers=h).status_code==200
            assert c.post('/api/unpair',headers=h).status_code==200
            assert not indicator.visible
            with pytest.raises(WebSocketDisconnect): w.receive_json()

def test_screen_in_flight_revocation_discards_frame_and_keeps_indicator(tmp_path):
    import threading
    entered=threading.Event(); finish=threading.Event(); result={}
    class SlowScreen(ScreenFake):
        def screenshot(self):
            entered.set()
            if not finish.wait(5): raise RuntimeError('test capture timed out')
            return b'private image'
    (tmp_path/'config.json').write_text(json.dumps({'screen':True}))
    f=SlowScreen(); indicator=FakeIndicator(); a=create_app(f,tmp_path,{ORIGIN},preview_indicator=indicator)
    with TestClient(a,base_url=ORIGIN) as c:
        t=pair(a,c); h={'Authorization':'Bearer '+t}
        with c.websocket_connect('/ws',headers={'Origin':ORIGIN}) as w:
            w.send_json({'token':t}); w.receive_json()
            assert c.post('/api/screen/start',headers=h).status_code==200
            worker=threading.Thread(target=lambda: result.update(screen=c.get('/api/screen',headers=h)))
            worker.start()
            try:
                assert entered.wait(2)
                revoke=threading.Thread(target=lambda: result.update(unpair=c.post('/api/unpair',headers=h)))
                revoke.start()
                # The revocation signal is delivered before the capture is released.
                with pytest.raises(WebSocketDisconnect): w.receive_json()
                assert indicator.visible
            finally:
                finish.set()
                worker.join(5)
                if 'revoke' in locals(): revoke.join(5)
            assert result['screen'].status_code==403
            assert result['unpair'].status_code==200
            assert not indicator.visible
