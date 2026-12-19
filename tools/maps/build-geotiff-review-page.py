"""Build the local-only GeoTIFF tile and vector review page."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "outputs/geo-2026"


def main():
    manifest = json.loads((OUTPUT / "review-manifest.json").read_text(encoding="utf-8"))
    payload = json.dumps(manifest["regions"], ensure_ascii=False).replace("</", "<\\/")
    page = f"""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="icon" href="data:,"><title>蓉城Online · GeoTIFF 核心区本地校准</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#eef0ec;color:#25302f;font:15px/1.5 system-ui,'Microsoft YaHei',sans-serif}}
header{{padding:18px 24px;background:#fff;border-bottom:1px solid #d7dad3;position:sticky;top:0;z-index:2}}
h1{{font-size:20px;margin:0 0 8px}}.note{{color:#65716c;font-size:13px}}main{{display:grid;grid-template-columns:minmax(480px,1.25fr) minmax(420px,1fr);gap:16px;padding:16px}}
section{{background:#fff;border:1px solid #d7dad3;border-radius:8px;padding:14px;min-width:0}}h2{{font-size:16px;margin:0 0 10px}}
.controls{{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:10px}}button,select{{border:1px solid #bec7c1;background:#f7f8f5;border-radius:6px;padding:7px 12px;cursor:pointer}}button.active{{background:#294d48;color:white}}button:disabled{{opacity:.45;cursor:default}}
input{{width:190px}}.map-viewport{{overflow:auto;max-height:calc(100vh - 310px);min-height:320px;background:#f5f4f0;border:1px solid #e1e3df}}canvas{{display:block;max-width:none;height:auto}}
img{{max-width:100%;height:auto;display:block;border:1px solid #e1e3df}}.runtime{{position:sticky;top:138px}}pre{{white-space:pre-wrap;font-size:12px;background:#f5f6f3;padding:10px;border-radius:6px;max-height:260px;overflow:auto}}
@media(max-width:1000px){{main{{grid-template-columns:1fr}}.runtime{{position:static}}.map-viewport{{max-height:70vh}}}}
</style>
<header><h1>成都核心区 · GeoTIFF 局部瓦片校准</h1>
<div class="note">本地审阅工具。核心区由 512px 瓦片按 1×/2×/4×分辨率切换，支持原始像素查看；全域概览使用低清图。私有影像含原始注记，只用于校准，不进入游戏材质、构建包或公开产物。OSM 矢量来源 © OpenStreetMap contributors · OpenMapTiles / OpenFreeMap · ODbL。</div></header>
<main><section><h2>本地影像与 v8 分层几何</h2><div class="controls" id="regions"></div>
<div class="controls"><button id="toggle-raster" class="active">影像底图</button><button id="toggle-vector" class="active">矢量几何</button><label for="scale">显示缩放</label><select id="scale"><option value="1" selected>原始像素 100%</option><option value="fit">适配窗口</option><option value="2">放大 200%</option></select></div>
<div class="controls"><label for="distance">模拟观察距离</label><input id="distance" type="range" min="0" max="200" value="18"><span id="lod"></span></div>
<div class="map-viewport" id="map-viewport"><canvas id="map"></canvas></div><pre id="details"></pre></section>
<section class="runtime"><h2>当前 3D 实机截图</h2><div class="note">截图来自当前游戏构建。底图中文字、图标和黄线只出现在独立校准图里，没有烘进运行时模型贴图。</div><img id="game" alt="3D runtime screenshot"><pre id="asset"></pre></section></main>
<script>
const regions={payload};
const canvas=document.querySelector('#map'),ctx=canvas.getContext('2d'),scale=document.querySelector('#scale'),viewport=document.querySelector('#map-viewport');
let selected='taikoo',showRaster=true,showVector=true,ticket=0;
const labels={{taikoo:'太古里',chunxi:'春熙路',tianfu:'天府广场',overview:'全城概览'}};
for(const [id,label] of Object.entries(labels)){{const b=document.createElement('button');b.textContent=label;b.dataset.id=id;b.onclick=()=>select(id);document.querySelector('#regions').append(b)}}
function levelFor(distance){{return distance<45?0:distance<120?1:2}}
function applyScale(){{const value=scale.value;const factor=value==='fit'?Math.min(1,(viewport.clientWidth-2)/canvas.width):Number(value);canvas.style.width=`${{Math.max(1,Math.floor(canvas.width*factor))}}px`}}
async function loadImage(src){{const img=new Image();img.src=src;await img.decode();return img}}
async function draw(){{const version=++ticket;
 if(selected==='overview'){{const img=await loadImage('chengdu-overview.jpg');if(version!==ticket)return;canvas.width=img.naturalWidth;canvas.height=img.naturalHeight;ctx.drawImage(img,0,0);canvas.dataset.tilesLoaded='overview';canvas.dataset.tileCount='0';document.querySelector('#lod').textContent=`全域低清概览 · ${{img.naturalWidth}}×${{img.naturalHeight}}`;document.querySelector('#details').textContent='全域只作为低清方位参考。进入片区后使用局部高清瓦片。';applyScale();return}}
 const r=regions[selected],distance=Number(document.querySelector('#distance').value),level=levelFor(distance),info=r.tilePyramid[level];canvas.dataset.tilesLoaded='';
 document.querySelector('#lod').textContent=`LOD ${{level}} · 1:${{info.downsample}} · ${{info.tiles}} tiles · ${{info.width}}×${{info.height}} px`;
 canvas.width=info.width;canvas.height=info.height;ctx.fillStyle='#f7f6f2';ctx.fillRect(0,0,canvas.width,canvas.height);
 canvas.dataset.tileCount='0';if(showRaster){{const countX=Math.ceil(info.width/info.tileSize),countY=Math.ceil(info.height/info.tileSize),jobs=[];canvas.dataset.tileCount=String(countX*countY);
  for(let y=0;y<countY;y++)for(let x=0;x<countX;x++)jobs.push(new Promise(resolve=>{{const img=new Image();img.onload=()=>{{if(version===ticket)ctx.drawImage(img,x*info.tileSize,y*info.tileSize);resolve()}};img.onerror=resolve;img.src=`${{selected}}/tiles/${{level}}/${{x}}_${{y}}.jpg`}}));await Promise.all(jobs);if(version!==ticket)return}}
 if(showVector){{const overlay=await loadImage(`${{selected}}/vector-overlay.png`);if(version!==ticket)return;ctx.drawImage(overlay,0,0,info.width,info.height)}}
 canvas.dataset.tilesLoaded=`${{selected}}-${{level}}-${{showRaster?'raster':'no-raster'}}-${{showVector?'vector':'no-vector'}}`;
 document.querySelector('#details').textContent=JSON.stringify({{地区:r.name,影像底图:showRaster,矢量几何:showVector,显示缩放:scale.value,游戏坐标范围:r.gameBounds,原始GeoTIFF像素范围:r.sourcePixelCrop,瓦片LOD:info,每游戏单位像素:r.cropPixelsPerGameUnit,注意:'影像注记、图标和彩色道路线只作本地几何参照，不作为游戏材质。'}},null,2);applyScale()}}
function select(id){{selected=id;document.querySelectorAll('#regions button').forEach(b=>b.classList.toggle('active',b.dataset.id===id));const overview=id==='overview';document.querySelector('#toggle-raster').disabled=overview;document.querySelector('#toggle-vector').disabled=overview;document.querySelector('#game').hidden=overview;document.querySelector('#asset').hidden=overview;if(!overview){{document.querySelector('#game').src=`runtime/${{id}}-game-1800.png`;document.querySelector('#asset').textContent=`当前实机截图与 chunk 加载审计。${{id==='taikoo'?'太古里仍为单建筑样件，非整段街区。':''}}`}}draw()}}
document.querySelector('#distance').addEventListener('input',draw);scale.addEventListener('change',applyScale);window.addEventListener('resize',applyScale);
document.querySelector('#toggle-raster').onclick=()=>{{showRaster=!showRaster;document.querySelector('#toggle-raster').classList.toggle('active',showRaster);draw()}};
document.querySelector('#toggle-vector').onclick=()=>{{showVector=!showVector;document.querySelector('#toggle-vector').classList.toggle('active',showVector);draw()}};
select('taikoo');
</script></html>"""
    (OUTPUT / "index.html").write_text(page, encoding="utf-8")
    print("created local-only outputs/geo-2026/index.html")


if __name__ == "__main__":
    main()
