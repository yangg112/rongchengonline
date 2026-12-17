import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { createScooterGeometry } from './shared-scooter.ts';

const coat = '#ebad42';
const coatLight = '#f9cb62';
const ink = '#243940';
const teal = '#275b5c';
const cloth = '#385868';
const skin = '#eebb96';
const cream = '#fff0d3';
const green = '#4c9b85';
const up = new THREE.Vector3(0, 1, 0);
const blend = THREE.MathUtils.lerp;
const TAU = Math.PI * 2;

function oval(x: number, y: number, z: number, rx: number, ry: number, rz: number, color: string) {
  return painted(new THREE.SphereGeometry(1, 16, 12).scale(rx, ry, rz).translate(x, y, z), color);
}

function painted(geometry: THREE.BufferGeometry, color: string) {
  const tint = new THREE.Color(color);
  const rgb = new Float32Array(geometry.getAttribute('position').count * 3);
  for (let offset = 0; offset < rgb.length; offset += 3) tint.toArray(rgb, offset);
  geometry.setAttribute('color', new THREE.BufferAttribute(rgb, 3));
  return geometry;
}

export function createQRider() {
  const root = new THREE.Group();
  root.name = 'tianfu-local-player';
  const material = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.8 });
  const geometries: THREE.BufferGeometry[] = [];
  function mesh(name: string, ...parts: THREE.BufferGeometry[]) {
    const merged = mergeGeometries(parts);
    parts.forEach((part) => part.dispose());
    if (!merged) throw new Error(`Unable to combine rider mesh: ${name}`);
    geometries.push(merged);
    const result = new THREE.Mesh(merged, material);
    result.name = name;
    return result;
  }

  const scooter = mesh('shared-scooter', createScooterGeometry());
  const scooterMaterial = material.clone();
  scooter.material = scooterMaterial;
  scooter.visible = false;
  const torso = mesh('jacket-and-delivery-pack',
    oval(0, 0.13, 0, 0.31, 0.35, 0.21, coat),
    oval(0, -0.12, 0, 0.28, 0.12, 0.20, teal),
    oval(0, 0.39, 0, 0.18, 0.10, 0.15, cream),
    oval(0, 0.13, 0.197, 0.018, 0.29, 0.017, cream),
    oval(0, 0.14, -0.218, 0.27, 0.30, 0.14, teal),
    oval(0, 0.11, -0.31, 0.225, 0.18, 0.075, green),
    oval(0, 0.21, -0.376, 0.095, 0.024, 0.015, cream),
    ...[-1, 1].map((side) => oval(side * 0.195, 0.19, 0.156, 0.037, 0.235, 0.031, teal)));
  const head = mesh('face-and-helmet',
    oval(0, 0.022, -0.045, 0.324, 0.340, 0.287, ink),
    oval(0, -0.027, 0.045, 0.296, 0.278, 0.254, skin),
    oval(0, 0.217, -0.015, 0.349, 0.215, 0.324, green),
    oval(0, 0.148, 0.192, 0.322, 0.058, 0.197, teal),
    oval(0, 0.316, -0.242, 0.134, 0.040, 0.043, cream),
    oval(0, -0.064, 0.289, 0.047, 0.040, 0.027, '#e4a37e'),
    oval(0, -0.143, 0.268, 0.051, 0.019, 0.012, '#954e49'),
    oval(0, -0.136, 0.275, 0.030, 0.007, 0.007, cream),
    ...[-1, 1].flatMap((side) => [
      oval(side * 0.283, -0.065, 0.014, 0.055, 0.079, 0.047, skin),
      oval(side * 0.106, 0.017, 0.267, 0.061, 0.074, 0.020, cream),
      oval(side * 0.105, 0.017, 0.282, 0.036, 0.055, 0.019, ink),
      oval(side * 0.105 - 0.012, 0.039, 0.297, 0.014, 0.016, 0.008, '#ffffff'),
      oval(side * 0.11, 0.109, 0.255, 0.059, 0.013, 0.018, ink),
      oval(side * 0.166, -0.083, 0.241, 0.046, 0.025, 0.016, '#e89484'),
      oval(side * 0.277, 0.02, 0.103, 0.029, 0.119, 0.029, teal),
    ]));
  root.add(scooter, torso, head);

  function makeLimb(side: -1 | 1, arm: boolean) {
    const upper = mesh(arm ? 'upper-arm' : 'thigh',
      oval(0, 0, 0, arm ? 0.101 : 0.133, 0.65, arm ? 0.113 : 0.137, arm ? coat : cloth));
    const lower = mesh(arm ? 'forearm' : 'shin',
      oval(0, 0, 0, arm ? 0.09 : 0.109, 0.62, arm ? 0.098 : 0.113, arm ? coatLight : cloth));
    const end = arm ? mesh('hand',
      oval(0, 0, 0, 0.081, 0.103, 0.078, skin),
      oval(-side * 0.053, 0.010, 0.032, 0.044, 0.049, 0.05, skin)) : mesh('sneaker',
      oval(0, -0.073, 0.074, 0.126, 0.05, 0.22, cream),
      oval(0, -0.026, 0.057, 0.117, 0.095, 0.201, ink),
      oval(0, 0.016, 0.165, 0.088, 0.046, 0.075, '#e2ded0'));
    root.add(upper, lower, end);
    return { upper, lower, end, side, from: new THREE.Vector3(), to: new THREE.Vector3() };
  }
  const arms = [makeLimb(-1, true), makeLimb(1, true)];
  const legs = [makeLimb(-1, false), makeLimb(1, false)];
  const direction = new THREE.Vector3();
  const joint = new THREE.Vector3();
  const bend = new THREE.Vector3();
  const segment = new THREE.Vector3();
  let gait = 0;
  let stride = 0;
  let mount = 0;
  let time = 0;

  function placeSegment(bone: THREE.Mesh, start: THREE.Vector3, end: THREE.Vector3) {
    bone.position.copy(start).lerp(end, 0.5);
    segment.subVectors(end, start);
    bone.scale.y = segment.length();
    bone.quaternion.setFromUnitVectors(up, segment.normalize());
  }

  // Solve each knee/elbow from a hand/foot target and a bend direction.
  function poseLimb(limb: ReturnType<typeof makeLimb>, firstLength: number, secondLength: number, poleX: number, poleZ: number) {
    direction.subVectors(limb.to, limb.from);
    const reach = direction.length();
    direction.multiplyScalar(1 / Math.max(0.0001, reach));
    const distance = THREE.MathUtils.clamp(reach, Math.abs(firstLength - secondLength) + 0.001,
      firstLength + secondLength - 0.001);
    limb.to.copy(limb.from).addScaledVector(direction, distance);
    const along = (firstLength * firstLength - secondLength * secondLength + distance * distance) / (2 * distance);
    bend.set(poleX, 0, poleZ);
    bend.addScaledVector(direction, -bend.dot(direction)).normalize();
    joint.copy(limb.from).addScaledVector(direction, along)
      .addScaledVector(bend, Math.sqrt(Math.max(0, firstLength * firstLength - along * along)));
    placeSegment(limb.upper, limb.from, joint);
    placeSegment(limb.lower, joint, limb.to);
    limb.end.position.copy(limb.to);
  }

  function update(delta: number, distance: number, mounted: boolean, footHeight?: (x: number, z: number) => number) {
    time = (time + delta) % 60;
    mount = blend(mount, Number(mounted), 1 - Math.exp(-delta * 14));
    const moving = delta > 0 && distance > delta * 0.08;
    const targetStride = !mounted && moving ? Math.min(1, distance / (delta * 4)) : 0;
    stride = blend(stride, targetStride, 1 - Math.exp(-delta * 15));
    if (!mounted && moving) gait = (gait + distance / 2.3) % 1;
    const bob = stride * 0.027 * Math.cos(gait * TAU * 2);
    const breathe = Math.sin(time * TAU / 3) * 0.011;
    const waistY = blend(1.08 - 0.10 * stride + bob + breathe, 0.95 + breathe, mount);
    const waistZ = -mount * 0.30;
    torso.position.set(0, waistY + 0.09, waistZ);
    torso.rotation.set(mount * 0.24, Math.sin(gait * TAU) * stride * 0.12, -Math.sin(gait * TAU) * stride * 0.06);
    head.position.set(0, waistY + 0.66, waistZ + 0.14 * mount);
    head.rotation.set(-0.035 + 0.04 * mount, -torso.rotation.y * 0.35, -torso.rotation.z * 0.30);

    for (const leg of legs) {
      const phase = (gait + (leg.side < 0 ? 0 : 0.5)) % 1;
      const progress = phase < 0.56 ? phase / 0.56 : (phase - 0.56) / 0.44;
      const swing = progress * progress * (3 - 2 * progress);
      const footZ = (phase < 0.56 ? 0.55 - progress * 1.1 : -0.55 + swing * 1.1) * stride;
      const lift = phase < 0.56 ? 0 : Math.sin(progress * Math.PI) * 0.23 * stride;
      leg.from.set(leg.side * 0.16, waistY - 0.12, waistZ);
      leg.to.set(leg.side * blend(0.17, 0.15, mount),
        blend(0.124 + lift + (footHeight?.(leg.side * 0.17, footZ) ?? 0), 0.613, mount),
        blend(footZ, 0.09, mount));
      poseLimb(leg, 0.47, 0.45, leg.side * 0.13, 1);
      leg.end.rotation.x = -(lift * 0.8) * (1 - mount);
    }
    for (const arm of arms) {
      const swing = Math.sin(gait * TAU) * arm.side * stride;
      arm.from.set(arm.side * 0.26, waistY + 0.33, waistZ + mount * 0.09);
      arm.to.set(arm.side * blend(0.34, 0.302, mount),
        blend(waistY - 0.23 + Math.abs(swing) * 0.10, 1.11, mount),
        blend(swing * 0.30 + 0.045, 0.60, mount));
      poseLimb(arm, 0.43, 0.44, arm.side * 0.45, -1);
      arm.end.rotation.x = -mount * 1.25 + swing * 0.25;
    }
    scooter.visible = mounted || mount > 0.035;
  }

  update(0, 0, false);
  return {
    root, scooter, update,
    dispose() {
      geometries.forEach((geometry) => geometry.dispose());
      material.dispose();
      scooterMaterial.dispose();
      root.removeFromParent();
    },
  };
}
