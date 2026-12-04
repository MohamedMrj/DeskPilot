import pytest
from deskpilot.pairing_qr import pair_url, write_qr

def test_url_puts_ticket_in_fragment_not_query():
    url=pair_url('https://pc.tail.ts.net','abc_DEF-123')
    assert url=='https://pc.tail.ts.net/#pair=abc_DEF-123' and '?' not in url

@pytest.mark.parametrize('origin',['http://127.0.0.1:8765','pc.tail.ts.net',''])
def test_url_requires_https(origin):
    with pytest.raises(ValueError): pair_url(origin,'t'*30)

def test_url_requires_ticket():
    with pytest.raises(ValueError): pair_url('https://pc.tail.ts.net','')

def test_qr_file_is_png_and_can_be_removed(tmp_path):
    path=tmp_path/'qr.png'
    remove=write_qr(path,pair_url('https://pc.tail.ts.net','t'*30),lifetime=3600)
    assert path.read_bytes().startswith(b'\x89PNG')
    remove(); assert not path.exists(); remove()
