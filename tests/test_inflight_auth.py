import asyncio
import json
import threading

import httpx

from deskpilot.server import create_app

ORIGIN='http://localhost:8765'


class Fake:
    def release(self): pass


async def pair(app,client):
    import hashlib
    response=await client.post('/api/pair',headers={'Origin':ORIGIN},json={'name':'test','code':app.state.pairing['code']})
    assert response.status_code==200
    token=response.json()['token']
    await app.state.set_device_capability(hashlib.sha256(token.encode()).hexdigest(),'files',True)
    return {'Authorization':'Bearer '+token}


def test_revoking_during_upload_removes_partial_file(tmp_path):
    (tmp_path/'config.json').write_text(json.dumps({'files':True}))
    app=create_app(Fake(),tmp_path,{ORIGIN})
    async def scenario():
        entered=asyncio.Event(); resume=asyncio.Event()
        async def chunks():
            yield b'first'
            entered.set()
            await resume.wait()
            yield b'second'
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url=ORIGIN) as client:
            headers=await pair(app,client)
            upload=asyncio.create_task(client.put('/api/files/test.txt',headers=headers,content=chunks()))
            try:
                await asyncio.wait_for(entered.wait(),2)
                assert (await client.post('/api/unpair',headers=headers)).status_code==200
            finally: resume.set()
            response=await asyncio.wait_for(upload,2)
            assert response.status_code==401
            assert list((tmp_path/'transfers').iterdir())==[]
    asyncio.run(scenario())


def test_removing_file_permission_during_upload_removes_partial_file(tmp_path):
    import hashlib
    (tmp_path/'config.json').write_text(json.dumps({'files':True}))
    app=create_app(Fake(),tmp_path,{ORIGIN})
    async def scenario():
        entered=asyncio.Event(); resume=asyncio.Event()
        async def chunks():
            yield b'first'
            entered.set()
            await resume.wait()
            yield b'second'
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url=ORIGIN) as client:
            headers=await pair(app,client); token=headers['Authorization'].removeprefix('Bearer ')
            upload=asyncio.create_task(client.put('/api/files/test.txt',headers=headers,content=chunks()))
            try:
                await asyncio.wait_for(entered.wait(),2)
                await app.state.set_device_capability(hashlib.sha256(token.encode()).hexdigest(),'files',False)
            finally: resume.set()
            assert (await asyncio.wait_for(upload,2)).status_code==403
            assert list((tmp_path/'transfers').iterdir())==[]
    asyncio.run(scenario())


def test_revoking_during_metrics_sampling_denies_response(tmp_path,monkeypatch):
    import deskpilot.server as server
    entered=threading.Event(); resume=threading.Event()
    def sample():
        entered.set()
        if not resume.wait(5): raise RuntimeError('metrics test timed out')
        return {'cpu':42}
    monkeypatch.setattr(server,'metrics',sample)
    app=create_app(Fake(),tmp_path,{ORIGIN})
    async def scenario():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url=ORIGIN) as client:
            headers=await pair(app,client)
            status=asyncio.create_task(client.get('/api/status',headers=headers))
            try:
                assert await asyncio.to_thread(entered.wait,2)
                assert (await client.post('/api/unpair',headers=headers)).status_code==200
            finally: resume.set()
            response=await asyncio.wait_for(status,2)
            assert response.status_code==401
            assert 'metrics' not in response.json()
    asyncio.run(scenario())


def test_upload_quota_counts_existing_files_and_removes_partial(tmp_path,monkeypatch):
    import deskpilot.server as server
    monkeypatch.setattr(server,'MAX_TRANSFER_TOTAL',8)
    (tmp_path/'config.json').write_text(json.dumps({'files':True}))
    folder=tmp_path/'transfers'; folder.mkdir(); (folder/'existing.txt').write_bytes(b'12345')
    app=create_app(Fake(),tmp_path,{ORIGIN})
    async def scenario():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url=ORIGIN) as client:
            headers=await pair(app,client)
            assert (await client.put('/api/files/rejected.txt',headers=headers,content=b'1234')).status_code==413
            assert sorted(p.name for p in folder.iterdir())==['existing.txt']
            assert (await client.put('/api/files/accepted.txt',headers=headers,content=b'123')).status_code==200
            assert (await client.put('/api/files/full.txt',headers=headers,content=b'1')).status_code==413
            assert (folder/'existing.txt').read_bytes()==b'12345'
            assert (folder/'accepted.txt').read_bytes()==b'123'
            assert sorted(p.name for p in folder.iterdir())==['accepted.txt','existing.txt']
    asyncio.run(scenario())


def test_only_one_upload_can_run_and_slot_is_released(tmp_path):
    (tmp_path/'config.json').write_text(json.dumps({'files':True}))
    app=create_app(Fake(),tmp_path,{ORIGIN})
    async def scenario():
        entered=asyncio.Event(); resume=asyncio.Event()
        async def chunks():
            yield b'first'
            entered.set()
            await resume.wait()
            yield b'second'
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url=ORIGIN) as client:
            headers=await pair(app,client)
            first=asyncio.create_task(client.put('/api/files/first.txt',headers=headers,content=chunks()))
            try:
                await asyncio.wait_for(entered.wait(),2)
                assert (await client.put('/api/files/second.txt',headers=headers,content=b'test')).status_code==429
            finally: resume.set()
            assert (await asyncio.wait_for(first,2)).status_code==200
            assert (await client.put('/api/files/second.txt',headers=headers,content=b'test')).status_code==200
    asyncio.run(scenario())


def test_stalled_upload_times_out_and_releases_slot(tmp_path,monkeypatch):
    import deskpilot.server as server
    monkeypatch.setattr(server,'UPLOAD_IDLE_TIMEOUT',0.05)
    monkeypatch.setattr(server,'UPLOAD_TOTAL_TIMEOUT',1)
    (tmp_path/'config.json').write_text(json.dumps({'files':True}))
    app=create_app(Fake(),tmp_path,{ORIGIN})
    async def scenario():
        async def chunks():
            yield b'partial'
            await asyncio.Event().wait()
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url=ORIGIN) as client:
            headers=await pair(app,client)
            response=await asyncio.wait_for(client.put('/api/files/stalled.txt',headers=headers,content=chunks()),2)
            assert response.status_code==408
            assert list((tmp_path/'transfers').iterdir())==[]
            assert (await client.put('/api/files/next.txt',headers=headers,content=b'ok')).status_code==200
    asyncio.run(scenario())


def test_slow_upload_hits_total_deadline_even_with_regular_chunks(tmp_path,monkeypatch):
    import deskpilot.server as server
    monkeypatch.setattr(server,'UPLOAD_IDLE_TIMEOUT',0.5)
    monkeypatch.setattr(server,'UPLOAD_TOTAL_TIMEOUT',0.08)
    (tmp_path/'config.json').write_text(json.dumps({'files':True}))
    app=create_app(Fake(),tmp_path,{ORIGIN})
    async def scenario():
        async def chunks():
            for _ in range(10):
                yield b'x'
                await asyncio.sleep(0.03)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url=ORIGIN) as client:
            headers=await pair(app,client)
            response=await asyncio.wait_for(client.put('/api/files/slow.txt',headers=headers,content=chunks()),2)
            assert response.status_code==408
            assert list((tmp_path/'transfers').iterdir())==[]
    asyncio.run(scenario())
