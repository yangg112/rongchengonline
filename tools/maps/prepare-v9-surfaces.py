"""Author tileable PBR swatches and neutral outlined lettering. No photo inputs."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/"work"/f) for f in ("map-geometry", "geotiff-python-pkgs", "font-tools")]
import numpy as np
from PIL import Image
from fontTools.ttLib import TTFont
from fontTools.pens.basePen import BasePen

OUT = ROOT/"outputs/chengdu-v9-detail/surfaces"
OUT.mkdir(parents=True,exist_ok=True)
N = 1024
rng = np.random.default_rng(2245)
y,x = np.mgrid[:N,:N].astype("float32")/N


def noise(u,v=None):
    """Bilinear noise with wrap on both axes."""
    v = v or u
    a = rng.normal(size=(v,u)).astype("float32")
    X,Y = u*x,v*y
    i,j = X.astype(int),Y.astype(int)
    s,t = X-i,Y-j
    return ((1-s)*a[j,i]+s*a[j,(i+1)%u])*(1-t)+((1-s)*a[(j+1)%v,i]+s*a[(j+1)%v,(i+1)%u])*t


def save(key,color,value,height,roughness):
    rgb=np.clip(np.array(color)[None,None,:]*value[:,:,None],0,255)
    # Slope maps in glTF's OpenGL convention. Raster Y increases down.
    normal=np.stack([np.roll(height,1,axis=1)-np.roll(height,-1,axis=1),
                     np.roll(height,-1,axis=0)-np.roll(height,1,axis=0),np.ones_like(x)],axis=2)
    normal=127.5+127.5*normal/np.linalg.norm(normal,axis=2,keepdims=True)
    for role,im in [('base',rgb),('normal',normal),('rough',np.clip(roughness*255,0,255))]:
        Image.fromarray(im.astype("uint8")).save(OUT/f"{key}-{role}.jpg",quality=93,subsampling=0)


fine=noise(640)
grain=noise(178)*.6+noise(30)*.4
for key,color,m,n,d,stagger in [
    ("ashlar",(161,155,146),6,10,.90,False),("flag",(120,118,112),7,14,1.7,True),
    ("brick",(101,98,93),6,20,2.2,True),("ceramic",(211,185,141),14,14,.96,False),
    ("pale",(201,195,179),8,8,1.1,False),("apron",(173,167,151),4,4,1.1,False)]:
    a,b=x*m+stagger*(np.floor(y*n)%2)*.5,y*n
    seam=N*np.minimum(abs((a+.5)%1-.5)/m,abs((b+.5)%1-.5)/n)
    edge=np.clip(1-seam/(d+2),0,1)
    cells=rng.normal(size=(n,m))[b.astype(int),a.astype(int)%m]
    value=1+.045*grain+.035*fine+(.105 if stagger else .037)*cells-.41*edge
    height=.035*fine+.04*grain-.89*edge
    roughness=.76+.035*grain+.08*edge
    save(key,color,value,height,roughness)
    if key=="ashlar":
        # Same grid and shallow joints across the divided plazas.
        save("ashlar-inlay",(140,135,128),.56+.44*value,height*.45,roughness)
        save("ashlar-border",(150,145,136),.56+.44*value,height*.45,roughness)
fibre=noise(125,4)*.75+noise(400,7)*.35
save("wood",(87,58,40),1+.09*fibre+.03*fine,.06*fibre+.02*fine,.58+.06*fibre)
waves=noise(12,37)+noise(39,150)*.51+noise(76,303)*.19
save("water",(54,99,92),1+.052*waves,waves*.22,.17+.024*waves)
save("asphalt",(89,89,86),1+.06*fine+.03*grain,.059*fine,.83+.033*grain)
save("foliage",(92,113,56),1+.18*noise(22)+.14*grain+.059*fine,.135*noise(75)+.093*fine,.78+.027*grain)
save("zinc",(152,154,151),1+.028*grain+.024*fine,.012*fine,.48+.035*grain)
save("lawn",(118,135,76),1+.09*grain+.08*fine+.08*noise(9),.08*fine,.8+.05*grain)


class Outline(BasePen):
    def __init__(self,glyphs):
        super().__init__(glyphs)
        self.contours=[]
    def _moveTo(self,p):
        self.contours.append([p])
    def _lineTo(self,p):
        self.contours[-1].append(p)
    def _qCurveToOne(self,b,c):
        a=self.contours[-1][-1]
        for t in (.25,.5,.75,1):
            self._lineTo(tuple((1-t)**2*u+2*t*(1-t)*v+t*t*w for u,v,w in zip(a,b,c)))
    def _curveToOne(self,b,c,d):
        a=self.contours[-1][-1]
        for t in (.25,.5,.75,1):
            self._lineTo(tuple((1-t)**3*u+3*t*(1-t)**2*v+3*t*t*(1-t)*w+t**3*q for u,v,w,q in zip(a,b,c,d)))


font=TTFont(ROOT/"apps/client/public/assets/fonts/noto-sans-sc-500.woff2")
glyphs=font.getGlyphSet()
for name,label in (("museum-name","四川科技馆"),("park-name","湖畔茶座"),
                   ("city-museum-name","成都博物馆"),("city-museum-latin","CHENGDU MUSEUM"),
                   ("chunxi-marks","春熙里锦织蜀光蓉间玉树漫庭路步行街南段成都CHUNXIROAD")):
    text=[]
    for char in label:
        pen=Outline(glyphs)
        glyphs[font.getBestCmap()[ord(char)]].draw(pen)
        text.append([[(round(u/font["head"].unitsPerEm,5),round(v/font["head"].unitsPerEm,5))
                      for u,v in ring] for ring in pen.contours])
    (OUT/(name+".json")).write_text(json.dumps(text),encoding="utf8")

# Alpha-tested sprays of compound leaves, built from strokes and individual leaf silhouettes.
from PIL import ImageDraw
canopy=Image.new("RGBA",(N,N),(61,81,40,0))
paint=ImageDraw.Draw(canopy)
from math import pi,cos,sin
for i in range(128):
    a=rng.uniform(0,2*pi)
    r=rng.uniform(75,421)
    u,v=N/2+r*cos(a),N/2+r*sin(a)
    paint.line((N/2,N/2,u,v),fill=(66,67,38,255),width=3)
    for j in range(45):
        t=rng.uniform(0,2*pi)
        dist=rng.uniform(0,79)
        cx=u+cos(t)*dist
        cy=v+sin(t)*dist
        l=rng.uniform(10,25)
        tint=(.62+rng.uniform(0,.67))*(.8+.37*r/400)
        color=tuple(int(ch*tint) for ch in (97,121,53))+(255,)
        paint.polygon([(cx+cos(t)*f*l-sin(t)*h*l,cy+sin(t)*f*l+cos(t)*h*l)
                       for f,h in [(-1,0),(-.37,-.48),(.36,-.43),(1,0),(.27,.37),(-.41,.43)]],fill=color)
canopy.save(OUT/"spray.png")

sys.path.insert(0,str(Path(__file__).parent))
from chunxi_prints import draw_prints
draw_prints(OUT,font)
