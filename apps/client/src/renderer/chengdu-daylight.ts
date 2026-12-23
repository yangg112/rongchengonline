import * as THREE from 'three';

// A single equirectangular daylight field also supplies the reflections.
// Sample horizontal cloud layers on a sphere so the panorama seam closes.
export function chengduSky() {
  const canvas=document.createElement('canvas');
  canvas.width=1024;
  canvas.height=512;
  const ctx=canvas.getContext('2d')!;
  const sky=ctx.createLinearGradient(0,0,0,canvas.height);
  for (const [y,colour] of [[0,'#426d9d'],[.30,'#719ecc'],[.43,'#92b8d8'],
    [.495,'#d5e3e9'],[.518,'#dfe0d8'],[.58,'#8a857c'],[1,'#655f54']] as const) {
    sky.addColorStop(y,colour);
  }
  ctx.fillStyle=sky;
  ctx.fillRect(0,0,canvas.width,canvas.height);
  const noise=new Float32Array(128*128);
  let seed=15901;
  for(let i=0;i<noise.length;i++) {
    seed=(Math.imul(seed,1664525)+1013904223)>>>0;
    noise[i]=seed/4294967296;
  }
  function sample(x:number,y:number) {
    const i=Math.floor(x),j=Math.floor(y);
    const fx=x-i,fy=y-j;
    const u=fx*fx*(3-2*fx),v=fy*fy*(3-2*fy);
    const a=(j&127)*128,b=((j+1)&127)*128,c=i&127,d=(i+1)&127;
    return (noise[a+c]!*(1-u)+noise[a+d]!*u)*(1-v)+(noise[b+c]!*(1-u)+noise[b+d]!*u)*v;
  }
  const img=ctx.getImageData(0,0,1024,256);
  const bytes=img.data;
  for (let j=0;j<256;j++) {
    const altitude=(256-j)*Math.PI/512;
    const radius=Math.cos(altitude)/(Math.sin(altitude)+.115);
    for (let i=0;i<1024;i++) {
      const azimuth=i*Math.PI/512;
      const x=radius*Math.cos(azimuth)*1.8,y=radius*Math.sin(azimuth)*2.5;
      const cover=sample(x,y)*.51+sample(x*2.18,y*2.18)*.24+sample(x*4.39,y*4.39)*.14+
        sample(x*9.5,y*9.5)*.072+sample(x*19,y*19)*.038;
      const alpha=THREE.MathUtils.smoothstep(cover,.452,.719)*.82*Math.min(1,altitude*10);
      const light=196+cover*71;
      const at=(j*1024+i)*4;
      for (let k=0;k<3;k++) bytes[at+k]=bytes[at+k]!*(1-alpha)+(light+k*2)*alpha;
    }
  }
  ctx.putImageData(img,0,0);
  const texture=new THREE.CanvasTexture(canvas);
  texture.mapping=THREE.EquirectangularReflectionMapping;
  texture.colorSpace=THREE.SRGBColorSpace;
  return texture;
}

// Gilding and oxidised bronze share one tile. Their separate material
// coefficients determine how much of the brushed surface remains visible.
export function plazaMetalGrain() {
  const canvas=document.createElement('canvas');
  canvas.width=canvas.height=256;
  const ctx=canvas.getContext('2d')!;
  const image=ctx.createImageData(256,256);
  let seed=2323;
  for (let j=0;j<256;j++) {
    for (let i=0;i<256;i++) {
      seed=(Math.imul(seed,1664525)+1013904223)>>>0;
      const grain=seed/4294967296-.5;
      const x=i*Math.PI/128,y=j*Math.PI/128;
      const rub=.51*Math.sin(2*x+Math.sin(5*y))+.23*Math.cos(y*11-x*3)+.26*Math.sin(17*x+3*y);
      const value=225+11*rub+grain*26+4*Math.sin(y*106+Math.sin(x));
      image.data.set([value,value+rub*3,value+rub*6,255],4*(j*256+i));
    }
  }
  ctx.putImageData(image,0,0);
  const tile=new THREE.CanvasTexture(canvas);
  tile.wrapS=tile.wrapT=THREE.RepeatWrapping;
  return tile;
}

