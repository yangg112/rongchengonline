import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

export const SCOOTER_RIDER_HEIGHT = 0.4;

export function createScooterGeometry(): THREE.BufferGeometry {
  const parts: THREE.BufferGeometry[] = [];
  function addPart(geometry: THREE.BufferGeometry, color: string, x: number, y: number, z: number): void {
    geometry.translate(x, y, z);
    const tint = new THREE.Color(color);
    const colors = new Float32Array(geometry.getAttribute('position').count * 3);
    for (let index = 0; index < colors.length; index += 3) tint.toArray(colors, index);
    geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3));
    parts.push(geometry);
  }
  for (const z of [-0.69, 0.71]) {
    addPart(new THREE.CylinderGeometry(0.26, 0.26, 0.15, 12).rotateZ(Math.PI / 2), '#293237', 0, 0.31, z);
    addPart(new THREE.CylinderGeometry(0.12, 0.12, 0.158, 12).rotateZ(Math.PI / 2), '#7c9699', 0, 0.31, z);
  }
  addPart(new THREE.BoxGeometry(0.45, 0.18, 1.02), '#319d90', 0, 0.40, -0.11);
  addPart(new THREE.BoxGeometry(0.45, 0.31, 0.63), '#319d90', 0, 0.57, -0.36);
  addPart(new THREE.BoxGeometry(0.43, 0.11, 0.54), '#293237', 0, 0.77, -0.33);
  addPart(new THREE.BoxGeometry(0.19, 0.73, 0.18).rotateX(-0.18), '#319d90', 0, 0.70, 0.65);
  addPart(new THREE.BoxGeometry(0.69, 0.08, 0.10), '#293237', 0, 1.11, 0.60);
  addPart(new THREE.BoxGeometry(0.22, 0.12, 0.09), '#ffe0a1', 0, 0.99, 0.75);
  addPart(new THREE.BoxGeometry(0.22, 0.08, 0.05), '#b04231', 0, 0.65, -0.68);

  const geometry = mergeGeometries(parts);
  parts.forEach((part) => part.dispose());
  if (!geometry) throw new Error('Could not combine shared scooter geometry');
  return geometry;
}
