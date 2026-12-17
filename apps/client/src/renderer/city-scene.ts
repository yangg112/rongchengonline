import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { CHUNXI_STREET_LAYOUT, DELIVERY_ROUTE, KUANZHAI_WALK_ENTRANCE } from '@rongcheng/shared';
import { createChengduHorizon } from './city-horizon.ts';
import type { PlayerPosition } from '../simulation/player.js';
import { createScooterGeometry, SCOOTER_RIDER_HEIGHT } from './shared-scooter.ts';

export interface CityScene {
  scene: THREE.Scene;
  player: THREE.Group;
  setPlayerTransform(position: PlayerPosition, facing: number, mounted?: boolean): void;
  syncRemotePlayers(players: RemotePlayerSnapshot[]): void;
  updateRemotePlayers(deltaSeconds: number): void;
  withVehicleWarmup(draw: () => void): void;
  dispose(): void;
}

export interface RemotePlayerSnapshot extends PlayerPosition {
  id: string;
  facing: number;
  mounted?: boolean;
}

// Reserve one of the 30 visible avatars for the local player.
const VISIBLE_REMOTE_PLAYER_LIMIT = 29;

function wrapRemoteAngle(angle: number): number {
  const fullTurn = Math.PI * 2;
  const wrapped = (angle + Math.PI) % fullTurn;
  return (wrapped < 0 ? wrapped + fullTurn : wrapped) - Math.PI;
}

interface BuildingStyle {
  facade: THREE.Material;
  awning: THREE.Material;
  roof: THREE.Material;
}

function addBox(
  parent: THREE.Object3D,
  name: string,
  position: [number, number, number],
  size: [number, number, number],
  material: THREE.Material,
): THREE.Mesh {
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(...size), material);
  mesh.name = name;
  mesh.position.set(...position);
  parent.add(mesh);
  return mesh;
}

function addBuilding(
  scene: THREE.Scene,
  x: number,
  z: number,
  height: number,
  style: BuildingStyle,
  windows: THREE.Material,
  name = 'street-building',
): THREE.Group {
  const building = new THREE.Group();
  building.name = name;
  building.position.set(x, 0, z);
  building.rotation.y = x < 0 ? Math.PI / 2 : -Math.PI / 2;
  scene.add(building);

  addBox(building, 'building-facade', [0, height / 2, 0], [6, height, 4.8], style.facade);
  addBox(building, 'building-roof-edge', [0, height + 0.16, 0], [6.35, 0.32, 5.15], style.roof);
  addBox(building, 'shop-awning', [0, 2.1, 2.92], [5.2, 0.2, 1.05], style.awning);
  addBox(building, 'shop-sign', [0, 1.58, 2.52], [4.5, 0.56, 0.18], style.roof);

  const floorCount = Math.max(2, Math.floor(height / 2.05) - 1);
  for (let floor = 1; floor <= floorCount; floor += 1) {
    const y = 1.1 + floor * 1.72;
    for (const windowX of [-1.65, 1.65]) {
      addBox(building, 'upper-floor-window', [windowX, y, 2.43], [1.05, 1.12, 0.1], windows);
      addBox(building, 'window-sill', [windowX, y - 0.62, 2.5], [1.28, 0.11, 0.34], style.roof);
    }
  }
  return building;
}

function addTree(
  scene: THREE.Scene,
  x: number,
  z: number,
  trunkMaterial: THREE.Material,
  canopyMaterial: THREE.Material,
): void {
  const tree = new THREE.Group();
  tree.position.set(x, 0, z);
  scene.add(tree);

  const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.15, 0.23, 2.2, 6), trunkMaterial);
  trunk.position.y = 1.1;
  tree.add(trunk);

  const upperCanopy = new THREE.Mesh(new THREE.IcosahedronGeometry(1.16, 0), canopyMaterial);
  upperCanopy.position.set(0, 3.05, 0);
  tree.add(upperCanopy);

  for (const [x, z, scale] of [[-0.8, 0, 0.82], [0.8, 0.12, 0.78], [0, -0.75, 0.76]] as const) {
    const canopy = new THREE.Mesh(new THREE.IcosahedronGeometry(0.95, 0), canopyMaterial);
    canopy.position.set(x, 2.75, z);
    canopy.scale.setScalar(scale);
    tree.add(canopy);
  }
}

function addStreetLamp(scene: THREE.Scene, x: number, z: number, metal: THREE.Material, light: THREE.Material): void {
  const lamp = new THREE.Group();
  lamp.position.set(x, 0, z);
  scene.add(lamp);

  const post = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.11, 4.5, 6), metal);
  post.position.y = 2.25;
  lamp.add(post);

  addBox(lamp, 'street-lamp-head', [0, 4.52, 0], [0.68, 0.16, 0.42], light);
}

function addStreetBench(scene: THREE.Scene, x: number, z: number, wood: THREE.Material, metal: THREE.Material): void {
  const bench = new THREE.Group();
  bench.name = 'spring-street-bench';
  bench.position.set(x, 0, z);
  scene.add(bench);
  addBox(bench, 'bench-seat', [0, 0.48, 0], [1.65, 0.14, 0.52], wood);
  addBox(bench, 'bench-back', [0, 0.82, -0.2], [1.65, 0.54, 0.12], wood);
  for (const side of [-1, 1]) {
    addBox(bench, 'bench-leg', [side * 0.62, 0.23, 0], [0.1, 0.46, 0.44], metal);
    addBox(bench, 'bench-back-support', [side * 0.62, 0.7, -0.18], [0.1, 0.74, 0.1], metal);
  }
}

