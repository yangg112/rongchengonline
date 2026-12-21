import assert from 'node:assert/strict';
import { test } from 'node:test';
import * as THREE from 'three';
import { createCityScene } from '../src/renderer/city-scene.ts';
import { createDeliveryMarker } from '../src/renderer/delivery-marker.ts';
import { CITY_DISTRICTS, CITY_WORLD_LIMIT } from '@rongcheng/shared';
import {
  createFollowCameraState,
  updateFollowCamera,
} from '../src/renderer/camera.ts';

test('builds recognizable Chunxi blocks and updates the articulated rider transform', () => {
  const city = createCityScene();

  assert.ok(city.scene.getObjectByName('daci-temple-courtyard'));
  assert.ok(city.scene.getObjectByName('ifs-commerce-tower'));
  assert.ok(city.scene.getObjectByName('ifs-panda-silhouette'));
  assert.ok(city.scene.getObjectByName('taikoo-lane-landmark'));
  assert.ok(city.scene.getObjectByName('chengdu-food-signs'));
  assert.ok(city.scene.getObjectByName('chunxi-metro-entrance'));
  assert.ok(city.scene.getObjectByName('erxianqiao-direction-sign'));
  for (const part of ['player-helmet', 'player-jacket', 'player-trousers', 'player-shoes', 'messenger-backpack']) {
    assert.ok(city.player.getObjectByName(part), `local rider includes ${part}`);
  }

  city.setPlayerTransform({ x: 4, z: -3 }, Math.PI / 2);

  assert.equal(city.player.position.x, 4);
  assert.equal(city.player.position.z, -3);
  assert.equal(city.player.rotation.y, Math.PI / 2);

  city.dispose();
});

