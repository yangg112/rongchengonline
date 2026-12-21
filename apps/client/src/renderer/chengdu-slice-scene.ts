import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import type { SliceData, SliceZone } from '../simulation/chengdu-slice.js';
import { SLICE_ORIGIN } from '../simulation/chengdu-slice.js';
import type { CityScene } from './city-scene.js';
import { createAssetLoader, loadRide, riderDimensions, routeAssetRoot } from './chengdu-assets.js';
import type { VehicleId } from '../simulation/garage.js';
import { selectLruEvictions } from './chunk-lru.js';
import { createRideModels, spinRide } from './ride-models.js';

const signageFontFamily = 'Rongcheng Noto Sans SC';
let signageFontReady: Promise<void> | undefined;

function ensureSignageFont(): Promise<void> {
  if (!signageFontReady) {
    signageFontReady = (async () => {
      const fontUrl = new URL(`${import.meta.env.BASE_URL}assets/fonts/noto-sans-sc-500.woff2`, document.baseURI).href;
      const font = new FontFace(signageFontFamily, `url("${fontUrl}")`, { weight: '500', style: 'normal' });
      await font.load();
      document.fonts.add(font);
      const sample = '春熙小食铺南街签收点老成都火锅串串香冰粉盖碗茶馆采耳熊猫周边山岚竹影咖啡拾光艺廊';
      await document.fonts.load(`500 27px "${signageFontFamily}"`, sample);
      if (!document.fonts.check(`500 27px "${signageFontFamily}"`, sample)) {
        throw new Error('Noto Sans SC signage font did not become ready');
      }
    })().catch((error: unknown) => {
      signageFontReady = undefined;
      throw error;
    });
  }
  return signageFontReady;
}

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

