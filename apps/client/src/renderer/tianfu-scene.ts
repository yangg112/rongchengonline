import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import {
  TIANFU_BASIN, TIANFU_BUILDINGS, TIANFU_EXITS, TIANFU_FORECOURT, TIANFU_GARDENS, TIANFU_KIOSKS,
  TIANFU_MUSEUM, TIANFU_NORTH_PEDESTAL, TIANFU_PLAZA, TIANFU_RINGS, TIANFU_ROADS, TIANFU_ROAD_BRANCHES,
  tianfuGroundHeight,
} from '../simulation/tianfu-layout.ts';
import type { PlayerPosition } from '../simulation/player.js';
import type { CityScene } from './city-scene.js';
import { createQRider } from './q-rider.ts';
import type { VehicleId } from '../simulation/garage.js';
import { createRideModels, spinRide } from './ride-models.ts';
import { addTianfuRing } from './tianfu-landmarks.ts';
import { createTianfuPavingCanvas } from './tianfu-paving.ts';

const STONE = '#d6d5c9';
const EDGE = '#e9e5d4';
const ROAD = '#7a868b';
const GREEN = '#748f79';
const BRASS = '#ddb65c';
const TAU = Math.PI * 2;

export function createTianfuScene(loadRide?: (id: VehicleId)=>Promise<THREE.Group>): CityScene & {
  animatePlayer(deltaSeconds: number, distance: number, mounted: boolean): void;
  prepareRide(value: VehicleId): Promise<void>;
  selectRide(value: VehicleId): void;
} {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#cbdce2');
  scene.fog = new THREE.Fog('#cbdce2', 67, 154);
  scene.add(new THREE.HemisphereLight('#eff7f4', '#839491', 1.78));
  const sun = new THREE.DirectionalLight('#fff2d0', 2.2);
  sun.position.set(-24, 42, -19);
  scene.add(sun);

  const surface = new THREE.MeshLambertMaterial({ vertexColors: true });
  const staticGeometry: THREE.BufferGeometry[] = [];
  const batches = new Map<string, THREE.BufferGeometry[]>();
  const textures: THREE.Texture[] = [];
  const labelMaterials: THREE.Material[] = [];
  let batch = 'terrain';
  const pavingCanvas = createTianfuPavingCanvas();
  const pavingTexture = pavingCanvas ? new THREE.CanvasTexture(pavingCanvas) : undefined;
  if (pavingTexture) {
    pavingTexture.colorSpace = THREE.SRGBColorSpace;
    pavingTexture.anisotropy = 4;
    textures.push(pavingTexture);
  }
  const plazaSurface = new THREE.MeshLambertMaterial({ map: pavingTexture ?? null, color: pavingTexture ? '#ffffff' : STONE });

  function part(geometry: THREE.BufferGeometry, color: string) {
    // Merge by city block so entire batches can be culled from the camera view.
    const unindexed = geometry.index ? geometry.toNonIndexed() : geometry;
    if (unindexed !== geometry) geometry.dispose();
    const colors = new Float32Array(unindexed.getAttribute('position').count * 3);
    const tint = new THREE.Color(color);
    for (let index = 0; index < colors.length; index += 3) tint.toArray(colors, index);
    unindexed.setAttribute('color', new THREE.BufferAttribute(colors, 3));
    if (!batches.has(batch)) batches.set(batch, []);
    batches.get(batch)!.push(unindexed);
  }

  function box(x: number, y: number, z: number, w: number, h: number, d: number, color: string) {
    part(new THREE.BoxGeometry(w, h, d).translate(x, y, z), color);
  }

  function slab(x: number, z: number, width: number, depth: number, color: string, offset = 0.025, conform = false) {
    const geometry = new THREE.PlaneGeometry(width, depth,
      conform ? Math.ceil(width / 0.48) : 1, conform ? Math.ceil(depth / 0.48) : 1).rotateX(-Math.PI / 2).translate(x, 0, z);
    const positions = geometry.getAttribute('position');
    for (let index = 0; index < positions.count; index++) {
      positions.setY(index, offset + (conform ? tianfuGroundHeight(positions.getX(index), positions.getZ(index)) : 0));
    }
    geometry.computeVertexNormals();
    part(geometry, color);
  }

  function pavingCurve(curve: THREE.Curve<THREE.Vector2>, width: number, color: string, segments: number, offset = 0.065) {
    const positions = [];
    const uvs = [];
    const indices = [];
    for (let index = 0; index <= segments; index++) {
      const t = index / segments;
      const point = curve.getPoint(t);
      const direction = curve.getTangent(t);
      for (const side of [-0.5, 0.5]) {
        const x = point.x - direction.y * width * side;
        const z = point.y + direction.x * width * side;
        positions.push(x, tianfuGroundHeight(x, z) + offset, z);
        uvs.push(t, side + 0.5);
      }
      if (index > 0) {
        const vertex = index * 2;
        indices.push(vertex - 2, vertex - 1, vertex, vertex, vertex - 1, vertex + 1);
      }
    }
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
    geometry.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
    geometry.setIndex(indices);
    geometry.computeVertexNormals();
    part(geometry, color);
  }

  function ovalCurve(x: number, z: number, radiusX: number, radiusZ: number, width: number, color: string, offset?: number) {
    pavingCurve(new THREE.EllipseCurve(x, z, radiusX, radiusZ), width, color, 96, offset);
  }

  function line(x1: number, z1: number, x2: number, z2: number, width: number, color: string, offset = 0.048) {
    const start = new THREE.Vector2(x1, z1);
    const end = new THREE.Vector2(x2, z2);
    pavingCurve(new THREE.LineCurve(start, end), width, color, Math.max(1, Math.ceil(start.distanceTo(end) / 0.45)), offset);
  }

  function fillPaving(points: readonly THREE.Vector2[], color: string, offset: number) {
    const geometry = new THREE.ShapeGeometry(new THREE.Shape([...points].map((point) =>
      new THREE.Vector2(point.x, -point.y)))).rotateX(-Math.PI / 2);
    const positions = geometry.getAttribute('position');
    for (let index = 0; index < positions.count; index++) {
      positions.setY(index, tianfuGroundHeight(positions.getX(index), positions.getZ(index)) + offset);
    }
    geometry.computeVertexNormals();
    part(geometry, color);
  }

  function tree(x: number, z: number, scale: number) {
    const y = tianfuGroundHeight(x, z);
    part(new THREE.CylinderGeometry(0.10 * scale, 0.18 * scale, 2.1 * scale, 7)
      .translate(x, y + 1.05 * scale, z), '#8c8a71');
    part(new THREE.IcosahedronGeometry(1, 1).scale(1.05 * scale, 1.45 * scale, 1.05 * scale)
      .translate(x, y + 2.72 * scale, z), GREEN);
    part(new THREE.IcosahedronGeometry(1, 1).scale(0.72 * scale, 0.91 * scale, 0.74 * scale)
      .translate(x + 0.62 * scale, y + 2.50 * scale, z - 0.19 * scale), '#9dad89');
  }

  function placard(title: string, subtitle: string, x: number, y: number, z: number, yaw: number, width = 3.5,
    color = '#24494b') {
    // The labels sit in the world so the route is readable from the third-person camera.
    if (typeof document === 'undefined') return;
    const canvas = document.createElement('canvas');
    canvas.width = 512;
    canvas.height = 160;
    const context = canvas.getContext('2d');
    if (!context) return;
    context.fillStyle = color;
    context.fillRect(0, 0, 512, 160);
    context.strokeStyle = '#c5d6bc';
    context.lineWidth = 4;
    context.strokeRect(8, 8, 496, 144);
    context.textAlign = 'center';
    context.fillStyle = '#fff0d4';
    context.font = 'bold 53px "Microsoft YaHei", sans-serif';
    context.fillText(title, 256, 75, 462);
    context.fillStyle = '#c9ddcf';
    context.font = '29px "Microsoft YaHei", sans-serif';
    context.fillText(subtitle, 256, 123, 464);
    const texture = new THREE.CanvasTexture(canvas);
    texture.colorSpace = THREE.SRGBColorSpace;
    texture.anisotropy = 4;
    textures.push(texture);
    const material = new THREE.MeshBasicMaterial({ map: texture, side: THREE.DoubleSide });
    labelMaterials.push(material);
    const geometry = new THREE.PlaneGeometry(width, width * 160 / 512);
    staticGeometry.push(geometry);
    const sign = new THREE.Mesh(geometry, material);
    sign.position.set(x, y, z);
    sign.rotation.y = yaw;
    scene.add(sign);
  }

  slab(0, 0, 206, 206, '#c4c9b9', -3.85);
  const sideWidth = (160 - TIANFU_PLAZA.width) / 2;
  const endDepth = (160 - TIANFU_PLAZA.depth) / 2;
  for (const side of [-1, 1]) {
    slab(0, side * (80 - endDepth / 2), 160, endDepth, '#bfc8b8', 0);
    slab(side * (80 - sideWidth / 2), 0, sideWidth, TIANFU_PLAZA.depth, '#bfc8b8', 0);
  }
  for (const road of TIANFU_ROADS) {
    slab(road.x, road.z, road.width + 1.9, road.depth + 1.9, EDGE, 0.018);
    slab(road.x, road.z, road.width, road.depth, ROAD, 0.035);
    const horizontal = road.width > road.depth;
    const length = horizontal ? road.width : road.depth;
    for (let offset = -length / 2 + 3; offset < length / 2 - 2; offset += 4) {
      const x = road.x + (horizontal ? offset : 0);
      const z = road.z + (horizontal ? 0 : offset);
      if (TIANFU_ROADS.some((other) => other !== road && Math.abs(x - other.x) < other.width / 2 + 1
        && Math.abs(z - other.z) < other.depth / 2 + 1)) continue;
      slab(x, z, horizontal ? 1.65 : 0.10, horizontal ? 0.10 : 1.65, '#efeee0', 0.045);
    }
  }
  for (const { width, points } of TIANFU_ROAD_BRANCHES) {
    const path = new THREE.SplineCurve(points.map(({ x, z }) => new THREE.Vector2(x, z)));
    const segments = Math.ceil(path.getLength() / 0.6);
    pavingCurve(path, width + 1.7, EDGE, segments, 0.019);
    pavingCurve(path, width, ROAD, segments, 0.035);
    const length = path.getLength();
    for (let distance = 4.5; distance < length - 6; distance += 3.9) {
      const from = path.getPointAt(distance / length);
      const to = path.getPointAt((distance + 1.4) / length);
      if (TIANFU_ROADS.some((road) => Math.abs(from.x - road.x) < road.width / 2
        && Math.abs(from.y - road.z) < road.depth / 2)) continue;
      line(from.x, from.y, to.x, to.y, 0.10, EDGE, 0.052);
    }
  }
  fillPaving([
    new THREE.Vector2(-5.4, 39.2), new THREE.Vector2(5.4, 39.2), new THREE.Vector2(4.1, 44),
    new THREE.Vector2(2.4, 48.7), new THREE.Vector2(0, 52.2), new THREE.Vector2(-2.4, 48.7), new THREE.Vector2(-4.1, 44),
  ], EDGE, 0.059);
  fillPaving([
    new THREE.Vector2(-4.2, 40), new THREE.Vector2(4.2, 40), new THREE.Vector2(3.2, 44),
    new THREE.Vector2(1.5, 48), new THREE.Vector2(0, 50.2), new THREE.Vector2(-1.5, 48), new THREE.Vector2(-3.2, 44),
  ], '#c0c7af', 0.063);
  for (const z of [-35, 35]) {
    for (const x of [-14, 0, 14]) {
      for (let stripe = -2; stripe <= 2; stripe++) slab(x + stripe * 0.51, z, 0.27, 7.4, EDGE, 0.054);
    }
  }

  batch = 'plaza-pavement';
  slab(TIANFU_PLAZA.x, TIANFU_PLAZA.z, TIANFU_PLAZA.width, TIANFU_PLAZA.depth, STONE, 0, true);
  const radiusX = TIANFU_BASIN.width / 2;
  const radiusZ = TIANFU_BASIN.depth / 2;
  batch = 'plaza-inlay';
  // The recessed plaza and the two loops retain the spatial relationships of the reference.
  ovalCurve(0, 0, radiusX + 0.3, radiusZ + 0.2, 0.39, EDGE);
  ovalCurve(0, 0, radiusX + 1.1, radiusZ + 1, 0.22, '#9da89a');
  for (const side of [-1, 1]) line(0, side * 21, 0, side * 27.8, 0.105, '#b4b7a8');
  const medallion = new THREE.CircleGeometry(2.59, 64).rotateX(-Math.PI / 2);
  part(medallion.translate(0, tianfuGroundHeight(0, 0) + 0.021, 0), '#efe4d0');
  ovalCurve(0, 0, 2.56, 2.56, 0.085, BRASS, 0.04);
  const cinnabar = '#ae6148';
  ovalCurve(0, 0, 0.71, 0.71, 0.057, cinnabar, 0.047);
  for (let ray = 0; ray < 12; ray++) {
    const angle = ray * TAU / 12;
    const point = (r: number, a: number) => new THREE.Vector2(Math.cos(a) * r, Math.sin(a) * r);
    pavingCurve(new THREE.QuadraticBezierCurve(point(0.71, angle), point(1.07, angle + 0.04),
      point(1.43, angle + 0.27)), 0.102, cinnabar, 9, 0.047);
  }
  const birdOutline = [[1.59, -0.23], [1.83, -0.16], [2.03, -0.28], [2.31, -0.46], [2.20, -0.17],
    [2.04, 0.05], [2.26, 0.20], [2.38, 0.43], [2.20, 0.36], [2.02, 0.19], [1.84, 0.20],
    [1.70, 0.33], [1.70, 0.18], [1.82, 0.03], [1.73, -0.10]];
  for (let bird = 0; bird < 4; bird++) {
    const angle = bird * TAU / 4;
    fillPaving(birdOutline.map(([x, z]) => new THREE.Vector2(x!, z!).rotateAround(new THREE.Vector2(), angle)), cinnabar, 0.046);
  }

  batch = 'west-fountain';
  addTianfuRing(part, TIANFU_RINGS[0], false);
  batch = 'east-sunken-court';
  addTianfuRing(part, TIANFU_RINGS[1], true);

  batch = 'plaza-gardens';
  for (const [index, garden] of TIANFU_GARDENS.entries()) {
    const { x, z, width, depth } = garden;
    box(x, 0.10, z, width, 0.20, depth, EDGE);
    box(x, 0.19, z, width - 0.25, 0.09, depth - 0.25, '#839a6b');
    if (depth >= 10) {
      for (let offset = -depth / 2 + 2; offset < depth / 2 - 1; offset += 3.6) {
        tree(x + Math.sin(offset) * Math.min(1.2, width / 5), z + offset, 0.88 + Math.cos(offset + index) * 0.10);
      }
    }
    for (let offset = -width / 2 + 0.5; offset < width / 2 - 0.25; offset += 0.83) {
      part(new THREE.IcosahedronGeometry(1, 0).scale(0.29, 0.16, 0.28).translate(x + offset, 0.27, z + depth / 2 - 0.40),
        index % 3 ? '#a3ad71' : '#a88d62');
    }
  }
  const pedestal = TIANFU_NORTH_PEDESTAL;
  box(pedestal.x, 0.17, pedestal.z, pedestal.width, 0.34, pedestal.depth, '#d4c4a5');
  box(pedestal.x, 0.78, pedestal.z, 3.0, 0.95, 1.6, EDGE);
  box(pedestal.x, 1.30, pedestal.z, 3.4, 0.18, 1.72, '#d4c4a5');
  placard('天府广场', '成都 · 城市原点', pedestal.x, 0.81, pedestal.z + 0.811, 0, 2.55);

  batch = 'north-forecourt';
  slab(TIANFU_FORECOURT.x, TIANFU_FORECOURT.z, TIANFU_FORECOURT.width, TIANFU_FORECOURT.depth, '#cbcabd', 0.024);
  slab(0, -52, 12, 25, '#d9d5c4', 0.033);
  for (const x of [-4.8, 4.8]) line(x, -39.4, x, -59, 0.11, '#aeb3a5', 0.050);
  for (let z = -41; z >= -58; z -= 2) line(-4.7, z, 4.7, z, 0.032, '#bfc1b5', 0.044);
  for (const side of [-1, 1]) {
    for (const z of [-61, -57.3, 42]) {
      for (const offset of [0, 4, 8]) tree(side * (13 + offset), z, 0.83 + offset * 0.014);
    }
  }
  const museum = TIANFU_MUSEUM;
  const facadeZ = museum.z + museum.depth / 2;
  batch = 'science-museum';
  for (let tier = 0; tier < 5; tier++) box(0, 0.10 + 0.18 * tier, facadeZ + 1.65 - tier * 0.37, 26.5, 0.20, 3.4, EDGE);
  box(0, 4.66, museum.z, museum.width, 8.65, museum.depth, '#d8c3a6');
  box(0, 4.06, facadeZ + 0.04, 17.0, 7.2, 0.13, '#647d83');
  box(0, 7.83, facadeZ + 0.46, 18.75, 0.84, 1.51, '#b79470');
  box(0, 8.95, museum.z, 32.6, 0.34, museum.depth + 0.34, '#a8785a');
  box(0, 9.35, museum.z, 21.0, 0.59, museum.depth - 0.28, '#dfcba8');
  for (let index = -4; index <= 4; index++) {
    box(index * 1.92, 4.15, facadeZ + 0.77, 0.49, 7.18, 0.55, '#caa885');
    box(index * 1.92, 0.86, facadeZ + 0.77, 0.72, 0.38, 0.83, EDGE);
  }
  for (const side of [-1, 1]) {
    for (const x of [8.85, 14.65]) {
      box(x * side, 4.90, facadeZ + 0.36, 0.89, 8.18, 0.77, '#ddc3a1');
      box(x * side, 9.1, facadeZ + 0.36, 1.04, 0.36, 0.92, '#aa795e');
    }
    for (const x of [10.3, 11.8, 13.3]) {
      for (let floor = 2.2; floor < 8; floor += 1.60) {
        box(x * side, floor, facadeZ + 0.06, 0.87, 0.87, 0.12, '#789399');
        box(x * side, floor - 0.53, facadeZ + 0.14, 1.0, 0.10, 0.16, '#eee0c4');
      }
    }
  }
  placard(museum.name, 'SICHUAN SCIENCE AND TECHNOLOGY MUSEUM', 0, 9.94, facadeZ + 0.06, 0, 8.15, '#925944');

  batch = 'north-skyline';
  for (const [x, z, height, width, color] of [
    [-59, -89, 18, 16, '#9aaaae'], [-44, -103, 27, 10, '#95a6ab'], [-31, -93, 15, 11, '#a4b0ac'],
    [-18, -102, 22, 12, '#92a5ad'], [-6, -109, 15, 13, '#a2afad'], [8, -105, 21, 10, '#90a1aa'],
    [23, -99, 26, 13, '#9aaab0'], [41, -94, 20, 15, '#a2b0b2'], [56, -92, 25, 11, '#94a6ad'],
  ] as const) {
    box(x, height / 2, z, width, height, 9.5, color);
    box(x, height + 0.30, z, width * 0.78, 0.65, 8.7, '#b2bfbd');
    box(x, height + 0.95, z + 0.5, width * 0.42, 1.25, 5.7, color);
  }

  for (const [index, building] of TIANFU_BUILDINGS.entries()) {
    batch = `city-block-${index}`;
    const { x, z, width, depth, height, style } = building;
    const stone = ['#d7d7cd', '#c7d0ca', '#d8d1c2'][index % 3]!;
    box(x, 0.18, z, width, 0.36, depth, EDGE);
    box(x, height * 0.5, z, width - 0.6, height, depth - 0.6, stone);
    box(x, height, z, width - 0.28, 0.26, depth - 0.28, EDGE);
    box(x, height + 0.72, z, width * 0.46, 1.60, depth * 0.56, stone);
    const front = z + (depth - 0.54) / 2 * (z > 39 ? -1 : 1);
    if (style === 'tower') {
      for (let floor = 2.2; floor < height - 0.8; floor += 1.62) {
        box(x, floor, front, width - 1.3, 0.64, 0.09, '#8fa7a7');
        box(x + Math.sign(-x) * (width - 0.54) / 2, floor, z, 0.09, 0.64, depth - 1.4, '#a4b4af');
      }
    } else if (style === 'glass') {
      box(x - width * 0.44, height * 0.59, z, 0.55, height * 0.72, depth - 0.88, '#698991');
      for (let offset = -depth / 2 + 1; offset < depth / 2 - 0.5; offset += 1.35) {
        box(x - width * 0.47, height * 0.55, z + offset, 0.13, height * 0.81, 0.11, '#bacac6');
      }
      for (let floor = 2.4; floor < height; floor += 1.7) {
        box(x - width * 0.47, floor, z, 0.13, 0.11, depth - 0.95, '#a5b6b2');
      }
    } else if (style === 'museum') {
      const frontage = x + width * 0.48 - 0.33;
      box(frontage, height * 0.58, z, 0.55, height * 0.77, depth - 0.56, '#9c8161');
      box(frontage + 0.29, 2.2, z - 4.1, 0.11, 2.45, 10.5, '#607b82');
      for (let segment = 0; segment < 6; segment++) {
        const panel = new THREE.BoxGeometry(0.18, 5.25, 7.05).rotateX(segment % 2 ? 0.23 : -0.23)
          .translate(frontage + 0.34, 9.5 - 0.20 * segment, z - 10.4 + 3.9 * segment);
        part(panel, segment % 2 ? '#b29a74' : '#c6af85');
      }
      placard('成都博物馆', '天府广场西侧', frontage + 0.40, 4.68, z - 1.0, Math.PI / 2, 4.5, '#665a48');
    } else {
      for (let col = -width / 2 + 1; col < width / 2 - 0.6; col += 2) {
        box(x + col, height * 0.43, front, 0.48, height * 0.75, 0.25, EDGE);
      }
      box(x, height * 0.57, front, width - 0.36, 0.20, 0.45, '#aaafa3');
    }
  }

  batch = 'wayfinding';
  for (const exit of TIANFU_EXITS) {
    box(exit.x, 1.15, exit.z, 0.16, 2.3, 0.16, '#586e68');
    placard(exit.name, `${exit.arrow} ${exit.street}`, exit.x + Math.sin(exit.yaw) * 0.10, 2.30,
      exit.z + Math.cos(exit.yaw) * 0.10, exit.yaw);
  }
  for (const kiosk of TIANFU_KIOSKS) {
    const { x, z, width, depth, label, yaw } = kiosk;
    box(x, 0.98, z, width, 1.96, depth, '#ded7c5');
    box(x, 2.02, z, width + 0.35, 0.26, depth + 0.35, '#8fa6a1');
    const face = Math.abs(Math.sin(yaw)) > 0.5 ? width / 2 : depth / 2;
    const signX = x + Math.sin(yaw) * (face + 0.014);
    const signZ = z + Math.cos(yaw) * (face + 0.014);
    const frontage = Math.abs(Math.sin(yaw)) > 0.5 ? depth : width;
    const frame = (y: number, w: number, h: number, d: number, offset: number, color: string) =>
      part(new THREE.BoxGeometry(w, h, d).rotateY(yaw).translate(signX + Math.sin(yaw) * offset, y,
        signZ + Math.cos(yaw) * offset), color);
    frame(0.92, frontage - 0.70, 0.68, 0.035, 0.019, '#709294');
    frame(0.55, frontage - 0.64, 0.08, 0.36, 0.10, '#9c8763');
    frame(1.96, frontage + 0.14, 0.12, 0.65, 0.27, '#b49b73');
    placard(label, '配送停靠点', signX, 1.60, signZ, yaw, Math.min(2.24, frontage - 0.10));
  }
  for (const side of [-1, 1]) {
    // Low bollards indicate the playable edge at the four roads.
    for (const offset of [-3, -1, 1, 3]) {
      box(offset, 0.24, 56.45 * side, 0.18, 0.48, 0.18, '#85978e');
      box(56.45 * side, 0.24, -35 + offset, 0.18, 0.48, 0.18, '#85978e');
    }
  }
  for (const [key, geoms] of batches) {
    const merged = mergeGeometries(geoms);
    geoms.forEach((geometry) => geometry.dispose());
    if (!merged) throw new Error(`Unable to combine plaza mesh: ${key}`);
    const mesh = new THREE.Mesh(merged, key === 'plaza-pavement' ? plazaSurface : surface);
    mesh.name = key;
    scene.add(mesh);
    staticGeometry.push(merged);
  }

  const rider = createQRider();
  const rides = loadRide && createRideModels(rider.root,loadRide);
  let selectedRide: VehicleId = loadRide ? 'bicycle' : 'scooter';
  let wheelSpin=0, crankAngle=0;
  scene.add(rider.root);
  const shadowGeometry = new THREE.CircleGeometry(1, 24).rotateX(-Math.PI / 2);
  const shadowMaterial = new THREE.MeshBasicMaterial({ color: '#3d4c4a', transparent: true, opacity: 0.27, depthWrite: false });
  const shadow = new THREE.Mesh(shadowGeometry, shadowMaterial);
  const shadowUp = new THREE.Vector3(0, 1, 0);
  const groundNormal = new THREE.Vector3();
  shadow.scale.set(0.48, 1, 0.58);
  scene.add(shadow);
  let yaw = 0;
  let centerY = 0;
  let sine = 0;
  let cosine = 1;
  function footHeight(x: number, z: number) {
    return tianfuGroundHeight(rider.root.position.x + x * cosine + z * sine,
      rider.root.position.z - x * sine + z * cosine) - centerY;
  }

  return {
    scene,
    player: rider.root,
    prepareRide(value) { return rides?.prepare(value) ?? Promise.resolve(); },
    selectRide(value) {
      if (value===selectedRide) return;
      const next=rides?.get(value);
      if (rides && !next) throw Error('载具尚未加载');
      const previous=rides?.get(selectedRide);
      if (previous) previous.model.visible=false;
      selectedRide=value;
      wheelSpin=crankAngle=0;
      if (next) spinRide(next,0,0);
    },
    setPlayerTransform(position: PlayerPosition, facing: number, mounted = false) {
      centerY = tianfuGroundHeight(position.x, position.z);
      yaw = facing;
      rider.root.position.set(position.x, centerY + 0.008, position.z);
      rider.root.rotation.y = facing;
      shadow.position.set(position.x, centerY + 0.018, position.z);
      const { x, z } = position;
      groundNormal.set(tianfuGroundHeight(x - 0.1, z) - tianfuGroundHeight(x + 0.1, z), 0.2,
        tianfuGroundHeight(x, z - 0.1) - tianfuGroundHeight(x, z + 0.1)).normalize();
      shadow.quaternion.setFromUnitVectors(shadowUp, groundNormal);
      shadow.rotateY(facing);
      shadow.scale.z = mounted ? 1.05 : 0.58;
    },
    animatePlayer(deltaSeconds, distance, mounted) {
      sine = Math.sin(yaw);
      cosine = Math.cos(yaw);
      rider.update(deltaSeconds, distance, mounted, footHeight);
      const ride=rides?.get(selectedRide);
      if (ride) {
        ride.model.visible=rider.scooter.visible;
        rider.scooter.visible=false;
        if (mounted) {
          wheelSpin=(wheelSpin+distance/ride.radius)%TAU;
          if (ride.bicycle) crankAngle=(crankAngle+distance*1.37)%TAU;
          spinRide(ride,wheelSpin,crankAngle);
        }
      }
    },
    syncRemotePlayers() {},
    updateRemotePlayers() {},
    withVehicleWarmup(draw) {
      const visible = rider.scooter.visible;
      const material = rider.scooter.material;
      rider.scooter.visible = true;
      rider.scooter.frustumCulled = false;
      material.colorWrite = visible;
      material.depthWrite = visible;
      try {
        draw();
      } finally {
        rider.scooter.visible = visible;
        rider.scooter.frustumCulled = true;
        material.colorWrite = true;
        material.depthWrite = true;
      }
    },
    dispose() {
      rides?.dispose();
      rider.dispose();
      staticGeometry.forEach((geometry) => geometry.dispose());
      labelMaterials.forEach((material) => material.dispose());
      textures.forEach((texture) => texture.dispose());
      surface.dispose();
      plazaSurface.dispose();
      shadowGeometry.dispose();
      shadowMaterial.dispose();
      scene.clear();
    },
  };
}