test('culls each skyline mesh independently without adding a playable area', () => {
  const city = createCityScene();
  try {
    const horizon = city.scene.getObjectByName('chengdu-horizon-landmarks');
    assert.deepEqual(horizon.children.map(({ name }) => name), [
      'panda-base-horizon', 'qingcheng-horizon-silhouette', 'tower-339-horizon',
    ]);
    const camera = new THREE.PerspectiveCamera(55, 1.6, 0.1, 100);
    const frustum = new THREE.Frustum();
    const viewProjection = new THREE.Matrix4();
    city.scene.updateMatrixWorld(true);

    const districtIds = {
      'panda-base-horizon': 'panda-horizon',
      'qingcheng-horizon-silhouette': 'qingcheng-horizon',
      'tower-339-horizon': 'tower-339',
    };
    for (const mesh of horizon.children) {
      assert.ok(mesh instanceof THREE.Mesh && mesh.frustumCulled);
      assert.ok(Math.max(Math.abs(mesh.position.x), Math.abs(mesh.position.z)) > 20);
      const district = CITY_DISTRICTS.find(({ districtId }) => districtId === districtIds[mesh.name]);
      assert.ok(district, `${mesh.name} maps to a configured horizon district`);
      const center = district.center;
      const projection = mesh.position.x * center.x + mesh.position.z * center.z;
      const cross = mesh.position.x * center.z - mesh.position.z * center.x;
      assert.ok(projection > 0 && Math.abs(cross) < 1e-8, `${mesh.name} follows its configured map direction`);
      assert.ok(Math.hypot(mesh.position.x, mesh.position.z) > CITY_WORLD_LIMIT);
      const yaw = Math.atan2(mesh.position.x, -mesh.position.z);
      for (const [angle, visible] of [[yaw, true], [yaw + Math.PI, false]]) {
        updateFollowCamera(camera, { x: 0, z: 0 }, angle, 0, createFollowCameraState(angle));
        camera.updateMatrixWorld(true);
        frustum.setFromProjectionMatrix(viewProjection.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
        assert.equal(frustum.intersectsObject(mesh), visible, mesh.name);
      }
    }
  } finally {
    city.dispose();
  }
});

test('switches to a seated pose and restores the standing geometry on dismount', () => {
  const city = createCityScene();
  try {
    const jacket = city.player.getObjectByName('player-jacket');
    const trousers = city.player.getObjectByName('player-trousers');
    const shoes = city.player.getObjectByName('player-shoes');
    const helmet = city.player.getObjectByName('player-helmet');
    const parts = [jacket, trousers, shoes];
    const standing = parts.map(({ geometry }) => geometry);
    const standingHelmet = helmet.position.clone();
    const position = { x: 0, z: 0 };
    city.setPlayerTransform(position, 0, true);
    parts.forEach(({ geometry }, index) => assert.notEqual(geometry, standing[index]));
    assert.ok(helmet.position.y < standingHelmet.y);
    city.setPlayerTransform(position, 0, false);
    assert.deepEqual(parts.map(({ geometry }) => geometry), standing);
    assert.ok(helmet.position.equals(standingHelmet));
  } finally {
    city.dispose();
  }
});

test('batches static neighborhood geometry to keep render submissions low', () => {
  const city = createCityScene();
  const horizon = city.scene.getObjectByName('chengdu-horizon-landmarks');
  let meshCount = 0;

  city.scene.traverse((object) => {
    if (object instanceof THREE.Mesh && object.parent !== horizon) {
      meshCount += 1;
    }
  });

  assert.ok(meshCount <= 40, `expected at most 40 neighborhood meshes, received ${meshCount}`);

  city.dispose();
});

test('prepares scooters and delivery marker in one draw without exposing inactive objects', () => {
  const city = createCityScene();
  const marker = createDeliveryMarker(city.scene);
  try {
    const local = city.scene.getObjectByName('local-shared-scooter');
    const remote = city.scene.getObjectByName('remote-shared-scooters');
    const waypoint = city.scene.getObjectByName('delivery-waypoint');
    const markerMaterial = waypoint.children[0].material;

    assert.throws(() => city.withVehicleWarmup(() => marker.withWarmup(() => {
      assert.equal(local.visible, true);
      assert.equal(remote.count, 1);
      assert.equal(waypoint.visible, true);
      for (const material of [local.material, remote.material, markerMaterial]) {
        assert.equal(material.colorWrite, false);
        assert.equal(material.depthWrite, false);
      }
      throw new Error('draw failed');
    })), /draw failed/);
    assert.equal(local.visible, false);
    assert.equal(remote.count, 0);
    assert.equal(waypoint.visible, false);
    for (const material of [local.material, remote.material, markerMaterial]) {
      assert.equal(material.colorWrite, true);
      assert.equal(material.depthWrite, true);
    }

    city.setPlayerTransform({ x: 0, z: 0 }, 0, true);
    marker.show({ x: 2, z: -3 }, true);
    let drawCount = 0;
    city.withVehicleWarmup(() => marker.withWarmup(() => {
      drawCount += 1;
      assert.equal(local.material.colorWrite, true);
      assert.equal(remote.material.colorWrite, false);
      assert.equal(markerMaterial.colorWrite, true);
    }));
    assert.equal(drawCount, 1);
    assert.equal(local.visible, true);
    assert.equal(waypoint.visible, true);
    assert.equal(remote.count, 0);
  } finally {
    marker.dispose();
    city.dispose();
  }
});

test('renders remote players as interpolated instances and removes departed players', () => {
  const city = createCityScene();
  const remoteJackets = city.scene.getObjectByName('remote-player-jackets');

  assert.ok(remoteJackets instanceof THREE.InstancedMesh);

  city.syncRemotePlayers([{ id: 'guest-1', x: 0, z: 0, facing: 0 }]);
  assert.equal(remoteJackets.count, 1);

  city.syncRemotePlayers([{ id: 'guest-1', x: 8, z: -4, facing: Math.PI / 2 }]);
  city.updateRemotePlayers(0.05);

  const matrix = new THREE.Matrix4();
  const position = new THREE.Vector3();
  remoteJackets.getMatrixAt(0, matrix);
  position.setFromMatrixPosition(matrix);
  assert.ok(position.x > 0 && position.x < 8);
  assert.ok(position.z < 0 && position.z > -4);

  city.updateRemotePlayers(1);
  remoteJackets.getMatrixAt(0, matrix);
  position.setFromMatrixPosition(matrix);
  assert.ok(Math.abs(position.x - 8) < 0.01);
  assert.ok(Math.abs(position.z + 4) < 0.01);

  city.syncRemotePlayers([]);
  assert.equal(remoteJackets.count, 0);

  city.dispose();
});

test('renders at most 29 nearest remote players while reserving the local avatar slot', () => {
  const city = createCityScene();
  try {
    const snapshots = Array.from({ length: 40 }, (_, index) => ({
      id: String(index), x: 20 - index, z: 0, facing: 0, mounted: true,
    }));
    const jackets = city.scene.getObjectByName('remote-player-jackets');
    const scooters = city.scene.getObjectByName('remote-shared-scooters');
    const matrix = new THREE.Matrix4();
    city.syncRemotePlayers(snapshots);
    assert.equal(jackets.count, 29);
    assert.equal(scooters.count, 29);
    const positions = new Set();
    for (let index = 0; index < jackets.count; index += 1) {
      jackets.getMatrixAt(index, matrix);
      positions.add(matrix.elements[12]);
    }
    assert.ok(positions.has(0));
    assert.ok(positions.has(-14));
    assert.ok(!positions.has(20));
    city.setPlayerTransform({ x: 20, z: 0 }, 0);
    city.syncRemotePlayers(snapshots);
    positions.clear();
    for (let index = 0; index < jackets.count; index += 1) {
      jackets.getMatrixAt(index, matrix);
      positions.add(matrix.elements[12]);
    }
    assert.ok(positions.has(20));
    assert.ok(!positions.has(-14));
  } finally {
    city.dispose();
  }
});

test('follows the player position and keeps the requested orbit heading', () => {
  const camera = new THREE.PerspectiveCamera(55, 1, 0.1, 100);
  const followState = createFollowCameraState();

  updateFollowCamera(camera, { x: 2, z: 3 }, 0, 1, followState);

  assert.ok(Math.abs(camera.position.x - 2) < 1e-3);
  assert.ok(Math.abs(camera.position.y - 5.2) < 1e-3);
  assert.ok(Math.abs(camera.position.z - 9) < 1e-3);
  assert.ok(Math.abs(Math.hypot(camera.position.x - 2, camera.position.z - 3) - 6) < 1e-3);

  const viewDirection = new THREE.Vector3();
  camera.getWorldDirection(viewDirection);
  assert.ok(viewDirection.z < 0);
});

test('smoothly orbits behind the player after their facing direction changes', () => {
  const camera = new THREE.PerspectiveCamera(55, 1, 0.1, 100);
  const followState = createFollowCameraState();

  updateFollowCamera(camera, { x: 0, z: 0 }, 0, 1, followState);
  const initialCameraPosition = camera.position.clone();

  updateFollowCamera(camera, { x: 0, z: 0 }, Math.PI, 1 / 30, followState);
  const firstOrbitPosition = camera.position.clone();
  const orbitRadius = Math.hypot(camera.position.x, camera.position.z);

  updateFollowCamera(camera, { x: 0, z: 0 }, Math.PI, 1, followState);
  const finalCameraPosition = camera.position.clone();
  const viewDirection = new THREE.Vector3();
  camera.getWorldDirection(viewDirection);

  assert.ok(firstOrbitPosition.distanceTo(initialCameraPosition) > 0.1);
  assert.ok(finalCameraPosition.z < -5.9);
  assert.ok(viewDirection.z > 0);
});

test('orbits through the shortest path across the yaw boundary', () => {
  const initialYaw = Math.PI - 0.05;
  const camera = new THREE.PerspectiveCamera(55, 1, 0.1, 100);
  const followState = createFollowCameraState(initialYaw);
  const facingAcrossBoundary = -Math.PI + 0.05;

  updateFollowCamera(camera, { x: 0, z: 0 }, initialYaw, 1, followState);
  const initialPosition = camera.position.clone();
  updateFollowCamera(camera, { x: 0, z: 0 }, facingAcrossBoundary, 0.02, followState);

  assert.ok(Math.abs(Math.abs(followState.yaw) - Math.PI) < 0.05);
  assert.ok(camera.position.distanceTo(initialPosition) < 0.5);
});

test('keeps a fixed follow distance and height while the camera orbits', () => {
  const camera = new THREE.PerspectiveCamera(55, 1, 0.1, 100);
  camera.position.set(0, 5.2, 6);
  const followState = createFollowCameraState();

  updateFollowCamera(camera, { x: 0, z: 0 }, Math.PI / 2, 0.1, followState);

  assert.ok(Math.abs(camera.position.y - 5.2) < 1e-10);
  assert.ok(Math.abs(Math.hypot(camera.position.x, camera.position.z) - 6) < 1e-10);
  const viewDirection = new THREE.Vector3();
  camera.getWorldDirection(viewDirection);
  const pitch = Math.atan2(-viewDirection.y, Math.hypot(viewDirection.x, viewDirection.z));
  assert.ok(Math.abs(pitch - Math.atan2(5.2 - 1.9, 6)) < 1e-10);
});

test('looking up near a wall still leaves the rider feet in the desktop viewport', () => {
  for (const available of [.75,2.4,5,9.6]) {
    const camera = new THREE.PerspectiveCamera(49,16/9,.38,950);
    const state = createFollowCameraState();
    updateFollowCamera(camera,{x:0,z:0},0,0,state,0,{
      height:1.45,lookHeight:3.21,lookAhead:1.9,distance:9.6,frameFeet:true,clearance:()=>available,
    });
    camera.updateMatrixWorld();
    const feet=new THREE.Vector3(0,0,0).project(camera);
    assert.ok(feet.y>-.95 && feet.y<1,JSON.stringify({available,feet}));
  }
});

test('follows player translation consistently at different frame rates', () => {
  const thirtyFpsCamera = new THREE.PerspectiveCamera(55, 1, 0.1, 100);
  const sixtyFpsCamera = new THREE.PerspectiveCamera(55, 1, 0.1, 100);
  thirtyFpsCamera.position.set(0, 5.2, 6);
  sixtyFpsCamera.position.set(0, 5.2, 6);
  const thirtyFpsState = createFollowCameraState();
  const sixtyFpsState = createFollowCameraState();

  for (let frame = 0; frame < 30; frame += 1) {
    updateFollowCamera(thirtyFpsCamera, { x: 3, z: -2 }, Math.PI / 2, 1 / 30, thirtyFpsState);
  }
  for (let frame = 0; frame < 60; frame += 1) {
    updateFollowCamera(sixtyFpsCamera, { x: 3, z: -2 }, Math.PI / 2, 1 / 60, sixtyFpsState);
  }

  assert.ok(thirtyFpsCamera.position.distanceTo(sixtyFpsCamera.position) < 1e-9);
  assert.ok(Math.abs(thirtyFpsState.yaw - sixtyFpsState.yaw) < 1e-10);
});