export function finishBronze(geometry:THREE.BufferGeometry,material:THREE.MeshStandardMaterial,tile:THREE.Texture) {
  const p=geometry.getAttribute('position'), n=geometry.getAttribute('normal');
  const uv=new Float32Array(p.count*2);
  for (let i=0;i<p.count;i++) {
    const nx=Math.abs(n.getX(i)),ny=Math.abs(n.getY(i)),nz=Math.abs(n.getZ(i));
    uv[i*2]=(nx>ny && nx>nz?p.getZ(i):p.getX(i))/.225;
    uv[i*2+1]=(ny>nx && ny>nz?p.getZ(i):p.getY(i))/.225;
  }
  geometry.setAttribute('uv',new THREE.BufferAttribute(uv,2));
  material.roughnessMap=material.map=tile;
}

// Keep glTF maps in sRGB. Tint albedo in linear space, with different
// finishes for shaded stone, weathered copper, gilding and curtain walls.
export function daylightFinish(material:THREE.Material,chunk:string) {
  if (!(material instanceof THREE.MeshStandardMaterial)) return;
  switch (material.name) {
    case 'taikoo-clear':
    case 'chunxi-display':
    case 'chunxi-contact':
      material.depthWrite=false;
      material.forceSinglePass=true;
      if (material.name!=='chunxi-contact') material.envMapIntensity=1.35;
      break;
    case 'chunxi-green':
      material.color.set('#447374');
      material.metalness=.53;
      material.roughness=.16;
      material.envMapIntensity=1.05;
      break;
    case 'plaza-inlay':
      material.color.set('#bdc3c9');
      material.roughness=.87;
      break;
    case 'plaza-border':
      material.color.multiplyScalar(1.49);
      break;
    case 'paving':
      if(chunk==='tianfu') material.color.set('#e1e5e8');
      break;
    case 'gallery':
      if(chunk==='museum') material.color.set('#fff1da');
      break;
    case 'ifs-pane': case 'ifs-deep': case 'ifs-blue':
      material.metalness=.68;
      material.roughness=.085;
      material.envMapIntensity=1.45;
      break;
    case 'ifs-opal':
      material.color.set('#a4bdbf');
      material.metalness=.48;
      material.roughness=.21;
      material.envMapIntensity=1.12;
      break;
    case 'ifs-warm':
      material.metalness=.46;
      material.roughness=.14;
      material.emissiveIntensity=.27;
      material.envMapIntensity=.86;
      break;
    case 'smoke': case 'glass': case 'mirror': case 'atrium': case 'canopy':
      material.metalness=material.name==='smoke'?.76:.56;
      material.roughness=material.name==='mirror'?.22:.13;
      material.envMapIntensity=1.26;
      if (chunk==='block-2-2'||chunk==='block-3-2') {
        if (material.name==='smoke') material.color.set('#54718b');
        if (material.name==='mirror') material.color.set('#607c8f');
      }
      if (chunk==='chunxi-ifs'||chunk==='block-2-2'||chunk==='block-2-1') {
        material.roughness=.075;
        material.envMapIntensity=1.38;
      }
      break;
    case 'gilt': case 'brass':
      material.color.set(material.name==='gilt'?'#ffcd6a':'#c28536');
      material.metalness=.68;
      material.roughness=.25;
      material.envMapIntensity=1.64;
      break;
    case 'patina': case 'verdigris':
      material.roughness=.47;
      material.metalness=.43;
      break;
    case 'pool':
      material.color.set('#86c2c4');
      material.roughness=.42;
      material.metalness=.63;
      material.envMapIntensity=1.1;
      break;
    case 'spray':
      material.color.set('#d3e7c6');
      break;
  }
}