function addDaciTempleLandmark(scene: THREE.Scene, materials: Map<string, THREE.Material>): THREE.Group {
  const temple = new THREE.Group();
  temple.name = 'daci-temple-courtyard';
  temple.position.set(13, 0, 8);
  scene.add(temple);

  const stone = materials.get('sidewalk')!;
  const timber = materials.get('deep-green')!;
  const roof = materials.get('tile-roof')!;
  addBox(temple, 'temple-courtyard', [0, 0.08, 0], [11, 0.16, 9], stone);
  addBox(temple, 'temple-steps', [0, 0.2, 2.55], [7.6, 0.24, 1.05], materials.get('ground')!);
  addBox(temple, 'temple-hall', [0, 2.1, -0.3], [7, 3.8, 4.2], materials.get('facade-cream')!);
  for (const x of [-2.65, -1.35, 1.35, 2.65]) {
    addBox(temple, 'temple-column', [x, 1.65, 1.86], [0.25, 3.1, 0.28], materials.get('vermilion')!);
  }
  for (const side of [-1, 1]) {
    const eave = addBox(temple, 'temple-eave', [0, 4.12, side * 1.18 - 0.3], [7.9, 0.2, 2.55], roof);
    eave.rotation.x = side * 0.38;
  }
  addBox(temple, 'temple-ridge', [0, 4.68, -0.3], [8.05, 0.25, 0.3], roof);
  addBox(temple, 'temple-signboard', [0, 2.8, 1.92], [3.6, 0.54, 0.12], timber);
  return temple;
}

const streetSignLabels = [
  ['春熙小食铺', '#96493b', '#fff0ce'],
  ['蓉城茶铺', '#e3bd7b', '#472d23'],
  ['成华大道 · 二仙桥 ↗', '#28524b', '#f1fbeb'],
  ['西巷 · 宽窄巷子方向', '#414e4e', '#f1fbeb'],
  ['春熙路站', '#236c61', '#f1fbeb'],
  [DELIVERY_ROUTE.delivery.name, '#96583a', '#fff0ce'],
] as const;

