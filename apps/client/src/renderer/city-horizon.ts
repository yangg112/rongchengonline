import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { CITY_DISTRICTS } from '@rongcheng/shared';

type Part = readonly [THREE.BufferGeometry, string, number, number, number];

function horizonMesh(name: string, districtId: string, distance: number, parts: readonly Part[], material: THREE.Material): THREE.Mesh {
  const geometries = parts.map(([geometry, color, x, y, z]) => {
    geometry.translate(x, y, z);
    const tint = new THREE.Color(color);
    const colors = new Float32Array(geometry.getAttribute('position').count * 3);
    for (let i = 0; i < colors.length; i += 3) tint.toArray(colors, i);
    geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3));
    return geometry;
  });
  const geometry = mergeGeometries(geometries);
  geometries.forEach((part) => part.dispose());
  if (!geometry) throw new Error('Cannot merge district scenery geometry');
  geometry.computeBoundingSphere();

  const district = CITY_DISTRICTS.find((item) => item.districtId === districtId)!;
  const { x, z } = district.center;
  const scale = distance / Math.hypot(x, z);
  const mesh = new THREE.Mesh(geometry, material);
  mesh.name = name;
  mesh.position.set(x * scale, 0, z * scale);
  return mesh;
}

export function createChengduHorizon(): THREE.Group {
  const horizon = new THREE.Group();
  horizon.name = 'chengdu-horizon-landmarks';
  const material = new THREE.MeshBasicMaterial({ vertexColors: true });
  horizon.add(
    horizonMesh('panda-base-horizon', 'panda-horizon', 36, [
      [new THREE.ConeGeometry(3, 9, 5), '#537969', -3.2, 4.5, -1],
      [new THREE.ConeGeometry(3.2, 11, 5), '#497063', 3.4, 5.5, -1.8],
      [new THREE.BoxGeometry(0.65, 8, 0.7), '#546758', -1.8, 4, 0],
      [new THREE.BoxGeometry(0.65, 8, 0.7), '#546758', 1.8, 4, 0],
      [new THREE.BoxGeometry(4.45, 0.65, 0.8), '#749481', 0, 8, 0],
      [new THREE.SphereGeometry(1.15, 8, 6), '#ece7d5', 0, 9.1, 0.23],
      [new THREE.SphereGeometry(0.46, 8, 6), '#425752', -0.78, 9.88, 0.25],
      [new THREE.SphereGeometry(0.46, 8, 6), '#425752', 0.78, 9.88, 0.25],
    ], material),
    horizonMesh('qingcheng-horizon-silhouette', 'qingcheng-horizon', 51, [
      [new THREE.ConeGeometry(8, 15, 5).rotateY(0.3), '#749082', -8, 7.5, 0],
      [new THREE.ConeGeometry(10, 19, 6).rotateY(-0.4), '#627f73', 0, 9.5, -3],
      [new THREE.ConeGeometry(7, 14, 5).rotateY(0.5), '#829887', 8.4, 7, 1],
    ], material),
    horizonMesh('tower-339-horizon', 'tower-339', 38, [
      [new THREE.CylinderGeometry(0.42, 0.83, 15.5, 8), '#647f7b', 0, 7.75, 0],
      [new THREE.CylinderGeometry(1.5, 1.08, 0.86, 10), '#9b876b', 0, 13.5, 0],
      [new THREE.ConeGeometry(0.26, 2.6, 6), '#637670', 0, 16.6, 0],
    ], material),
  );
  return horizon;
}
