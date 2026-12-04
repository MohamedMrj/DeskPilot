import pytest
from deskpilot.__main__ import canonical_https_origin


@pytest.mark.parametrize(('value','expected'),[
    ('https://PC.Example.ts.net','https://pc.example.ts.net'),
    ('https://pc.example.ts.net:443','https://pc.example.ts.net'),
    ('https://pc.example.ts.net:8443','https://pc.example.ts.net:8443'),
    ('https://127.0.0.1:8443','https://127.0.0.1:8443'),
    ('https://[2001:0db8::1]:443','https://[2001:db8::1]'),
])
def test_https_origin_is_canonicalized(value,expected):
    assert canonical_https_origin(value)==expected


@pytest.mark.parametrize('value',[
    '', 'http://example.test', 'https://example.test/',
    'https://example.test/path', 'https://example.test?',
    'https://example.test#', 'https://user@example.test',
    'https://@example.test', 'https://example.test:abc',
    'https://example.test:65536', 'https://example.test:0',
    'https://example.test:', 'https://bad host.test',
    'https://example.test\n.evil.test', 'https://-bad.test',
    'https://example.test.', 'https://999.1.1.1',
    'https://[fe80::1%25eth0]', 'https://tést.example',
])
def test_https_origin_rejects_malformed_input(value):
    with pytest.raises(ValueError): canonical_https_origin(value)


def test_normalized_origin_works_with_browser_headers(tmp_path):
    from fastapi.testclient import TestClient
    from deskpilot.server import create_app
    class Fake:
        def release(self): pass
    origin=canonical_https_origin('https://PC.Example.ts.net:443')
    app=create_app(Fake(),tmp_path,{origin})
    with TestClient(app,base_url=origin) as client:
        response=client.post('/api/pair',headers={'Origin':origin},json={'name':'test','code':app.state.pairing['code']})
        assert response.status_code==200
        with client.websocket_connect('wss://pc.example.ts.net/ws',headers={'Origin':origin}) as socket:
            socket.send_json({'token':response.json()['token']})
            assert socket.receive_json()['type']=='ready'