function addChengduLandmarks(scene: THREE.Scene, materials: Map<string, THREE.Material>): THREE.Texture | undefined {
  const material = (name: string) => materials.get(name)!;
  const group = (name: string, x: number, y: number, z: number, yaw = 0) => {
    const object = new THREE.Group();
    object.name = name;
    object.position.set(x, y, z);
    object.rotation.y = yaw;
    scene.add(object);
    return object;
  };

  const panda = group('ifs-panda-silhouette', 7.75, 2.45, -11, -Math.PI / 2);
  panda.scale.setScalar(1.35);
  const fur = new THREE.MeshStandardMaterial({ color: '#fdf3dc', roughness: 0.95 });
  function oval(x: number, y: number, z: number, sx: number, sy: number, sz: number, color: THREE.Material, tilt = 0) {
    const part = new THREE.Mesh(new THREE.SphereGeometry(1, 10, 8), color);
    part.position.set(x, y, z);
    part.scale.set(sx, sy, sz);
    part.rotation.z = tilt;
    panda.add(part);
  }
  const dark = material('deep-green');
  oval(-0.18, -0.67, 0.1, 0.8, 0.96, 0.56, fur, -0.24);
  oval(0.17, 0.33, 0.29, 0.7, 0.59, 0.53, fur);
  for (const side of [-1, 1]) {
    oval(0.17 + side * 0.48, 0.79, 0.28, 0.24, 0.25, 0.23, dark);
    oval(0.17 + side * 0.29, 0.36, 0.73, 0.16, 0.23, 0.09, dark, side * 0.34);
  }
  oval(0.17, 0.16, 0.82, 0.13, 0.09, 0.06, dark);
  oval(0.78, 0.03, 0.07, 0.25, 0.68, 0.26, dark, -0.52);
  oval(-0.66, -0.45, 0.28, 0.27, 0.51, 0.29, dark, 0.55);
  oval(-0.5, -1.35, 0.26, 0.31, 0.43, 0.35, dark, 0.38);
  oval(0.26, -1.25, 0.1, 0.28, 0.42, 0.29, dark, -0.45);

  const lane = group('taikoo-lane-landmark', 15.5, 0, 2, Math.PI / 2);
  addBox(lane, 'lane-plinth', [0, 0.18, 0], [5.5, 0.36, 3.7], material('sidewalk'));
  addBox(lane, 'lane-glass', [0, 1.5, 0], [5.2, 2.6, 3.45], material('window'));
  for (const x of [-2.65, -1.33, 0, 1.33, 2.65]) {
    addBox(lane, 'lane-timber', [x, 1.6, 1.76], [0.12, 2.7, 0.15], material('deep-green'));
  }
  for (const side of [-1, 1]) {
    const roof = addBox(lane, 'lane-grey-roof', [0, 3.18, side * 1.12], [5.85, 0.18, 2.55], material('asphalt'));
    roof.rotation.x = side * 0.36;
    for (let x = -2.6; x <= 2.65; x += 0.4) {
      const tile = addBox(lane, 'lane-roof-tile', [x, 3.29, side * 1.12], [0.085, 0.06, 2.48], material('lamp-metal'));
      tile.rotation.x = roof.rotation.x;
    }
  }
  addBox(lane, 'lane-roof-ridge', [0, 3.69, 0], [5.95, 0.18, 0.21], material('asphalt'));
  addBox(lane, 'lane-courtyard', [0, 0.04, 0], [8.6, 0.12, 11.8], material('pedestrian-stone'));
  for (const z of [-5.1, 5.1]) {
    addBox(lane, 'lane-courtyard-shop', [0, 1.24, z], [6.8, 2.45, 0.45], material('facade-cream'));
    addBox(lane, 'lane-courtyard-shop-awning', [0, 2.62, z + Math.sign(z) * 0.26], [6.85, 0.18, 0.6], material('awning-rust'));
  }
  for (const z of [-3.8, 3.8]) {
    addBox(lane, 'courtyard-planter', [0, 0.42, z], [2.2, 0.65, 0.72], material('deep-green'));
  }

  const food = group('chengdu-food-signs', -6.3, 0, -14.4, Math.PI / 2);
  addBox(food, 'pickup-shop-awning', [0, 2.15, 0], [4.7, 0.2, 1.05], material('awning-rust'));
  const east = group('erxianqiao-direction-sign', 18.1, 0, -6.8);
  const west = group('kuanzhai-walk-entrance', KUANZHAI_WALK_ENTRANCE.x, 0, KUANZHAI_WALK_ENTRANCE.z, Math.PI / 2);
  const metro = group('chunxi-metro-entrance', -13.2, 0, 5.6);
  addBox(metro, 'metro-forecourt', [0, 0.08, 0], [5.8, 0.16, 4.2], material('sidewalk'));
  addBox(metro, 'metro-stairwell', [0, 0.18, -0.3], [3.5, 0.18, 2.8], material('deep-green'));
  addBox(metro, 'metro-canopy', [0, 2.5, 0.25], [4.3, 0.22, 2.2], material('deep-green'));
  addBox(metro, 'metro-sign', [0, 2.92, 1.38], [3.6, 0.5, 0.12], material('vermilion'));
  const station = CHUNXI_STREET_LAYOUT.stationPlaza;
  addBox(metro, 'station-plaza-paving', [station.x - metro.position.x, 0.015, station.z - metro.position.z],
    [6.2, 0.1, 4.8], material('pedestrian-stone'));
  const stop = DELIVERY_ROUTE.delivery;
  const south = group('south-street-delivery-stop', stop.x + 1.8, 0, stop.z, -Math.PI / 2);
  addBox(south, 'delivery-stop-counter', [0, 0.54, 0], [2.15, 1.08, 0.58], material('awning-rust'));
  addBox(south, 'delivery-stop-sign', [0, 1.31, 0], [2.15, 0.45, 0.1], material('deep-green'));
  for (const sign of [east, west]) {
    addBox(sign, 'wayfinding-post', [0, 1.5, 0], [0.14, 3, 0.14], material('lamp-metal'));
    addBox(sign, 'wayfinding-board', [0, 2.72, 0], [3.54, 0.68, 0.16], material('deep-green'));
  }
  const canvas = typeof document === 'undefined' ? undefined : document.createElement('canvas');
  const context = canvas?.getContext('2d');
  if (!canvas || !context) return;
  canvas.width = 512;
  canvas.height = streetSignLabels.length * 64;
  streetSignLabels.forEach(([label, background, ink], index) => {
    const y = index * 64;
    context.fillStyle = background;
    context.fillRect(0, y, 512, 64);
    context.strokeStyle = ink;
    context.strokeRect(6, y + 5, 500, 54);
    context.fillStyle = ink;
    context.font = 'bold 37px "Microsoft YaHei", "Noto Sans CJK SC", sans-serif';
    context.textAlign = 'center';
    context.textBaseline = 'middle';
    context.fillText(label, 256, y + 33);
  });
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  const signMaterial = new THREE.MeshBasicMaterial({ map: texture });
  function placard(parent: THREE.Group, row: number, width: number, height: number, x: number, y: number, z: number, yaw = 0) {
    const geometry = new THREE.PlaneGeometry(width, height);
    const uv = geometry.getAttribute('uv');
    const rows = streetSignLabels.length;
    for (let i = 0; i < uv.count; i += 1) uv.setY(i, (rows - 1 - row + 0.025 + uv.getY(i) * 0.95) / rows);
    const mesh = new THREE.Mesh(geometry, signMaterial);
    mesh.position.set(x, y, z);
    mesh.rotation.y = yaw;
    parent.add(mesh);
  }
  placard(food, 0, 3.4, 0.55, 0.45, 1.64, 0);
  placard(food, 1, 1.35, 0.49, -1.85, 2.48, 0);
  for (const [sign, row] of [[east, 2], [west, 3]] as const) {
    placard(sign, row, 3.46, 0.62, 0, 2.72, 0.084);
    placard(sign, row, 3.46, 0.62, 0, 2.72, -0.084, Math.PI);
  }
  placard(metro, 4, 3.52, 0.44, 0, 2.92, 1.446);
  placard(south, 5, 2.04, 0.38, 0, 1.31, 0.058);
  return texture;
}

