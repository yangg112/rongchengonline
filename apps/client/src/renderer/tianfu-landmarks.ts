import * as THREE from 'three';
import { TIANFU_RINGS } from '../simulation/tianfu-layout.ts';

type AddMesh = (geometry: THREE.BufferGeometry, color: string) => void;
type Ring = typeof TIANFU_RINGS[number];
const gold = '#c89632';
const lightGold = '#e2ba63';
const tau = Math.PI * 2;

export function addTianfuRing(part: AddMesh, { x, z, radius }: Ring, east: boolean): void {
  function band(inner: number, outer: number, y: number, color: string, start = 0, span = tau) {
    part(new THREE.RingGeometry(inner, outer, Math.ceil(span / tau * 72), 1, start, span)
      .rotateX(-Math.PI / 2).translate(x, y, z), color);
  }
  function cylinder(top: number, bottom: number, height: number, middle: number, color: string, sides = 48) {
    part(new THREE.CylinderGeometry(top, bottom, height, sides).translate(x, middle, z), color);
  }
  function rail(r: number, y: number, color: string) {
    part(new THREE.TorusGeometry(r, 0.036, 5, 64).rotateX(-Math.PI / 2).translate(x, y, z), color);
  }

  if (!east) {
    cylinder(radius, radius, 0.38, -0.18, '#6c7e7c');
    band(radius * 0.68, radius, 0.012, '#aab9b5');
    band(radius * 0.43, radius * 0.69, 0.027, '#679399');
    for (const fraction of [0.48, 0.57, 0.69, 0.79, 0.92]) rail(radius * fraction, 0.049, '#536f72');
    cylinder(radius * 0.43, radius * 0.46, 0.31, 0.10, '#b18b44');
    cylinder(radius * 0.36, radius * 0.41, 0.18, 0.30, '#d9b667');
    const dragonArc = new THREE.TorusGeometry(1.16, 0.18, 8, 48, tau * 0.78)
      .rotateX(-Math.PI / 2).rotateZ(-0.17).translate(x, 0.72, z);
    part(dragonArc, gold);
    part(new THREE.ConeGeometry(0.23, 0.55, 5).rotateZ(-1.35).translate(x + 1.14, 0.93, z + 0.06), lightGold);
    return;
  }

  // Overlap the paving where the terrain mesh slopes under the glass roof.
  const curbRadius = radius + 0.24;
  const curbTop = -0.025;
  const curbHeight = 0.48;
  part(new THREE.CylinderGeometry(curbRadius, curbRadius, curbHeight, 72, 1, true)
    .translate(x, curbTop - curbHeight / 2, z), '#b4ae96');
  band(radius - 0.46, curbRadius, curbTop, '#c9bca0');
  rail(radius - 0.11, 0.055, '#665f50');
  rail(radius - 0.17, 0.60, '#627c78');
  for (let index = 0; index < 36; index++) {
    const angle = index * tau / 36;
    part(new THREE.BoxGeometry(0.051, 0.57, 0.051)
      .translate(x + (radius - 0.17) * Math.cos(angle), 0.31, z + (radius - 0.17) * Math.sin(angle)), '#78887f');
  }

  // Segmented glass roofs slope toward an open central court.
  for (let bay = 0; bay < 10; bay++) {
    const start = bay * tau / 10 + 0.027;
    const length = tau / 10 - 0.054;
    const pane = new THREE.RingGeometry(3.45, radius - 0.47, 8, 4, start, length).rotateX(-Math.PI / 2);
    const points = pane.getAttribute('position');
    for (let index = 0; index < points.count; index++) {
      const r = Math.hypot(points.getX(index), points.getZ(index));
      points.setY(index, -1.31 + 1.23 * (r - 3.45) / (radius - 0.47 - 3.45));
    }
    pane.computeVertexNormals();
    part(pane.translate(x, 0, z), bay % 3 === 1 ? '#71999f' : '#86adb0');
    for (let mullion = 0; mullion <= 8; mullion++) {
      const angle = start + length * mullion / 8;
      const from = new THREE.Vector3(x + Math.cos(angle) * 3.45, -1.28, z - Math.sin(angle) * 3.45);
      const to = new THREE.Vector3(x + Math.cos(angle) * (radius - 0.47), -0.05, z - Math.sin(angle) * (radius - 0.47));
      const direction = new THREE.Vector3().subVectors(to, from);
      const beam = new THREE.BoxGeometry(0.026, direction.length(), 0.027)
        .applyQuaternion(new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), direction.normalize()))
        .translate((from.x + to.x) / 2, (from.y + to.y) / 2, (from.z + to.z) / 2);
      part(beam, '#b7d0cc');
    }
  }
  for (const fraction of [0, 0.28, 0.55, 0.78, 1]) {
    rail(3.45 + (radius - 0.47 - 3.45) * fraction, -1.28 + 1.23 * fraction, '#789a96');
  }
  const innerWall = new THREE.CylinderGeometry(3.44, 3.44, 2.12, 56, 1, true).translate(x, -2.36, z);
  const winding = innerWall.index!;
  const normals = innerWall.getAttribute('normal');
  for (let index = 0; index < winding.count; index += 3) {
    const second = winding.getX(index + 1);
    winding.setX(index + 1, winding.getX(index + 2));
    winding.setX(index + 2, second);
  }
  for (let index = 0; index < normals.count; index++) {
    normals.setXYZ(index, -normals.getX(index), -normals.getY(index), -normals.getZ(index));
  }
  part(innerWall, '#7f9691');
  rail(3.43, -1.42, '#b2a582');
  cylinder(4.15, 4.15, 0.12, -3.49, '#a5a99b');
  band(1.21, 3.63, -3.416, '#b8b9ac');
  cylinder(1.28, 1.39, 0.25, -3.35, '#657570');
  cylinder(0.30, 0.42, 4.95, -0.86, '#d8c294', 16);
  cylinder(1.35, 0.92, 0.24, -1.65, '#ae914a', 36);
  cylinder(0.96, 0.67, 0.18, -0.18, '#ceb36b', 36);
  addSpiral(part, x, z);
}

function addSpiral(part: AddMesh, x: number, z: number) {
  const positions: number[] = [];
  const uvs: number[] = [];
  const indices: number[] = [];
  const segments = 104;
  for (let index = 0; index <= segments; index++) {
    const t = index / segments;
    const angle = Math.PI * 0.72 + t * tau * 1.48;
    const radius = 1.36 - t * 0.67;
    const y = -2.42 + t * 4.0;
    for (const [radial, vertical] of [[-0.13, -0.12], [0.13, -0.12], [0.13, 0.12], [-0.13, 0.12]] as const) {
      positions.push(x + (radius + radial) * Math.cos(angle), y + vertical, z + (radius + radial) * Math.sin(angle));
      uvs.push(t, vertical > 0 ? 1 : 0);
    }
    if (index === 0) continue;
    for (let edge = 0; edge < 4; edge++) {
      const a = (index - 1) * 4 + edge;
      const b = (index - 1) * 4 + (edge + 1) % 4;
      indices.push(a, a + 4, b, b, a + 4, b + 4);
    }
  }
  indices.push(0, 1, 2, 0, 2, 3, segments * 4, segments * 4 + 2, segments * 4 + 1,
    segments * 4, segments * 4 + 3, segments * 4 + 2);
  const geometry = new THREE.BufferGeometry();
  geometry.setIndex(indices);
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geometry.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  geometry.computeVertexNormals();
  part(geometry, lightGold);
}
