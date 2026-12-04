import asyncio

import pytest

from deskpilot.authorized_response import AuthorizedFileResponse, DownloadAuthorizationLost


def test_download_stops_sending_after_authorization_is_lost(tmp_path):
    path=tmp_path/'sample.bin'; path.write_bytes(b'a'*(64*1024)+b'b'*100)
    allowed=[True]; messages=[]
    response=AuthorizedFileResponse(path,authorized=lambda:allowed[0],filename=path.name)
    scope={'type':'http','method':'GET','headers':[], 'asgi':{'spec_version':'2.4'},
           'extensions':{'http.response.pathsend':{}}}
    async def receive(): return {'type':'http.disconnect'}
    async def send(message):
        messages.append(message)
        if message['type']=='http.response.body' and message.get('body'):
            allowed[0]=False
    async def run():
        with pytest.raises(DownloadAuthorizationLost): await response(scope,receive,send)
    asyncio.run(run())
    assert messages[0]['status']==200
    assert sum(len(message.get('body',b'')) for message in messages)==64*1024
    assert all(message['type']!='http.response.pathsend' for message in messages)
    assert not any(message.get('more_body') is False for message in messages if message['type']=='http.response.body')


def test_download_revoked_before_headers_returns_unauthorized(tmp_path):
    path=tmp_path/'sample.bin'; path.write_bytes(b'private')
    response=AuthorizedFileResponse(path,authorized=lambda:False,filename=path.name)
    scope={'type':'http','method':'GET','headers':[], 'asgi':{'spec_version':'2.4'}}
    messages=[]
    async def receive(): return {'type':'http.disconnect'}
    async def send(message): messages.append(message)
    asyncio.run(response(scope,receive,send))
    assert messages[0]['status']==401
    assert b'private' not in b''.join(message.get('body',b'') for message in messages)


@pytest.mark.parametrize('revocation',['device','permission'])
def test_app_download_stops_when_authorization_is_revoked(tmp_path,revocation):
    import hashlib
    import json
    import time
    from deskpilot.server import create_app
    class Fake:
        def release(self): pass
    (tmp_path/'config.json').write_text(json.dumps({'files':True}))
    folder=tmp_path/'transfers'; folder.mkdir()
    (folder/'sample.bin').write_bytes(b'a'*(64*1024)+b'b'*(64*1024)+b'c'*100)
    app=create_app(Fake(),tmp_path,{'http://localhost:8765'})
    token='test-token'; key=hashlib.sha256(token.encode()).hexdigest()
    app.state.devices[key]={'name':'test','created':time.time(),'capabilities':{'files':True}}
    scope={'type':'http','method':'GET','path':'/api/files/sample.bin','raw_path':b'/api/files/sample.bin',
           'query_string':b'', 'scheme':'http','server':('localhost',8765),'client':('127.0.0.1',1234),
           'headers':[(b'host',b'localhost:8765'),(b'authorization',b'Bearer test-token')],
           'asgi':{'version':'3.0','spec_version':'2.4'},'http_version':'1.1'}
    messages=[]; first=True
    async def receive():
        await asyncio.Event().wait()
    async def send(message):
        nonlocal first
        messages.append(message)
        if first and message['type']=='http.response.body' and message.get('body'):
            first=False
            if revocation=='device': await app.state.revoke_devices()
            else: await app.state.set_device_capability(key,'files',False)
    async def run():
        with pytest.raises(DownloadAuthorizationLost): await app(scope,receive,send)
    asyncio.run(run())
    body=b''.join(message.get('body',b'') for message in messages)
    assert len(body)==64*1024
    assert body==b'a'*(64*1024)
    headers=dict(messages[0]['headers'])
    assert int(headers[b'content-length'])>len(body)