function isWithinGroup(object: THREE.Object3D, group: THREE.Object3D): boolean {
  let current: THREE.Object3D | null = object;
  while (current) {
    if (current === group) {
      return true;
    }
    current = current.parent;
  }
  return false;
}

function batchStaticMeshes(scene: THREE.Scene, separateGroups: THREE.Object3D[]): void {
  const geometriesByMaterial = new Map<THREE.Material, THREE.BufferGeometry[]>();
  const sourceMeshes: THREE.Mesh[] = [];
  scene.updateMatrixWorld(true);

  scene.traverse((object) => {
    if (
      !(object instanceof THREE.Mesh)
      || separateGroups.some((group) => isWithinGroup(object, group))
      || Array.isArray(object.material)
    ) {
      return;
    }

    const geometry = object.geometry.clone();
    geometry.applyMatrix4(object.matrixWorld);
    const materialGeometries = geometriesByMaterial.get(object.material) ?? [];
    materialGeometries.push(geometry);
    geometriesByMaterial.set(object.material, materialGeometries);
    sourceMeshes.push(object);
  });

  for (const [material, geometries] of geometriesByMaterial) {
    const mergedGeometry = mergeGeometries(geometries);
    geometries.forEach((geometry) => geometry.dispose());
    if (!mergedGeometry) {
      continue;
    }

    const batch = new THREE.Mesh(mergedGeometry, material);
    batch.name = 'static-neighborhood-batch';
    scene.add(batch);
  }

  for (const mesh of sourceMeshes) {
    mesh.parent?.remove(mesh);
    mesh.geometry.dispose();
  }
}

interface PlayerGeometrySet {
  jacket: THREE.BufferGeometry;
  head: THREE.BufferGeometry;
  backpack: THREE.BufferGeometry;
  bag: THREE.BufferGeometry;
  face: THREE.BufferGeometry;
  helmet: THREE.BufferGeometry;
  trousers: THREE.BufferGeometry;
  shoes: THREE.BufferGeometry;
  ridingJacket: THREE.BufferGeometry;
  ridingTrousers: THREE.BufferGeometry;
  ridingShoes: THREE.BufferGeometry;
}

interface PlayerPart {
  name: string;
  geometry: THREE.BufferGeometry;
  material: THREE.Material;
  position: THREE.Vector3;
}

interface RemotePlayerRenderState {
  position: THREE.Vector3;
  facing: number;
  targetPosition: PlayerPosition;
  targetFacing: number;
  mounted: boolean;
}

function createPlayerGeometrySet(): PlayerGeometrySet {
  function combine(placements: Array<{
    geometry: THREE.BufferGeometry;
    x?: number;
    y?: number;
    z?: number;
    rotationZ?: number;
    rotationX?: number;
  }>): THREE.BufferGeometry {
    const parts = placements.map(({ geometry, x = 0, y = 0, z = 0, rotationZ = 0, rotationX = 0 }) => {
      geometry.rotateZ(rotationZ);
      geometry.rotateX(rotationX);
      geometry.translate(x, y, z);
      return geometry;
    });
    const merged = mergeGeometries(parts);
    parts.forEach((part) => part.dispose());
    if (!merged) throw new Error('Could not combine rider geometry');
    return merged;
  }

  return {
    jacket: combine([
      { geometry: new THREE.CapsuleGeometry(0.36, 0.56, 4, 8), y: 1.13 },
      { geometry: new THREE.CapsuleGeometry(0.13, 0.32, 3, 6), x: -0.46, y: 1.13, z: 0.03, rotationZ: -0.44 },
      { geometry: new THREE.CapsuleGeometry(0.13, 0.32, 3, 6), x: 0.46, y: 1.13, z: 0.03, rotationZ: 0.44 },
    ]),
    head: combine([
      { geometry: new THREE.SphereGeometry(0.3, 12, 10), y: 1.84 },
      { geometry: new THREE.CylinderGeometry(0.14, 0.16, 0.2, 8), y: 1.58 },
    ]),
    backpack: combine([
      { geometry: new THREE.BoxGeometry(0.74, 0.75, 0.4), y: 1.17, z: -0.38 },
      { geometry: new THREE.BoxGeometry(0.84, 0.1, 0.44), y: 1.57, z: -0.38 },
    ]),
    bag: new THREE.BoxGeometry(0.62, 0.58, 0.08),
    face: combine([
      { geometry: new THREE.SphereGeometry(0.055, 8, 6), x: -0.105, y: 1.83, z: 0.284 },
      { geometry: new THREE.SphereGeometry(0.055, 8, 6), x: 0.105, y: 1.83, z: 0.284 },
      { geometry: new THREE.SphereGeometry(0.045, 8, 6), y: 1.72, z: 0.29 },
    ]),
    helmet: combine([
      { geometry: new THREE.SphereGeometry(0.36, 12, 8, 0, Math.PI * 2, 0, Math.PI / 2), y: 2.03 },
      { geometry: new THREE.BoxGeometry(0.76, 0.075, 0.47), y: 1.99, z: 0.015 },
    ]),
    trousers: combine([
      { geometry: new THREE.CapsuleGeometry(0.15, 0.46, 3, 6), x: -0.19, y: 0.48 },
      { geometry: new THREE.CapsuleGeometry(0.15, 0.46, 3, 6), x: 0.19, y: 0.48 },
    ]),
    shoes: combine([
      { geometry: new THREE.BoxGeometry(0.31, 0.16, 0.4), x: -0.19, y: 0.1, z: 0.08 },
      { geometry: new THREE.BoxGeometry(0.31, 0.16, 0.4), x: 0.19, y: 0.1, z: 0.08 },
    ]),
    ridingJacket: combine([
      { geometry: new THREE.CapsuleGeometry(0.33, 0.37, 4, 8), y: 1.18, z: -0.16, rotationX: 0.28 },
      ...[-1, 1].flatMap((side) => [
        { geometry: new THREE.CapsuleGeometry(0.115, 0.15, 3, 6), x: side * 0.34, y: 1.15, z: 0.08, rotationX: -0.65 },
        { geometry: new THREE.CapsuleGeometry(0.108, 0.34, 3, 6), x: side * 0.33, y: 1.08, z: 0.38, rotationX: Math.PI / 2 },
      ]),
    ]),
    ridingTrousers: combine([-1, 1].flatMap((side) => [
      { geometry: new THREE.CapsuleGeometry(0.14, 0.27, 3, 6), x: side * 0.20, y: 0.76, z: -0.08, rotationX: -1.48 },
      { geometry: new THREE.CapsuleGeometry(0.119, 0.16, 3, 6), x: side * 0.20, y: 0.57, z: 0.14, rotationX: -0.19 },
    ])),
    ridingShoes: combine([-1, 1].map((side) => ({
      geometry: new THREE.BoxGeometry(0.26, 0.14, 0.35), x: side * 0.20, y: 0.56, z: 0.18,
    }))),
  };
}

