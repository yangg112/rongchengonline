"""Build review figures locally. Never write imagery to the game or repository."""
from pathlib import Path
import json
from argparse import ArgumentParser
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/"work/map-geometry"))
from PIL import Image, ImageDraw, ImageFont

parser = ArgumentParser(description=__doc__)
parser.add_argument("--detail", action="store_true")
parser.add_argument("--local-tiff", action="store_true")
parser.add_argument("--output", type=Path)
parser.add_argument("--previous-detail", type=Path)
args = parser.parse_args()
DETAIL = args.detail
BASE = ROOT/"outputs/chengdu-v9-l1"
OUT = args.output.resolve() if args.output else ROOT/"outputs/chengdu-v9-detail-r2" if DETAIL else BASE
DATA = ROOT/"data/processed/chengdu-core-v9"
manifest = json.loads((DATA/"manifest.json").read_bytes())
report = json.loads((OUT/"l1-v9-build-report.json").read_bytes())
font_dir = Path("C:/Windows/Fonts")
paper = "#f5f3ee"
ink = "#203b3c"
muted = "#53706b"


def font(size, bold=False):
    return ImageFont.truetype(str(font_dir/("msyhbd.ttc" if bold else "msyh.ttc")), size)


def picture(name):
    return Image.open(OUT/("l1-v9-"+name+".png")).convert("RGB")


def layer(name):
    return [i for f in manifest["layers"][name]["files"] for i in json.loads((DATA/f).read_bytes())]


def overlay(name, use_private=False):
    v = report["views"][name]
    cx, cz = v["targetXZ"]
    w,h = v["pixels"]
    step = w/v["width"]
    frame = picture(name)
    if frame.size != (w,h) or v["elevation"]!=90:
        raise ValueError("Use an uncropped north-up orthographic render")

    def project(p):
        return round(w/2+(p[0]-cx)*step),round(h/2+(p[1]-cz)*step)

    if use_private:
        from os import environ
        source = Path(environ.get("CHENGDU_TIFF", "E:/BaiduNetdiskDownload/tb239831120524.tif"))
        origin = json.loads((ROOT/"references/private/v8-traces.private.json").read_bytes())["plazaCenter"]
        Image.MAX_IMAGE_PIXELS = None
        with Image.open(source) as tif:
            u = 2*3.141592653589793*6378137/(2**14*4096)/tif.tag_v2[33550][0]/.05
            x,y = origin[0]+cx*u, origin[1]+cz*u
            dx,dy = w*u/step/2,h*u/step/2
            region = tif.crop((round(x-dx),round(y-dy),round(x+dx),round(y+dy)))
            frame = Image.blend(region.resize((w,h)).convert("RGB"),frame,.29)
    dr = ImageDraw.Draw(frame,"RGBA")
    for key,color,size in [("roads",(196,66,43,168),2),("waterAreas",(6,132,197,222),3),
                           ("rivers",(0,97,147,231),2),("parks",(27,137,59,184),2),
                           ("buildings",(231,163,20,145),1),("openSpaces",(9,108,93,248),4),
                           ("districts",(9,108,93,248),4)]:
        for item in layer(key):
            pts=[project(p) for p in (item.get("centerline") or item["outline"])]
            if "outline" in item:
                pts.append(pts[0])
            is_civic=item["id"] in ("sports-center","science-museum-main")
            dr.line(pts,fill=(250,115,14,255) if is_civic else color,width=4 if is_civic else size)
    board=Image.new("RGB",(w,h+108),paper)
    board.paste(frame)
    draw=ImageDraw.Draw(board)
    title="本地影像与正交图复核 · 禁止分发" if use_private else "北向正交复核   /   V9 · L1"
    draw.text((38,h+17),title.replace("L1","建筑细化") if DETAIL else title,font=font(30,True),fill=ink)
    draw.text((38,h+60),"道路中心线 · 朱红     水系 · 蓝     绿地 · 绿     建筑 · 金     重点轮廓 · 橙与深绿",font=font(24),fill=muted)
    draw.text((w-32,h+58),manifest["meta"]["attribution"],font=font(24),fill=muted,anchor="ra")
    board.save(OUT/(name+("-private.sat.jpg" if use_private else "-overlay.jpg")),quality=96,subsampling=0)


