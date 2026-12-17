import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import type { SliceData, SliceZone } from '../simulation/chengdu-slice.js';
import { SLICE_ORIGIN } from '../simulation/chengdu-slice.js';
import type { CityScene } from './city-scene.js';

const assetRoot = import.meta.env.BASE_URL + 'assets/models/v8/';
const horizontalSignHeight = 64;
const verticalSignWidth = 64;
const verticalSignHeight = 256;

function signCell(row: number, rows: number, vertical: boolean) {
  if (!vertical) return { x: 0, y: row * horizontalSignHeight, w: 512, h: horizontalSignHeight };
  return {
    x: (row % 8) * verticalSignWidth,
    y: rows * horizontalSignHeight + Math.floor(row / 8) * verticalSignHeight,
    w: verticalSignWidth,
    h: verticalSignHeight,
  };
}

function distanceToZone(x: number, z: number, zone: SliceZone): number {
  const [left, top, right, bottom] = zone.bounds;
  return Math.hypot(Math.max(left - x, x - right, 0), Math.max(top - z, z - bottom, 0));
}

function createAtlas(labels: string[]): THREE.CanvasTexture {
  const canvas = document.createElement('canvas');
  canvas.width = 512;
  canvas.height = labels.length * horizontalSignHeight + Math.ceil(labels.length / 8) * verticalSignHeight;
  const context = canvas.getContext('2d')!;
  labels.forEach((label, row) => {
    for (const vertical of [false, true]) {
      const { x, y, w, h } = signCell(row, labels.length, vertical);
      context.fillStyle = row >= 5 ? ['#993c32', '#325955', '#815133', '#283e50'][row % 4]!
        : row === 1 ? '#813e35' : '#31534c';
      context.fillRect(x, y, w, h);
      context.strokeStyle = '#e8c788';
      context.lineWidth = vertical ? 2 : 3;
      context.strokeRect(x + 5, y + 5, w - 10, h - 10);
      context.fillStyle = '#fff0c7';
      context.font = `${vertical ? 32 : 43}px "Microsoft YaHei", sans-serif`;
      context.textBaseline = 'middle';
      context.textAlign = 'center';
      if (vertical) {
        [...label].forEach((character, index) => {
          context.fillText(character, x + w / 2, y + (index + .5) * h / label.length, 47);
        });
      } else {
        const width = w * .91;
        // The raster cell is wide. Keep room for the middle strokes of short labels.
        context.save();
        context.translate(x + w * .5, y + h * .5);
        context.scale(Math.min(2, 10 / label.length), 1);
        context.fillText(label, 0, 0, width / Math.min(2, 10 / label.length));
        context.restore();
      }
    }
  });
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}

function signsForZone(zone: SliceZone, material: THREE.Material, rows: number): THREE.Mesh | undefined {
  const atlasHeight = rows * horizontalSignHeight + Math.ceil(rows / 8) * verticalSignHeight;
  const items = zone.signs.map(([x, z, y, yaw, width, row, height]) => {
    const vertical = height !== undefined && height > width;
    const cell = signCell(row, rows, vertical);
    const geometry = new THREE.PlaneGeometry(width, height ?? Math.min(.52, width * .21));
    const uv = geometry.getAttribute('uv');
    for (let index = 0; index < uv.count; index++) {
      uv.setXY(index, (cell.x + 2 + uv.getX(index) * (cell.w - 4)) / 512,
        1 - (cell.y + cell.h - 2 - uv.getY(index) * (cell.h - 4)) / atlasHeight);
    }
    return geometry.rotateY(yaw).translate(x, y, z);
  });
  if (!items.length) return;
  const geometry = mergeGeometries(items)!;
  items.forEach((item) => item.dispose());
  return new THREE.Mesh(geometry, material);
}

function batchSection(section: THREE.Object3D, material: THREE.Material): void {
  const source: THREE.Mesh[] = [];
  section.updateWorldMatrix(true, true);
  const inverse = section.matrixWorld.clone().invert();
  section.traverse((object) => {
    if (object instanceof THREE.Mesh && !(object instanceof THREE.InstancedMesh) && !Array.isArray(object.material)) {
      source.push(object);
    }
  });
  if (!source.length) return;
  const meshes = source.map((mesh) => {
    const geometry = mesh.geometry.index ? mesh.geometry.toNonIndexed() : mesh.geometry.clone();
    for (const name of Object.keys(geometry.attributes)) {
      if (name !== 'position' && name !== 'normal') geometry.deleteAttribute(name);
    }
    geometry.applyMatrix4(mesh.matrixWorld.clone().premultiply(inverse));
    const tint = (mesh.material as THREE.MeshStandardMaterial).color;
    const colors = new Float32Array(geometry.getAttribute('position').count * 3);
    for (let index = 0; index < colors.length; index += 3) tint.toArray(colors, index);
    geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3));
    return geometry;
  });
  const merged = mergeGeometries(meshes);
  meshes.forEach((geometry) => geometry.dispose());
  if (!merged) return;
  const oldMaterials = new Set<THREE.Material>();
  for (const mesh of source) {
    mesh.removeFromParent();
    mesh.geometry.dispose();
    oldMaterials.add(mesh.material as THREE.Material);
  }
  for (const old of oldMaterials) old.dispose();
  section.add(new THREE.Mesh(merged, material));
}