function createPlayerParts(
  materials: Map<string, THREE.Material>,
  geometries: PlayerGeometrySet,
): PlayerPart[] {
  return [
    {
      name: 'player-jacket',
      geometry: geometries.jacket,
      material: materials.get('jacket')!,
      position: new THREE.Vector3(),
    },
    {
      name: 'player-head',
      geometry: geometries.head,
      material: materials.get('skin')!,
      position: new THREE.Vector3(),
    },
    {
      name: 'messenger-backpack',
      geometry: geometries.backpack,
      material: materials.get('delivery-bag')!,
      position: new THREE.Vector3(),
    },
    {
      name: 'delivery-bag-mark',
      geometry: geometries.bag,
      material: materials.get('gold')!,
      position: new THREE.Vector3(0, 1.17, -0.617),
    },
    {
      name: 'player-face',
      geometry: geometries.face,
      material: materials.get('deep-green')!,
      position: new THREE.Vector3(),
    },
    {
      name: 'player-helmet',
      geometry: geometries.helmet,
      material: materials.get('helmet')!,
      position: new THREE.Vector3(),
    },
    {
      name: 'player-trousers',
      geometry: geometries.trousers,
      material: materials.get('trousers')!,
      position: new THREE.Vector3(),
    },
    {
      name: 'player-shoes',
      geometry: geometries.shoes,
      material: materials.get('shoes')!,
      position: new THREE.Vector3(),
    },
  ];
}

function createPlayerView(parts: PlayerPart[]): THREE.Group {
  const player = new THREE.Group();
  player.name = 'local-player';

  for (const part of parts) {
    const mesh = new THREE.Mesh(part.geometry, part.material);
    mesh.name = part.name;
    mesh.position.copy(part.position);
    player.add(mesh);
  }

  return player;
}

function createRemotePlayerInstances(
  scene: THREE.Scene,
  parts: PlayerPart[],
): { group: THREE.Group; meshes: THREE.InstancedMesh[] } {
  const group = new THREE.Group();
  group.name = 'remote-player-instances';
  const meshes = parts.map((part) => {
    const mesh = new THREE.InstancedMesh(part.geometry, part.material, VISIBLE_REMOTE_PLAYER_LIMIT);
    mesh.name = `remote-${part.name}s`;
    mesh.count = 0;
    mesh.frustumCulled = false;
    mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    group.add(mesh);
    return mesh;
  });

  scene.add(group);
  return { group, meshes };
}

