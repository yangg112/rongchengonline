"""Original, fictional shop campaign art in three panels. Noto Sans SC OFL."""
from io import BytesIO
import json
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def draw_prints(out, font):
    stream = BytesIO()
    font.flavor = None
    font.save(stream)
    def face(size):
        return ImageFont.truetype(BytesIO(stream.getvalue()),size)
    width,height = 640,960
    atlas = Image.new("RGB",(width*3,height))
    for i,(ink,paper,title,caption) in enumerate([
            ("#f8e8c8","#1d4343","蜀 光","SHU   /   LIGHT"),
            ("#592626","#f1ddba","锦 织","JIN   /   TEXTILES"),
            ("#fff2d4","#953e33","漫 庭","MAN   /   COURT")]):
        img=Image.new("RGB",(width,height),paper)
        draw=ImageDraw.Draw(img)
        if i==0:
            # Snow line and overlapping ridges, rendered from analytic curves.
            draw.ellipse((300,280,535,515),fill="#f5925d")
            for j,c in enumerate(("#b3c5ae","#79a299","#467e78","#295e5e","#153c40")):
                y=518+j*87
                pts=[(x,y-112*math.sin(x/134+j*2.3)-21*math.sin(x/39+j)-6*math.sin(x/8)) for x in range(-2,645,2)]
                draw.polygon([*pts,(644,height),(-2,height)],fill=c)
                draw.line(pts,fill="#c6bd93",width=2)
        elif i==1:
            # A brocade selvedge with individually drawn parallel threads.
            for j,c in enumerate(("#b8553d","#d69656","#6b2e34","#265356","#af4d32")):
                for k in range(32):
                    draw.line([(x,420+j*98+135*math.sin(.006*x+j*.51)+k*3.0)
                               for x in range(-3,646,3)],fill=c,width=2)
        else:
            for j,c in enumerate(("#663633","#ec9667","#ffc393","#f2d9ab")):
                for n in range(7):
                    a=n*math.tau/7+j*.35
                    r=243-j*50
                    pts=[(round(318+r*(.66*math.cos(a)+math.cos(t)*math.cos(a)-.52*math.sin(t)*math.sin(a))),
                          round(615+r*(.66*math.sin(a)+math.cos(t)*math.sin(a)+.52*math.sin(t)*math.cos(a))))
                         for t in np.arange(0,math.tau,.049)]
                    draw.polygon(pts,fill=c)
            draw.ellipse((259,556,377,674),fill="#a45035")
        draw.text((320,112),title,fill=ink,font=face(90),anchor="mm")
        draw.text((320,209),caption,fill=ink,font=face(24),anchor="mm")
        draw.line((250,250,390,250),fill=ink,width=2)
        draw.rectangle((18,18,621,941),outline=ink,width=2)
        atlas.paste(img,(i*width,0))
    atlas.save(out/"chunxi-prints.jpg",quality=94,subsampling=0)
    retail_lights(out,face,font.getBestCmap())


def retail_lights(out,face,cmap):
    """One atlas for recessed shop lights and ten original fascia designs."""
    atlas=Image.new("RGB",(2048,1024))
    regions={}
    def panel(key, tile, x, y):
        atlas.paste(tile,(x,y))
        # Leave a gutter inside the solid-colour edge for the smaller mips.
        regions[key]=[(x+6)/2048,1-(y+tile.height-6)/1024,
                      (x+tile.width-6)/2048,1-(y+6)/1024]
    y,x=np.mgrid[:368,:400].astype(np.float32)
    for i,(theme,tint,options) in enumerate([
        ("books",(166,108,65),[("蜀光书房","#823522"),("蓉间书舍","#163836")]),
        ("bags",(116,83,59),[("锦织皮具","#483632"),("漫庭旅行","#254045")]),
        ("coffee",(197,130,78),[("春熙里咖啡","#733931"),("南街咖啡","#192e33")]),
        ("vases",(140,149,123),[("玉树茶器","#245250"),("蓉间陶舍","#603731")]),
        ("coat",(184,154,126),[("锦织衣坊","#583b29"),("漫庭成衣","#20292d")]),
    ]):
        # A rear reveal, grazing light across the ribs and paired warm
        # downlights. Products and the transparent front remain separate meshes.
        edge=np.minimum(np.minimum(x,400-x),np.minimum(y,368-y))
        ribs=1-.16*np.exp(-((x%24-12)/1.8)**2) if i%2==0 else 1
        light=(.34+.44*np.minimum(edge/48,1))*ribs*(1-.45*(y/368)**3)
        glow=sum(np.exp(-((x-c)/(34+.36*y))**2-y/189) for c in (102,298))
        rgb=light[:,:,None]*tint+glow[:,:,None]*(184,140,89)
        tile=Image.fromarray(np.clip(rgb,0,255).astype("uint8"))
        pen=ImageDraw.Draw(tile)
        for v in (23,30,324):
            pen.line((0,v,400,v),fill="#765339",width=3)
        for u in (102,298):
            pen.rounded_rectangle((u-22,30,u+22,36),radius=2,fill="#fff1bc")
        panel(theme,tile,i*400,0)
        for variant,(title,colour) in enumerate(options):
            if any(ord(ch) not in cmap for ch in title):
                raise ValueError("Missing shop glyph in "+title)
            tile=Image.new("RGB",(1024,130),colour)
            pen=ImageDraw.Draw(tile)
            for u in (38,986):
                pen.line((u,19,u,111),fill="#b39266",width=3)
            for k,ch in enumerate(title):
                u=512+(k-(len(title)-1)/2)*111
                pen.text((u,62),ch,font=face(83),anchor="mm",
                         stroke_width=1,fill="#fff1d2" if variant else "#ffdf9c")
            panel(theme+str(variant),tile,variant*1024,370+i*130)
    atlas.save(out/"chunxi-retail.jpg",quality=94,subsampling=0)
    (out/"chunxi-retail.json").write_text(json.dumps(regions),encoding="utf8")