export async function loadSliceData(): Promise<SliceData> {
  const response = await fetch(assetRoot + 'slice.json');
  if (!response.ok) throw new Error('Could not load the Chengdu route');
  return response.json() as Promise<SliceData>;
}

export interface SliceScene extends CityScene {
  animatePlayer(delta: number, distance: number, mounted: boolean): void;
  prepareAt(x: number, z: number): Promise<void>;
}

export async function createSliceScene(data: SliceData, mobile: boolean): Promise<SliceScene> {
  const scene = new THREE.Scene();
  const skyColor = '#e2d4c1';
  scene.background = new THREE.Color(skyColor);
  scene.fog = new THREE.Fog(skyColor, mobile ? 40 : 56, mobile ? 98 : 128);
  scene.add(new THREE.HemisphereLight('#dfe9f1', '#aa8d79', 1.62));
  const sun = new THREE.DirectionalLight('#ffe3bc', 2.15);
  sun.position.set(-28, 32, 23);
  scene.add(sun);
  const background = new THREE.Mesh(new THREE.SphereGeometry(230, 12, 8), new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false,
    uniforms: { upper: { value: new THREE.Color('#9bb9ce') }, horizon: { value: new THREE.Color(skyColor) } },
    vertexShader: `varying float height;
      void main() { height = normalize(position).y; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }`,
    fragmentShader: `uniform vec3 upper; uniform vec3 horizon; varying float height;
      void main() {
        gl_FragColor = vec4(mix(horizon, upper, smoothstep(-.055, .31, height)), 1.);
        #include <colorspace_fragment>
      }`,
  }));
  background.renderOrder = -20;
  scene.add(background);
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(700, 600),
    new THREE.MeshLambertMaterial({ color: '#b4aa97' }));
  ground.rotation.x = -Math.PI / 2;
  ground.position.set(80, -.075, 0);
  scene.add(ground);
  const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
  const atlas = createAtlas(data.labels);
  const signMaterial = new THREE.MeshBasicMaterial({ map: atlas, side: THREE.DoubleSide });
  const surfaces = new THREE.MeshLambertMaterial({ vertexColors: true });
  const loaded = new Map<string, { group: THREE.Group; lod: THREE.Object3D[]; signs: THREE.Mesh | undefined; level: number }>();
  const pending = new Map<string, Promise<void>>();
  const failed = new Set<string>();
  let disposed = false;
  const loadZone = (zone: SliceZone): Promise<void> => {
    const request = loader.loadAsync(assetRoot + zone.id + '.glb').then(({ scene: group }) => {
      if (disposed) { disposeMeshes(group); return; }
      const roots = group.children[0]?.children ?? [];
      roots.forEach((section) => batchSection(section, surfaces));
      const lod = roots.filter((object) => /^LOD[012]/.test(object.name))
        .sort((a, b) => a.name.localeCompare(b.name));
      lod.forEach((level, index) => { level.visible = index === 0; });
      group.position.set(zone.origin[0], 0, zone.origin[1]);
      const signs = signsForZone(zone, signMaterial, data.labels.length);
      if (signs) scene.add(signs);
      loaded.set(zone.id, { group, lod, signs, level: 0 });
      scene.add(group);
    }).finally(() => pending.delete(zone.id));
    pending.set(zone.id, request);
    return request;
  };
  const player = new THREE.Group();
  scene.add(player);
  const [rider, scooter] = await Promise.all([
    loader.loadAsync(assetRoot + 'rider.glb').then((model) => model.scene),
    loader.loadAsync(assetRoot + 'scooter.glb').then((model) => model.scene),
    ...data.zones.filter((zone) => distanceToZone(SLICE_ORIGIN.x, SLICE_ORIGIN.z, zone) < 14).map(loadZone),
  ]);
  const pivot = (name: string) => rider.getObjectByName(name);
  const leftArm = pivot('leftArm'), rightArm = pivot('rightArm');
  const leftLeg = pivot('leftLeg'), rightLeg = pivot('rightLeg');
  player.add(rider, scooter);
  scooter.visible = false;
  const shadow = new THREE.Mesh(new THREE.CircleGeometry(.42, 18),
    new THREE.MeshBasicMaterial({ color: '#5a534b', depthWrite: false, transparent: true, opacity: .22 }));
  shadow.rotation.x = -Math.PI / 2;
  scene.add(shadow);
  shadow.position.y = .083;
  void loader.loadAsync(assetRoot + 'tower339.glb').then(({ scene: tower }) => {
    if (disposed) { disposeMeshes(tower); return; }
    tower.position.set(310.62, 0, -35.05);
    tower.traverse((object) => {
      if (object instanceof THREE.Mesh && !Array.isArray(object.material)) object.material.fog = false;
    });
    scene.add(tower);
  }).catch(() => { /* The playable route does not depend on the distant tower. */ });
  let phase = 0, stride = 0, seat = 0, streamDelay = 0;
  let targetX = SLICE_ORIGIN.x, targetZ = SLICE_ORIGIN.z;
  function updateZones() {
    for (const zone of data.zones) {
      const distance = distanceToZone(targetX, targetZ, zone);
      const current = loaded.get(zone.id);
      if (!current) {
        if (distance < 68 && !pending.has(zone.id) && !failed.has(zone.id)) {
          void loadZone(zone).catch(() => failed.add(zone.id));
        }
        continue;
      }
      current.group.visible = distance < (mobile ? 90 : 125);
      const near = mobile ? 27 : 38;
      const far = mobile ? 51 : 67;
      const level = distance < near + (current.level === 0 ? 4 : 0) ? 0
        : distance < far + (current.level === 1 ? 5 : 0) ? 1 : 2;
      if (level !== current.level) {
        current.lod.forEach((model, index) => { model.visible = index === level; });
        current.level = level;
      }
      if (current.signs) current.signs.visible = level === 0;
    }
  }
  return {
    scene, player,
    async prepareAt(x, z) {
      await Promise.all(data.zones
        .filter((zone) => distanceToZone(x, z, zone) < 14)
        .map((zone) => loaded.has(zone.id) ? Promise.resolve() : pending.get(zone.id) ?? loadZone(zone)));
    },
    setPlayerTransform(position, facing, mounted = false) {
      targetX = position.x;
      targetZ = position.z;
      player.position.set(targetX, .061, targetZ);
      player.rotation.y = facing;
      shadow.position.x = targetX;
      shadow.position.z = targetZ;
      background.position.set(targetX, 0, targetZ);
      scooter.visible = mounted || seat > .12;
    },
    animatePlayer(delta, distance, mounted) {
      const smoothing = 1 - Math.exp(-15 * delta);
      stride += ((mounted ? 0 : Math.min(1, distance / Math.max(.001, delta * 2))) - stride) * smoothing;
      seat += ((mounted ? 1 : 0) - seat) * smoothing;
      if (distance > .0001) phase += distance * 6.1;
      const swing = Math.sin(phase) * stride;
      rider.position.set(0, .38 * seat + .042 * Math.abs(swing), -.22 * seat);
      if (leftLeg && rightLeg) {
        leftLeg.rotation.x = swing * .57 - .94 * seat;
        rightLeg.rotation.x = -swing * .57 - .94 * seat;
        leftLeg.rotation.z = -.16 * seat;
        rightLeg.rotation.z = .16 * seat;
      }
      if (leftArm && rightArm) {
        leftArm.rotation.x = -swing * .36 - 1.02 * seat;
        rightArm.rotation.x = swing * .36 - 1.02 * seat;
      }
      rider.rotation.x = .13 * seat;
      streamDelay -= delta;
      if (streamDelay <= 0) { updateZones(); streamDelay = .23; }
    },
    syncRemotePlayers() {},
    updateRemotePlayers() {},
    withVehicleWarmup(draw) { draw(); },
    dispose() {
      disposed = true;
      disposeMeshes(scene);
      atlas.dispose();
      signMaterial.dispose();
      surfaces.dispose();
    },
  };
}

function disposeMeshes(root: THREE.Object3D): void {
  const geometry = new Set<THREE.BufferGeometry>(), materials = new Set<THREE.Material>();
  root.traverse((object) => {
    if (!(object instanceof THREE.Mesh)) return;
    geometry.add(object.geometry);
    for (const material of Array.isArray(object.material) ? object.material : [object.material]) materials.add(material);
  });
  geometry.forEach((item) => item.dispose());
  materials.forEach((item) => item.dispose());
}