def heights():
    """Show both concentration of source coverage and height tiers in the same frame."""
    image = Image.new("RGB", (2500, 1490), paper)
    draw = ImageDraw.Draw(image)
    draw.text((48, 38), "建筑高度与来源    /    V9", font=font(44, True), fill=ink)
    draw.text((2450, 52), "天府广场原点    ·    北向上    ·    未经实测", anchor="ra", font=font(26), fill=muted)
    rows = layer("buildings")
    for i, (field, title, palette) in enumerate([
        ("tier", "高度分级", {"low": ("#c7d2c7", "低于 8 m"), "mid": ("#89a6a3", "8 至不足 18 m"), "high": ("#2e575f", "18 m 及以上")}),
        ("evidence", "高度依据", {"estimated": ("#d4cdc0", "估算"), "tagged-levels": ("#138679", "层数换算"), "tagged-height": ("#b45728", "OSM 高度标注")}),
    ]):
        left = 48 + i*1230
        draw.text((left, 126), title, font=font(31, True), fill=ink)
        def points(coords):
            return [(left+(x+469)*1.2, 206+(z+505)*1.2) for x,z in coords]
        draw.rectangle([left, 206, left+1168,1328], fill="#fbfaf7")
        for b in layer("waterAreas"):
            draw.polygon(points(b["outline"]), fill="#aed6e0")
        for b in layer("roads"):
            if b["class"] == "arterial":
                draw.line(points(b["centerline"]), fill="#bebdb6", width=1)
        for j,(group,(color,label)) in enumerate(palette.items()):
            features = [b for b in rows if b["height"][field] == group]
            for b in features:
                draw.polygon(points(b["outline"]), fill=color)
                for hole in b["holes"]:
                    draw.polygon(points(hole), fill="#fbfaf7")
            x = left+380*j
            draw.rectangle((x,1363,x+25,1388),fill=color)
            draw.text((x+36,1357),f"{label}   {len(features):,}",font=font(25),fill=ink)
    draw.text((48,1426),"按 27,389 条占地记录统计，含分件与外轮廓。",font=font(23),fill=muted)
    draw.text((2450,1426),manifest["meta"]["attribution"],anchor="ra",font=font(23),fill=muted)
    image.save(OUT/"v9-height-evidence.png")


