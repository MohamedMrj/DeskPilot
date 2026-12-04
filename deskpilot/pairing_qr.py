"""One-time QR pairing links. The ticket travels in the URL fragment, which browsers never send to servers."""
import os, threading
from pathlib import Path

QR_LIFETIME=300

def pair_url(origin, ticket):
    if not origin.startswith('https://') or not ticket: raise ValueError('An HTTPS origin and ticket are required')
    return origin+'/#pair='+ticket

def write_qr(path, url, lifetime=QR_LIFETIME):
    """Write the QR image and delete it after its short lifetime (or call the returned function to delete now)."""
    import qrcode
    path=Path(path)
    qrcode.make(url).save(path)
    def remove():
        try: path.unlink(missing_ok=True)
        except OSError: pass
    timer=threading.Timer(lifetime,remove); timer.daemon=True; timer.start()
    return remove

def open_image(path): os.startfile(path)
