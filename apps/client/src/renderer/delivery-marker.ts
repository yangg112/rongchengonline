
import * as THREE from 'three';
import { DELIVERY_RADIUS, type CityMovementInput } from '@rongcheng/shared';

export function createDeliveryMarker(scene: THREE.Scene, groundHeight: (x: number, z: number) => number = () => 0) {
  const group = new THREE.Group();
  group.name = 'delivery-waypoint';
  const material = new THREE.MeshBasicMaterial({ color: '#f6aa47', side: THREE.DoubleSide });
  const ring = new THREE.Mesh(new THREE.RingGeometry(DELIVERY_RADIUS - 0.13, DELIVERY_RADIUS, 40), material);
  ring.rotation.x = -Math.PI / 2;
  ring.position.y = 0.18;
  const pin = new THREE.Mesh(new THREE.OctahedronGeometry(0.43), material);
  pin.position.y = 2.9;
  const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.08, 2.3, 6), material);
  pole.position.y = 1.36;
  const meshes = [ring, pin, pole];
  group.add(...meshes);
  group.visible = false;
  scene.add(group);
  return {
    withWarmup(draw: () => void): void {
      // Prepare GPU resources without exposing an inactive marker.
      const wasVisible = group.visible;
      group.visible = true;
      material.colorWrite = wasVisible;
      material.depthWrite = wasVisible;
      for (const mesh of meshes) mesh.frustumCulled = false;
      try {
        draw();
      } finally {
        for (const mesh of meshes) mesh.frustumCulled = true;
        material.depthWrite = true;
        material.colorWrite = true;
        group.visible = wasVisible;
      }
    },
    show(position: CityMovementInput | undefined, pickup: boolean) {
      group.visible = position !== undefined;
      if (!position) return;
      group.position.set(position.x, groundHeight(position.x, position.z), position.z);
      material.color.set(pickup ? '#f6aa47' : '#73eac2');
    },
    dispose() {
      group.removeFromParent();
      for (const mesh of meshes) mesh.geometry.dispose();
      material.dispose();
    },
  };
}