function createAtlas(labels: string[], subtitles: Record<number, string>, fontFamily: string): THREE.CanvasTexture {
  const canvas = document.createElement('canvas');
  canvas.width = 512;
  canvas.height = labels.length * horizontalSignHeight + Math.ceil(labels.length / 8) * verticalSignHeight;
  const context = canvas.getContext('2d')!;
  labels.forEach((label, row) => {
    for (const vertical of [false, true]) {
      const { x, y, w, h } = signCell(row, labels.length, vertical);
      const subtitle = subtitles[row];
      if (!vertical && subtitle) {
        context.fillStyle = '#293634';
        context.fillRect(x, y, w, h);
        context.textBaseline = 'middle';
        context.textAlign = 'center';
        context.fillStyle = '#f1e2c5';
        context.font = `500 27px "${fontFamily}", sans-serif`;
        context.fillText(label, x+w/2, y+22, w-40);
        context.font = `500 13px "${fontFamily}", sans-serif`;
        context.fillText(subtitle.toUpperCase(), x+w/2, y+48, w-40);
        continue;
      }
      context.fillStyle = row >= 5 ? ['#993c32', '#325955', '#815133', '#283e50'][row % 4]!
        : row === 1 ? '#813e35' : '#31534c';
      context.fillRect(x, y, w, h);
      context.strokeStyle = '#e8c788';
      context.lineWidth = vertical ? 2 : 3;
      context.strokeRect(x + 5, y + 5, w - 10, h - 10);
      context.fillStyle = '#fff0c7';
      context.font = `500 ${vertical ? 32 : 43}px "${fontFamily}", sans-serif`;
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
  texture.anisotropy = 4;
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
  const response = await fetch(routeAssetRoot + 'slice.json');
  if (!response.ok) throw new Error('Could not load the Chengdu route');
  return response.json() as Promise<SliceData>;
}

export interface SliceScene extends CityScene {
  animatePlayer(delta: number, distance: number, mounted: boolean): void;
  prepareAt(x: number, z: number): Promise<void>;
  prepareRide(value: VehicleId): Promise<void>;
  selectRide(value: VehicleId): void;
}

export async function createSliceScene(
  data: SliceData, mobile: boolean, onAssetError: (error: unknown) => void, dusk = false,
): Promise<SliceScene> {
  const scene = new THREE.Scene();
  const skyColor = dusk ? '#c5a799' : '#e5ddd1';
  scene.background = new THREE.Color(skyColor);
  scene.fog = new THREE.Fog(skyColor, mobile ? 37 : 48, mobile ? 100 : 139);
  scene.add(new THREE.HemisphereLight(dusk ? '#b9c9ef' : '#ecf3f9', '#a79480', dusk ? 1.32 : 1.83));
  const sun = new THREE.DirectionalLight(dusk ? '#ffc18d' : '#fff1d6', dusk ? 1.46 : 2.15);
  const sunOffset = new THREE.Vector3(-22, dusk ? 16 : 33, 16);
  sun.position.copy(sunOffset);
  scene.add(sun, sun.target);
  sun.shadow.autoUpdate = false;
  sun.shadow.mapSize.set(1024, 1024);
  sun.shadow.radius = 3;
  sun.shadow.bias = -.00045;
  sun.shadow.normalBias = .04;
  Object.assign(sun.shadow.camera, { left: -22, right: 22, top: 22, bottom: -22, near: 1, far: 75 });
  sun.shadow.camera.updateProjectionMatrix();
  const background = new THREE.Mesh(new THREE.SphereGeometry(230, 12, 8), new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false,
    uniforms: { upper: { value: new THREE.Color(dusk ? '#838db0' : '#a0c4dc') }, horizon: { value: new THREE.Color(skyColor) } },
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
  const loadAsset = createAssetLoader();
  await ensureSignageFont();
  const atlas = createAtlas(data.labels, data.signSubtitles ?? {}, signageFontFamily);
  const signMaterial = new THREE.MeshBasicMaterial({ map: atlas, side: THREE.DoubleSide });
  const surfaces = new THREE.MeshLambertMaterial({ vertexColors: true });
  const maxResidentChunks = mobile ? 3 : 4;
  const loaded = new Map<string, {
    group: THREE.Group; lod: THREE.Object3D[][]; signs: THREE.Mesh | undefined; level: number; lastUsed: number;
  }>();
  const pending = new Map<string, Promise<void>>();
  const failed = new Set<string>();
  const desiredZoneIds = new Set<string>();
  let disposed = false;
  let targetX = SLICE_ORIGIN.x, targetZ = SLICE_ORIGIN.z;
  function selectDesiredZones(x: number, z: number): void {
    const nearest = data.zones
      .map((zone) => ({ zone, distance: distanceToZone(x, z, zone) }))
      .filter(({ distance }) => distance < 68)
      .sort((left, right) => left.distance - right.distance)
      .slice(0, maxResidentChunks);
    desiredZoneIds.clear();
    nearest.forEach(({ zone }) => desiredZoneIds.add(zone.id));
  }
  selectDesiredZones(targetX, targetZ);
  const loadZone = (zone: SliceZone): Promise<void> => {
    const request = Promise.all([
      zone.previewOnly ? Promise.resolve(undefined) : loadAsset(zone.id + '.glb', [zone.origin[0], 0, zone.origin[1]]),
      zone.street && loadAsset(zone.street.file, [zone.street.origin[0], 0, zone.street.origin[1]]),
    ]).then(([base, street]) => {
      const group = new THREE.Group();
      if (base) group.add(base.scene);
      if (street) group.add(street.scene);
      if (disposed || !desiredZoneIds.has(zone.id)) { disposeMeshes(group); return; }
      const roots = base?.scene.children[0]?.children ?? [];
      roots.forEach((section) => batchSection(section, surfaces));
      const streetSections = street ? street.scene.children[0]?.children ?? [] : [];
      if (street && !mobile) {
        street.scene.traverse((object) => {
          if (!(object instanceof THREE.Mesh)) return;
          object.castShadow = !Array.isArray(object.material) && !object.material.transparent
            && /^LOD/.test(object.parent?.name ?? '');
          object.receiveShadow = true;
        });
        sun.target.position.copy(street.scene.position);
        sun.position.copy(sun.target.position).add(sunOffset);
        sun.shadow.needsUpdate = true;
      }
      const lod = Array.from({ length: 3 }, (_, level) =>
        [...roots, ...streetSections].filter((section) => section.name.startsWith('LOD' + level)));
      lod.forEach((models, index) => models.forEach((model) => { model.visible = index === 0; }));
      const signs = zone.previewOnly && zone.id !== 'taikoo'
        ? undefined : signsForZone(zone, signMaterial, data.labels.length);
      if (signs) scene.add(signs);
      loaded.set(zone.id, { group, lod, signs, level: 0, lastUsed: performance.now() });
      scene.add(group);
    }).finally(() => pending.delete(zone.id));
    pending.set(zone.id, request);
    return request;
  };
  const player = new THREE.Group();
  scene.add(player);
  const rides = createRideModels(player,loadRide);
  const [rider] = await Promise.all([
    loadAsset('rider.glb', [0, 0, 0], riderDimensions).then((model) => model.scene),
    rides.prepare('bicycle'),
    ...data.zones.filter((zone) => distanceToZone(SLICE_ORIGIN.x, SLICE_ORIGIN.z, zone) < 14).map(loadZone),
  ]);
  const pivot = (name: string) => rider.getObjectByName(name);
  const leftArm = pivot('leftArm'), rightArm = pivot('rightArm');
  const leftLeg = pivot('leftLeg'), rightLeg = pivot('rightLeg');
  player.add(rider);
  let selectedRide: VehicleId = 'bicycle', wheelSpin = 0, crankAngle = 0;
  const shadow = new THREE.Mesh(new THREE.CircleGeometry(.42, 18),
    new THREE.MeshBasicMaterial({ color: '#5a534b', depthWrite: false, transparent: true, opacity: .22 }));
  shadow.rotation.x = -Math.PI / 2;
  scene.add(shadow);
  shadow.position.y = .083;
  if (!data.zones.every(({ previewOnly }) => previewOnly)) {
    void loadAsset('tower339.glb', [310.62, 0, -35.05]).then(({ scene: tower }) => {
      if (disposed) { disposeMeshes(tower); return; }
      tower.traverse((object) => {
        if (object instanceof THREE.Mesh && !Array.isArray(object.material)) object.material.fog = false;
      });
      scene.add(tower);
    }).catch(onAssetError);
  }
  let phase = 0, stride = 0, seat = 0, streamDelay = 0;
  function updateZones() {
    selectDesiredZones(targetX, targetZ);
    for (const zone of data.zones) {
      const distance = distanceToZone(targetX, targetZ, zone);
      const current = loaded.get(zone.id);
      if (!current) {
        if (desiredZoneIds.has(zone.id) && distance < 68 && !pending.has(zone.id) && !failed.has(zone.id)) {
          void loadZone(zone).catch((error: unknown) => {
            failed.add(zone.id);
            onAssetError(error);
          });
        }
        continue;
      }
      if (desiredZoneIds.has(zone.id)) current.lastUsed = performance.now();
      current.group.visible = desiredZoneIds.has(zone.id) && distance < (mobile ? 90 : 125);
      const near = mobile ? 27 : 38;
      const far = mobile ? 51 : 67;
      const level = distance < near + (current.level === 0 ? 4 : 0) ? 0
        : distance < far + (current.level === 1 ? 5 : 0) ? 1 : 2;
      if (level !== current.level) {
        current.lod.forEach((models, index) => models.forEach((model) => { model.visible = index === level; }));
        current.level = level;
        if (zone.street && !mobile) sun.shadow.needsUpdate = true;
      }
      if (current.signs) current.signs.visible = level === 0;
      if (zone.street && !mobile) sun.castShadow = distance < 32;
    }
    const evictions = selectLruEvictions(
      [...loaded].map(([id, chunk]) => ({ id, lastUsed: chunk.lastUsed })),
      desiredZoneIds,
      maxResidentChunks,
    );
    for (const id of evictions) {
      const chunk = loaded.get(id);
      if (!chunk) continue;
      chunk.group.removeFromParent();
      chunk.signs?.removeFromParent();
      chunk.signs?.geometry.dispose();
      disposeMeshes(chunk.group);
      loaded.delete(id);
      sun.shadow.needsUpdate = true;
    }
  }
  return {
    scene, player,
    prepareRide: rides.prepare,
    selectRide(value) {
      if (value===selectedRide) return;
      const next=rides.get(value);
      if (!next) throw Error('载具尚未加载');
      rides.get(selectedRide)!.model.visible=false;
      selectedRide=value;
      wheelSpin=crankAngle=0;
      spinRide(next,0,0);
    },
    async prepareAt(x, z) {
      targetX = x;
      targetZ = z;
      selectDesiredZones(x, z);
      await Promise.all(data.zones
        .filter((zone) => desiredZoneIds.has(zone.id) && distanceToZone(x, z, zone) < 14)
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
    },
    animatePlayer(delta, distance, mounted) {
      const smoothing = 1 - Math.exp(-15 * delta);
      stride += ((mounted ? 0 : Math.min(1, distance / Math.max(.001, delta * 2))) - stride) * smoothing;
      seat += ((mounted ? 1 : 0) - seat) * smoothing;
      const ride=rides.get(selectedRide)!;
      ride.model.visible=mounted || seat>.12;
      if (mounted) {
        wheelSpin=(wheelSpin+distance/ride.radius)%(2*Math.PI);
        if (ride.bicycle) crankAngle=(crankAngle+distance*1.37)%(2*Math.PI);
        spinRide(ride,wheelSpin,crankAngle);
      }
      if (distance > .0001) phase += distance * 6.1;
      const swing = Math.sin(phase) * stride;
      rider.position.set(0, .23 * seat + .033 * Math.abs(swing), (ride.bicycle?-.20:-.29) * seat);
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
      rides.dispose();
      disposeMeshes(scene);
      atlas.dispose();
      signMaterial.dispose();
      surfaces.dispose();
    },
  };
}

function disposeMeshes(root: THREE.Object3D): void {
  const geometry = new Set<THREE.BufferGeometry>(), materials = new Set<THREE.Material>(), textures = new Set<THREE.Texture>();
  root.traverse((object) => {
    if (!(object instanceof THREE.Mesh)) return;
    geometry.add(object.geometry);
    for (const material of Array.isArray(object.material) ? object.material : [object.material]) {
      materials.add(material);
      for (const value of Object.values(material)) if (value instanceof THREE.Texture) textures.add(value);
    }
  });
  geometry.forEach((item) => item.dispose());
  materials.forEach((item) => item.dispose());
  textures.forEach((item) => item.dispose());
}
