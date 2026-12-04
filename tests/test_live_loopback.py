"""Exercise the local HTTP/WebSocket transport with a non-destructive adapter."""
import asyncio
import hashlib
import json
import socket

import httpx
import uvicorn
import websockets
from websockets.exceptions import ConnectionClosed

from deskpilot.server import create_app


class Fake:
    def __init__(self): self.events=[]
    def hold(self,*args): self.events.append(('hold',*args))
    def clipboard(self,text=None): self.events.append(('clipboard',text))
    def text(self,value): self.events.append(('text',value))
    def chord(self,keys): self.events.append(('chord',keys))
    def release(self): self.events.append(('release',))


def test_real_loopback_pair_socket_and_revoke(tmp_path):
    async def scenario():
        sock=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
        sock.bind(('127.0.0.1',0)); sock.listen(16); sock.setblocking(False)
        port=sock.getsockname()[1]; origin=f'http://127.0.0.1:{port}'
        (tmp_path/'config.json').write_text(json.dumps({'clipboard':True}))
        fake=Fake(); app=create_app(fake,tmp_path,{origin})
        config=uvicorn.Config(app,log_level='critical',lifespan='off',access_log=False,ws_max_size=131072)
        server=uvicorn.Server(config)
        task=asyncio.create_task(server.serve(sockets=[sock]))
        try:
            for _ in range(500):
                if server.started: break
                if task.done(): await task
                await asyncio.sleep(.01)
            assert server.started
            async with httpx.AsyncClient(base_url=origin,trust_env=False) as client:
                response=await client.post('/api/pair',headers={'Origin':origin},json={'name':'test','code':app.state.pairing['code']})
                assert response.status_code==200
                token=response.json()['token']
                async with websockets.connect(f'ws://127.0.0.1:{port}/ws',origin=origin) as ws:
                    await ws.send(json.dumps({'token':token}))
                    assert json.loads(await asyncio.wait_for(ws.recv(),2))['type']=='ready'
                    await ws.send(json.dumps({'type':'clipboard_set','text':'test'}))
                    assert json.loads(await asyncio.wait_for(ws.recv(),2))['type']=='error'
                    await app.state.set_device_capability(hashlib.sha256(token.encode()).hexdigest(),'clipboard',True)
                    await ws.send(json.dumps({'type':'clipboard_set','text':'test'}))
                    await ws.send(json.dumps({'type':'text','text':'sample','request_id':1}))
                    assert json.loads(await asyncio.wait_for(ws.recv(),2))=={'type':'text_ack','request_id':1}
                    await ws.send(json.dumps({'type':'keys','keys':['backspace']}))
                    await ws.send(json.dumps({'type':'hold','button':'left','down':True}))
                    await ws.send(json.dumps({'type':'ping','id':7}))
                    assert json.loads(await asyncio.wait_for(ws.recv(),2))=={'type':'pong','id':7}
                    assert (await client.post('/api/unpair',headers={'Authorization':'Bearer '+token})).status_code==200
                    try: await asyncio.wait_for(ws.recv(),2)
                    except ConnectionClosed as closed: assert closed.rcvd and closed.rcvd.code==1008
                    else: raise AssertionError('Revoked session remained open')
                assert ('clipboard','test') in fake.events and ('text','sample') in fake.events
                assert ('chord',['backspace']) in fake.events and ('hold','left',True) in fake.events and ('release',) in fake.events
                assert (await client.get('/api/status',headers={'Authorization':'Bearer '+token})).status_code==401
        finally:
            server.should_exit=True
            try: await asyncio.wait_for(task,5)
            finally: sock.close()
    asyncio.run(scenario())
