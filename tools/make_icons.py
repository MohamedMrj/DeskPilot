"""Generate the app icon set (name-independent pointer mark). Run from the project root: python tools/make_icons.py"""
from pathlib import Path
from PIL import Image, ImageDraw
WEB=Path(__file__).resolve().parent.parent/'deskpilot'/'web'
SS=4  # supersampling for smooth edges
ARROW=[(.30,.17),(.30,.80),(.43,.67),(.54,.87),(.64,.82),(.53,.62),(.72,.62)]

def render(size, scale=1.0):
    n=size*SS
    top,bottom=(37,99,235),(30,58,138)
    img=Image.new('RGB',(n,n))
    px=ImageDraw.Draw(img)
    for y in range(n):
        t=y/(n-1); px.line([(0,y),(n,y)],fill=tuple(round(top[i]+(bottom[i]-top[i])*t) for i in range(3)))
    def pts(dx=0,dy=0):
        c=.5
        return [((c+(x-c)*scale+dx)*n,(c+(y-c)*scale+dy)*n) for x,y in ARROW]
    layer=Image.new('RGBA',(n,n),(0,0,0,0)); d=ImageDraw.Draw(layer)
    d.polygon(pts(.012,.018),fill=(0,0,0,70))
    d.polygon(pts(),fill=(255,255,255,255),outline=(255,255,255,255))
    img=Image.alpha_composite(img.convert('RGBA'),layer).convert('RGB')
    return img.resize((size,size),Image.LANCZOS)

if __name__=='__main__':
    render(192).save(WEB/'icon.png'); render(512).save(WEB/'icon512.png')
    render(180).save(WEB/'apple-touch-icon.png')
    render(512,scale=.72).save(WEB/'icon-maskable512.png')  # content inside the 80% safe zone
    render(256).save(WEB.parent.parent/'tools'/'deskpilot.ico',sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
    print('icons written')