def sheet():
    im=Image.new("RGB",(2160,1730),paper)
    d=ImageDraw.Draw(im)
    d.text((52,35),"成都核心区    /    建筑细化" if DETAIL else "成都核心区    /    首批城市体块",font=font(46,True),fill=ink)
    d.text((2108,51),("V9      /      BLENDER" if DETAIL else "L1    ·    V9      /      BLENDER"),anchor="ra",font=font(26,True),fill=muted)
    d.line((52,116,2108,116),fill="#bbc6c1",width=2)
    shots=[("tianfu","01    天府广场","双环与铺装"),("museum","02    四川科技馆","柱廊与中庭"),
           ("stadium","03    成都体育中心","环顶与内场"),("kuanzhai","04    宽窄巷子","院落与坡屋面"),
           ("park","05    人民公园","湖岸与步道"),("four-zone-overview","06    片区总览","城市体块")]
    if DETAIL:
        shots=[("portico","01    四川科技馆","通高柱廊与后退的玻璃立面"),("sunken","02    天府广场","东侧下沉广场与环廊"),
               ("rim","03    成都体育中心","外圈斜撑与挑檐"),("lane","04    宽窄巷子","青砖、木格窗与坡屋檐"),
               ("lakeside","05    人民公园","临湖茶座与门楼"),("four-zone-overview","06    片区总览","保留 v9 平面")]
    for index,(file,name,note) in enumerate(shots):
        x,y=52+index%3*696,155+index//3*725
        scene=picture(file)
        scene.thumbnail((665,552),Image.Resampling.LANCZOS)
        im.paste(scene,(x+(665-scene.width)//2,y+(552-scene.height)//2))
        d.text((x,y+575),name,font=font(32,True),fill=ink)
        d.text((x,y+630),note,font=font(24),fill=muted)
    d.line((52,1606,2108,1606),fill="#bbc6c1",width=2)
    d.text((52,1643),"高度含 OSM 标注、层数换算与估算。屋面细节与植被为估算。",font=font(23),fill=muted)
    d.text((2108,1643),manifest["meta"]["attribution"],anchor="ra",font=font(23),fill=muted)
    im.save(OUT/"v9-first-districts.jpg",quality=95,subsampling=0)


def pairs():
    board=Image.new("RGB",(2400,3670),paper)
    draw=ImageDraw.Draw(board)
    draw.text((56,36),"成都核心区   /   同机位对照",font=font(48,True),fill=ink)
    for x,label in ((56,"01    体量初稿"),(1220,"02    建筑细化")):
        draw.text((x,132),label,font=font(33,True),fill=muted)
    for j,(name,label) in enumerate(zip(["museum","tianfu","stadium","kuanzhai","park"],
                                        ["四川科技馆","天府广场","成都体育中心","宽窄巷子","人民公园"])):
        top=210+j*679
        draw.text((56,top),label,font=font(30,True),fill=ink)
        for x,folder in ((56,BASE),(1220,OUT)):
            shot=Image.open(folder/("l1-v9-"+name+".png")).convert("RGB")
            shot.thumbnail((1124,594),Image.Resampling.LANCZOS)
            board.paste(shot,(x+(1124-shot.width)//2,top+51))
    draw.text((56,3600),"影像未用于材质。屋脊、立面比例及植被含估算。",font=font(25),fill=muted)
    draw.text((2344,3600),manifest["meta"]["attribution"],anchor="ra",font=font(25),fill=muted)
    board.save(OUT/"v9-pairs.jpg",quality=94)


def street_pairs(previous):
    name="v9-street-corrections.jpg"
    board=Image.new("RGB",(2256,1990),paper)
    d=ImageDraw.Draw(board)
    d.text((48,29),"成都核心区   /   街景细节纠错",font=font(47,True),fill=ink)
    d.text((2208,46),"V9  /  第二轮",font=font(29,True),fill=muted,anchor="ra")
    def pic(folder,file,x,y,w,h):
        im=Image.open(folder/("l1-v9-"+file+".png")).convert("RGB")
        im.thumbnail((w,h),Image.Resampling.LANCZOS)
        board.paste(im,(x+(w-im.width)//2,y+(h-im.height)//2))
    for idx,(file,label,note) in enumerate([
        ("lane","宽窄巷子","沿原占地选择八段临街墙面，区分砖拱、木门楼、格窗和灰泥墙。"),
        ("lakeside","人民公园","调整茶社三段檐口与桌椅比例，清出入口步行空间。"),
    ]):
        top=114+idx*648
        d.line((48,top,2208,top),fill="#b5c1b8",width=2)
        d.text((48,top+15),label,font=font(29,True),fill=ink)
        d.text((48,top+60),"上一版   ·   固定机位",font=font(22),fill=muted)
        d.text((1138,top+60),"第二轮   ·   同机位",font=font(22),fill=muted)
        pic(previous,file,48,top+96,1070,486)
        pic(OUT,file,1138,top+96,1070,486)
        d.text((48,top+598),note,font=font(24),fill=muted)
    for file,x,label in [("stone-gate",48,"砖券门与内退木门"),("tea-gate",1138,"茶社门楼与步行入口")]:
        pic(OUT,file,x,1462,1070,440)
        d.text((x,1914),label,font=font(25,True),fill=ink)
    d.text((2208,1952),manifest["meta"]["attribution"],font=font(21),fill=muted,anchor="ra")
    board.save(OUT/name,quality=94,subsampling=0)


if __name__ == "__main__":
    heights()
    sheet()
    if DETAIL:
        pairs()
    if args.previous_detail:
        street_pairs(args.previous_detail)
    overlay("city-plan")
    overlay("orthographic")
    if args.local_tiff:
        overlay("orthographic",True)
