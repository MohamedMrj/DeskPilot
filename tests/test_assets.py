import json
from pathlib import Path
from PIL import Image

WEB=Path(__file__).resolve().parent.parent/'deskpilot'/'web'

def test_manifest_icons_exist_with_declared_sizes_and_a_maskable_one():
    manifest=json.loads((WEB/'manifest.webmanifest').read_text(encoding='utf-8'))
    assert any(i.get('purpose')=='maskable' for i in manifest['icons'])
    for icon in manifest['icons']:
        with Image.open(WEB/icon['src'].lstrip('/')) as image:
            assert 'x'.join(map(str,image.size))==icon['sizes']

def test_apple_touch_icon_is_opaque_180_square():
    with Image.open(WEB/'apple-touch-icon.png') as image:
        assert image.size==(180,180) and image.mode=='RGB'