export function createCityScene(): CityScene {
  const scene = new THREE.Scene();
  scene.name = 'rongcheng-neighborhood';
  scene.background = new THREE.Color('#b5c6b5');
  scene.fog = new THREE.Fog('#b5c6b5', 38, 92);

  const materials = new Map<string, THREE.Material>([
    ['ground', new THREE.MeshStandardMaterial({ color: '#c4b9a2', roughness: 1 })],
    ['asphalt', new THREE.MeshStandardMaterial({ color: '#59615c', roughness: 0.96 })],
    ['sidewalk', new THREE.MeshStandardMaterial({ color: '#d9ccb2', roughness: 1 })],
    ['pedestrian-stone', new THREE.MeshStandardMaterial({ color: '#89958f', roughness: 1 })],
    ['tile-roof', new THREE.MeshStandardMaterial({ color: '#68726d', roughness: 0.94 })],
    ['lane', new THREE.MeshStandardMaterial({ color: '#e7d59f', roughness: 1 })],
    ['crossing', new THREE.MeshStandardMaterial({ color: '#eee5cf', roughness: 1 })],
    ['vermilion', new THREE.MeshStandardMaterial({ color: '#b84c39', roughness: 0.72 })],
    ['gold', new THREE.MeshStandardMaterial({ color: '#e4b45f', roughness: 0.7 })],
    ['deep-green', new THREE.MeshStandardMaterial({ color: '#234a40', roughness: 0.86 })],
    ['awning-green', new THREE.MeshStandardMaterial({ color: '#527867', roughness: 0.88 })],
    ['awning-rust', new THREE.MeshStandardMaterial({ color: '#cf7654', roughness: 0.85 })],
    ['facade-cream', new THREE.MeshStandardMaterial({ color: '#d6bea0', roughness: 0.95 })],
    ['facade-sage', new THREE.MeshStandardMaterial({ color: '#a7b49c', roughness: 0.95 })],
    ['facade-ochre', new THREE.MeshStandardMaterial({ color: '#cda878', roughness: 0.92 })],
    ['facade-pink', new THREE.MeshStandardMaterial({ color: '#c58f7b', roughness: 0.94 })],
    ['window', new THREE.MeshStandardMaterial({ color: '#456b70', roughness: 0.3, metalness: 0.15 })],
    ['tree-trunk', new THREE.MeshStandardMaterial({ color: '#73543b', roughness: 1 })],
    ['tree-canopy', new THREE.MeshStandardMaterial({ color: '#557b59', roughness: 1 })],
    ['lamp-metal', new THREE.MeshStandardMaterial({ color: '#425851', metalness: 0.4, roughness: 0.6 })],
    ['lamp-light', new THREE.MeshStandardMaterial({ color: '#efc77d', emissive: '#8a612d', emissiveIntensity: 0.28 })],
    ['jacket', new THREE.MeshStandardMaterial({ color: '#d36f4d', roughness: 0.9 })],
    ['skin', new THREE.MeshStandardMaterial({ color: '#e9b98d', roughness: 0.95 })],
    ['helmet', new THREE.MeshStandardMaterial({ color: '#237e77', roughness: 0.72, metalness: 0.06 })],
    ['trousers', new THREE.MeshStandardMaterial({ color: '#38454a', roughness: 0.94 })],
    ['shoes', new THREE.MeshStandardMaterial({ color: '#273237', roughness: 0.94 })],
    ['delivery-bag', new THREE.MeshStandardMaterial({ color: '#a94f3b', roughness: 0.92 })],
  ]);

  const ground = new THREE.Mesh(
    new THREE.BoxGeometry(64, 0.2, 64),
    materials.get('ground')!,
  );
  ground.name = 'neighborhood-ground';
  ground.position.y = -0.14;
  ground.receiveShadow = true;
  scene.add(ground);

  const { promenadeWidth, sideRoadX, sideRoadWidth, crossStreetZ, crossStreetWidth } = CHUNXI_STREET_LAYOUT;
  addBox(scene, 'chunxi-pedestrian-spine', [0, 0, 0], [promenadeWidth, 0.12, 62], materials.get('pedestrian-stone')!);
  addBox(scene, 'north-south-road-west', [-sideRoadX, 0.01, 0], [sideRoadWidth, 0.1, 62], materials.get('asphalt')!);
  addBox(scene, 'north-south-road-east', [sideRoadX, 0.01, 0], [sideRoadWidth, 0.1, 62], materials.get('asphalt')!);
  for (const side of [-1, 1]) {
    addBox(scene, side < 0 ? 'west-promenade-edge' : 'east-promenade-edge', [side * 5.7, 0.02, 0], [2.3, 0.16, 62], materials.get('sidewalk')!);
  }
  for (const z of crossStreetZ) {
    addBox(scene, z < 0 ? 'north-cross-street' : 'south-cross-street', [0, 0.03, z], [64, 0.12, crossStreetWidth], materials.get('asphalt')!);
    addBox(scene, 'cross-street-sidewalk', [0, 0.08, z + (z < 0 ? -3.6 : 3.6)], [64, 0.14, 1.7], materials.get('sidewalk')!);
    for (let stripe = 0; stripe < 12; stripe += 1) {
      addBox(scene, 'promenade-crossing-stripe', [-4.2 + stripe * 0.76, 0.13, z], [0.46, 0.025, 3.1], materials.get('crossing')!);
    }
  }
  for (const x of [-sideRoadX, sideRoadX]) {
    for (const z of crossStreetZ) {
      addBox(scene, 'neighborhood-intersection-crosswalk', [x, 0.15, z], [3.2, 0.025, 3.7], materials.get('crossing')!);
    }
  }
  for (const z of [-22, -19, -11, -3, 5, 13, 19, 22]) {
    addBox(scene, 'promenade-stone-joint', [0, 0.067, z], [8.6, 0.012, 0.08], materials.get('ground')!);
  }
  for (const side of [-1, 1]) {
    addBox(scene, 'promenade-edge-inlay', [side * 4.32, 0.068, 0], [0.12, 0.014, 60], materials.get('deep-green')!);
    for (const z of [-7, 7]) {
      addStreetBench(scene, side * 3.28, z, materials.get('deep-green')!, materials.get('lamp-metal')!);
    }
  }

  const styles: BuildingStyle[] = [
    { facade: materials.get('facade-cream')!, awning: materials.get('awning-rust')!, roof: materials.get('vermilion')! },
    { facade: materials.get('facade-sage')!, awning: materials.get('awning-green')!, roof: materials.get('deep-green')! },
    { facade: materials.get('facade-ochre')!, awning: materials.get('awning-rust')!, roof: materials.get('gold')! },
    { facade: materials.get('facade-pink')!, awning: materials.get('awning-green')!, roof: materials.get('vermilion')! },
  ];

  const buildingPositions = [-20, -11, -3, 5, 13, 20];
  buildingPositions.forEach((z, index) => {
    const style = styles[index % styles.length]!;
    const height = 8 + (index % 3) * 2.2;
    addBuilding(scene, -10.3, z, height, style, materials.get('window')!, index === 0 ? 'chunxi-pickup-shop-block' : 'west-commercial-block');
    addBuilding(
      scene,
      10.3,
      z,
      index === 1 ? 21 : height - 0.8,
      styles[(index + 1) % styles.length]!,
      materials.get('window')!,
      index === 1 ? 'ifs-commerce-tower' : 'east-commercial-block',
    );
  });

  for (const side of [-1, 1]) {
    const treeRows = side < 0 ? [-24, -7, 7, 24] : [-24, 7, 24];
    for (const z of treeRows) {
      addTree(scene, side * 6.1, z, materials.get('tree-trunk')!, materials.get('tree-canopy')!);
    }
    const lampRows = side < 0 ? [-21, -5, 5, 21] : [-21, 5, 26];
    for (const z of lampRows) {
      addStreetLamp(scene, side * 4.35, z, materials.get('lamp-metal')!, materials.get('lamp-light')!);
    }
  }

  addDaciTempleLandmark(scene, materials);
  const streetSignTexture = addChengduLandmarks(scene, materials);
  const horizon = createChengduHorizon();
  scene.add(horizon);

  const hemisphere = new THREE.HemisphereLight('#edf2df', '#68705a', 2.15);
  scene.add(hemisphere);

  const sunlight = new THREE.DirectionalLight('#ffe2ad', 2.15);
  sunlight.position.set(-12, 22, 10);
  scene.add(sunlight);

  const playerGeometry = createPlayerGeometrySet();
  const playerParts = createPlayerParts(materials, playerGeometry);
  const player = createPlayerView(playerParts);
  const ridingParts = new Map<string, { geometry?: THREE.BufferGeometry; y?: number; z?: number }>([
    ['player-jacket', { geometry: playerGeometry.ridingJacket }],
    ['player-trousers', { geometry: playerGeometry.ridingTrousers }],
    ['player-shoes', { geometry: playerGeometry.ridingShoes }],
    ['player-head', { y: -0.16, z: 0.05 }],
    ['player-face', { y: -0.16, z: 0.05 }],
    ['player-helmet', { y: -0.16, z: 0.05 }],
    ['messenger-backpack', { y: -0.12, z: -0.13 }],
    ['delivery-bag-mark', { y: -0.12, z: -0.13 }],
  ]);
  scene.add(player);
  const remotePlayerInstances = createRemotePlayerInstances(scene, playerParts);
  const scooterGeometry = createScooterGeometry();
  const scooterMaterial = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.84 });
  const localScooter = new THREE.Mesh(scooterGeometry, scooterMaterial);
  localScooter.name = 'local-shared-scooter';
  localScooter.visible = false;
  player.add(localScooter);
  const remoteScooterMaterial = scooterMaterial.clone();
  const remoteScooters = new THREE.InstancedMesh(scooterGeometry, remoteScooterMaterial, VISIBLE_REMOTE_PLAYER_LIMIT);
  remoteScooters.name = 'remote-shared-scooters';
  remoteScooters.count = 0;
  remoteScooters.frustumCulled = false;
  remoteScooters.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  remotePlayerInstances.group.add(remoteScooters);
  const remotePlayers = new Map<string, RemotePlayerRenderState>();
  batchStaticMeshes(scene, [horizon, player, remotePlayerInstances.group]);

  const playerRotation = new THREE.Quaternion();
  const playerScale = new THREE.Vector3(1, 1, 1);
  const playerPosition = new THREE.Vector3();
  const playerMatrix = new THREE.Matrix4();
  const partMatrix = new THREE.Matrix4();
  const hiddenScooter = new THREE.Matrix4().makeTranslation(0, -200, 0);

  function updateRemotePlayerMatrices(deltaSeconds: number, membershipChanged = false): void {
    const response = 1 - Math.exp(-18 * Math.max(0, deltaSeconds));
    let matricesChanged = membershipChanged;
    let instanceIndex = 0;
    let anyScooters = false;

    for (const remotePlayer of remotePlayers.values()) {
      anyScooters ||= remotePlayer.mounted;
      const offsetX = remotePlayer.targetPosition.x - remotePlayer.position.x;
      const offsetZ = remotePlayer.targetPosition.z - remotePlayer.position.z;
      const turn = wrapRemoteAngle(remotePlayer.targetFacing - remotePlayer.facing);
      const hasOffset = offsetX !== 0 || offsetZ !== 0 || Math.abs(turn) > 1e-10;
      if (!membershipChanged && !hasOffset) {
        instanceIndex += 1;
        continue;
      }

      const settled = Math.abs(offsetX) < 0.001 && Math.abs(offsetZ) < 0.001 && Math.abs(turn) < 0.001;
      const blend = settled ? 1 : response;
      remotePlayer.position.x += offsetX * blend;
      remotePlayer.position.z += offsetZ * blend;
      remotePlayer.facing = settled
        ? remotePlayer.targetFacing
        : wrapRemoteAngle(remotePlayer.facing + turn * blend);
      playerPosition.set(remotePlayer.position.x, 0, remotePlayer.position.z);
      playerRotation.setFromAxisAngle(THREE.Object3D.DEFAULT_UP, remotePlayer.facing);
      playerMatrix.compose(playerPosition, playerRotation, playerScale);

      remoteScooters.setMatrixAt(instanceIndex, remotePlayer.mounted ? playerMatrix : hiddenScooter);
      const riderHeight = remotePlayer.mounted ? SCOOTER_RIDER_HEIGHT : 0;
      playerParts.forEach((part, partIndex) => {
        partMatrix.makeTranslation(part.position.x, part.position.y + riderHeight, part.position.z);
        partMatrix.premultiply(playerMatrix);
        remotePlayerInstances.meshes[partIndex]!.setMatrixAt(instanceIndex, partMatrix);
      });

      matricesChanged = true;
      instanceIndex += 1;
    }

    if (!matricesChanged) {
      return;
    }
    for (const mesh of remotePlayerInstances.meshes) {
      mesh.count = instanceIndex;
      if (instanceIndex > 0) {
        mesh.instanceMatrix.needsUpdate = true;
      }
    }
    remoteScooters.count = anyScooters ? instanceIndex : 0;
    if (anyScooters) remoteScooters.instanceMatrix.needsUpdate = true;
  }

  return {
    scene,
    player,
    setPlayerTransform(position, facing, mounted = false) {
      player.position.set(position.x, 0, position.z);
      player.rotation.y = facing;
      if (localScooter.visible !== mounted) {
        localScooter.visible = mounted;
        playerParts.forEach((part, index) => {
          const mesh = player.children[index] as THREE.Mesh;
          const pose = mounted ? ridingParts.get(part.name) : undefined;
          mesh.geometry = pose?.geometry ?? part.geometry;
          mesh.position.copy(part.position);
          mesh.position.y += pose?.y ?? 0;
          mesh.position.z += pose?.z ?? 0;
        });
      }
    },
    syncRemotePlayers(players) {
      // The room still synchronizes every member. This selection only affects rendering.
      const visiblePlayers = players.length <= VISIBLE_REMOTE_PLAYER_LIMIT ? players : players.map((snapshot) => ({
        snapshot,
        distanceSquared: (snapshot.x - player.position.x) ** 2 + (snapshot.z - player.position.z) ** 2,
      })).sort((a, b) => a.distanceSquared - b.distanceSquared)
        .slice(0, VISIBLE_REMOTE_PLAYER_LIMIT).map(({ snapshot }) => snapshot);
      let membershipChanged = false;
      const activeIds = new Set(visiblePlayers.map(({ id }) => id));
      for (const id of remotePlayers.keys()) {
        if (!activeIds.has(id)) {
          remotePlayers.delete(id);
          membershipChanged = true;
        }
      }

      for (const snapshot of visiblePlayers) {
        const existing = remotePlayers.get(snapshot.id);
        if (existing) {
          existing.targetPosition.x = snapshot.x;
          existing.targetPosition.z = snapshot.z;
          existing.targetFacing = snapshot.facing;
          const mounted = snapshot.mounted === true;
          if (existing.mounted !== mounted) {
            existing.mounted = mounted;
            membershipChanged = true;
          }
          continue;
        }

        remotePlayers.set(snapshot.id, {
          position: new THREE.Vector3(snapshot.x, 0, snapshot.z),
          facing: snapshot.facing,
          targetPosition: { x: snapshot.x, z: snapshot.z },
          targetFacing: snapshot.facing,
          mounted: snapshot.mounted === true,
        });
        membershipChanged = true;
      }

      if (membershipChanged) {
        updateRemotePlayerMatrices(0, true);
      }
    },
    updateRemotePlayers(deltaSeconds) {
      updateRemotePlayerMatrices(deltaSeconds);
    },
    withVehicleWarmup(draw) {
      const wasVisible = localScooter.visible;
      const previousCount = remoteScooters.count;
      localScooter.visible = true;
      remoteScooters.count = Math.max(1, previousCount);
      scooterMaterial.colorWrite = wasVisible;
      scooterMaterial.depthWrite = wasVisible;
      remoteScooterMaterial.colorWrite = previousCount > 0;
      remoteScooterMaterial.depthWrite = previousCount > 0;
      try {
        draw();
      } finally {
        localScooter.visible = wasVisible;
        remoteScooters.count = previousCount;
        scooterMaterial.colorWrite = true;
        scooterMaterial.depthWrite = true;
        remoteScooterMaterial.colorWrite = true;
        remoteScooterMaterial.depthWrite = true;
      }
    },
    dispose() {
      streetSignTexture?.dispose();
      remotePlayerInstances.meshes.forEach((mesh) => mesh.dispose());
      remoteScooters.dispose();
      const geometries = new Set<THREE.BufferGeometry>(Object.values(playerGeometry));
      const usedMaterials = new Set<THREE.Material>();
      scene.traverse((object) => {
        if (object instanceof THREE.Mesh) {
          geometries.add(object.geometry);
          const objectMaterials = Array.isArray(object.material) ? object.material : [object.material];
          objectMaterials.forEach((material) => usedMaterials.add(material));
        }
      });
      geometries.forEach((geometry) => geometry.dispose());
      usedMaterials.forEach((material) => material.dispose());
    },
  };
}
