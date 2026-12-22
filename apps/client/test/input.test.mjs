import assert from 'node:assert/strict';
import { test } from 'node:test';
import * as THREE from 'three';
import {
  createInputController,
  movementVectorFromKeys,
  movementVectorRelativeToCamera,
} from '../src/controls/input.ts';
import { createFollowCameraState, updateFollowCamera } from '../src/renderer/camera.ts';
import { createPlayerState, updatePlayer } from '../src/simulation/player.ts';

test('walking modifier clears on loss of focus and while an overlay is open',()=>{
  const target=new EventTarget(),input=createInputController(target);
  const down=code=>target.dispatchEvent(Object.assign(new Event('keydown'),{code}));
  down('ShiftRight');
  assert.ok(input.walking());
  target.dispatchEvent(new Event('blur'));
  assert.ok(!input.walking());
  down('ShiftLeft');
  assert.ok(input.walking());
  input.setEnabled(false);
  down('ShiftRight');
  input.setEnabled(true);
  assert.ok(!input.walking());
  input.dispose();
});

test('maps WASD and arrow key codes to movement vectors', async (t) => {
  const directions = [
    { code: 'KeyW', expected: { x: 0, z: -1 } },
    { code: 'KeyA', expected: { x: -1, z: 0 } },
    { code: 'KeyS', expected: { x: 0, z: 1 } },
    { code: 'KeyD', expected: { x: 1, z: 0 } },
    { code: 'ArrowUp', expected: { x: 0, z: -1 } },
    { code: 'ArrowLeft', expected: { x: -1, z: 0 } },
    { code: 'ArrowDown', expected: { x: 0, z: 1 } },
    { code: 'ArrowRight', expected: { x: 1, z: 0 } },
  ];

  for (const direction of directions) {
    await t.test(direction.code, () => {
      assert.deepEqual(
        movementVectorFromKeys(new Set([direction.code])),
        direction.expected,
      );
    });
  }
});

test('combines held keys and cancels opposite directions', () => {
  assert.deepEqual(
    movementVectorFromKeys(new Set(['KeyW', 'ArrowRight'])),
    { x: 1, z: -1 },
  );
  assert.deepEqual(
    movementVectorFromKeys(new Set(['KeyA', 'ArrowRight', 'KeyS', 'ArrowUp'])),
    { x: 0, z: 0 },
  );
});

test('keeps each W/S press directed correctly through repeated alternation', () => {
  const target = new EventTarget();
  const input = createInputController(target);
  const player = createPlayerState();
  const dispatchKey = (type, code) => {
    const event = new Event(type);
    Object.defineProperty(event, 'code', { value: code });
    target.dispatchEvent(event);
  };

  for (let repetition = 0; repetition < 10; repetition += 1) {
    dispatchKey('keydown', 'KeyW');
    const forward = movementVectorRelativeToCamera(input.movementVector(), { x: 0, z: -1 });
    assert.deepEqual(forward, { x: 0, z: -1 });
    updatePlayer(player, forward, 0.1);
    dispatchKey('keyup', 'KeyW');

    dispatchKey('keydown', 'KeyS');
    const backward = movementVectorRelativeToCamera(input.movementVector(), { x: 0, z: -1 });
    assert.deepEqual(backward, { x: 0, z: 1 });
    updatePlayer(player, backward, 0.1);
    dispatchKey('keyup', 'KeyS');
  }

  assert.ok(Math.abs(player.position.z) < 1e-10);
  assert.deepEqual(input.movementVector(), { x: 0, z: 0 });
  input.dispose();
});

test('holds A/D movement, stops after release, and accepts repeated presses', () => {
  const target = new EventTarget();
  const input = createInputController(target);
  const player = createPlayerState();
  const dispatchKey = (type, code) => {
    const event = new Event(type);
    Object.defineProperty(event, 'code', { value: code });
    target.dispatchEvent(event);
  };

  dispatchKey('keydown', 'KeyA');
  for (let frame = 0; frame < 10; frame += 1) {
    updatePlayer(player, input.movementVector(), 0.1);
  }
  assert.ok(Math.abs(player.position.x + 5) < 1e-10);

  dispatchKey('keyup', 'KeyA');
  assert.deepEqual(input.movementVector(), { x: 0, z: 0 });
  updatePlayer(player, input.movementVector(), 0.5);
  assert.ok(Math.abs(player.position.x + 5) < 1e-10);

  dispatchKey('keydown', 'KeyD');
  for (let frame = 0; frame < 10; frame += 1) {
    updatePlayer(player, input.movementVector(), 0.1);
  }
  assert.ok(Math.abs(player.position.x) < 1e-10);

  input.dispose();
});

test('maps all four keyboard diagonals consistently', () => {
  const diagonals = [
    { keys: ['KeyW', 'KeyA'], expected: { x: -1, z: -1 } },
    { keys: ['KeyW', 'KeyD'], expected: { x: 1, z: -1 } },
    { keys: ['KeyS', 'KeyA'], expected: { x: -1, z: 1 } },
    { keys: ['KeyS', 'KeyD'], expected: { x: 1, z: 1 } },
  ];

  for (const diagonal of diagonals) {
    assert.deepEqual(movementVectorFromKeys(new Set(diagonal.keys)), diagonal.expected);
  }
});

test('handles a quick press and release without leaving movement held', () => {
  const target = new EventTarget();
  const input = createInputController(target);
  const dispatchKey = (type, code) => {
    const event = new Event(type);
    Object.defineProperty(event, 'code', { value: code });
    target.dispatchEvent(event);
  };

  dispatchKey('keydown', 'KeyD');
  assert.deepEqual(input.movementVector(), { x: 1, z: 0 });
  dispatchKey('keyup', 'KeyD');
  assert.deepEqual(input.movementVector(), { x: 0, z: 0 });

  input.dispose();
});

test('maps WASD relative to the camera without depending on player facing', () => {
  const cameraForward = { x: 0, z: -1 };
  const cases = [
    { input: { x: 0, z: -1 }, expected: { x: 0, z: -1 } },
    { input: { x: 0, z: 1 }, expected: { x: 0, z: 1 } },
    { input: { x: -1, z: 0 }, expected: { x: -1, z: 0 } },
    { input: { x: 1, z: 0 }, expected: { x: 1, z: 0 } },
    {
      input: { x: 1, z: -1 },
      expected: { x: Math.SQRT1_2, z: -Math.SQRT1_2 },
    },
  ];

  for (const direction of cases) {
    const movement = movementVectorRelativeToCamera(direction.input, cameraForward);
    assert.ok(Math.abs(movement.x - direction.expected.x) < 1e-10);
    assert.ok(Math.abs(movement.z - direction.expected.z) < 1e-10);
  }
});

test('rotates movement axes when the camera faces a different direction', () => {
  assert.deepEqual(
    movementVectorRelativeToCamera({ x: 0, z: -1 }, { x: 1, z: 0 }),
    { x: 1, z: 0 },
  );
  assert.deepEqual(
    movementVectorRelativeToCamera({ x: -1, z: 0 }, { x: 1, z: 0 }),
    { x: 0, z: -1 },
  );
});

test('keeps all diagonal inputs unit-length and aligned with camera-relative axes', () => {
  const cameraHeadings = [
    { x: 0, z: -1 },
    { x: 1, z: 0 },
    { x: Math.SQRT1_2, z: -Math.SQRT1_2 },
  ];
  const diagonals = [
    { x: -1, z: -1 },
    { x: 1, z: -1 },
    { x: -1, z: 1 },
    { x: 1, z: 1 },
  ];

  for (const forward of cameraHeadings) {
    for (const input of diagonals) {
      const movement = movementVectorRelativeToCamera(input, forward);
      const forwardLength = Math.hypot(forward.x, forward.z);
      const normalizedForward = {
        x: forward.x / forwardLength,
        z: forward.z / forwardLength,
      };
      const normalizedRight = {
        x: -normalizedForward.z,
        z: normalizedForward.x,
      };
      const forwardProjection = movement.x * normalizedForward.x
        + movement.z * normalizedForward.z;
      const rightProjection = movement.x * normalizedRight.x
        + movement.z * normalizedRight.z;

      assert.ok(Math.abs(Math.hypot(movement.x, movement.z) - 1) < 1e-10);
      assert.equal(Math.sign(forwardProjection), Math.sign(-input.z));
      assert.equal(Math.sign(rightProjection), Math.sign(input.x));
      assert.ok(Math.abs(Math.abs(forwardProjection) - Math.SQRT1_2) < 1e-10);
      assert.ok(Math.abs(Math.abs(rightProjection) - Math.SQRT1_2) < 1e-10);
    }
  }
});

test('recalculates movement from the current camera direction while keys are held', () => {
  const target = new EventTarget();
  let cameraForward = { x: 0, z: -1 };
  const input = createInputController(target);
  const dispatchKey = (type, code) => {
    const event = new Event(type);
    Object.defineProperty(event, 'code', { value: code });
    target.dispatchEvent(event);
  };

  dispatchKey('keydown', 'KeyW');
  assert.deepEqual(
    movementVectorRelativeToCamera(input.movementVector(), cameraForward),
    { x: 0, z: -1 },
  );

  cameraForward = { x: 0, z: 1 };
  dispatchKey('keydown', 'KeyA');
  const diagonal = movementVectorRelativeToCamera(input.movementVector(), cameraForward);
  assert.ok(Math.abs(diagonal.x - Math.SQRT1_2) < 1e-10);
  assert.ok(Math.abs(diagonal.z - Math.SQRT1_2) < 1e-10);

  dispatchKey('keyup', 'KeyW');
  assert.deepEqual(
    movementVectorRelativeToCamera(input.movementVector(), cameraForward),
    { x: 1, z: 0 },
  );
  dispatchKey('keyup', 'KeyA');

  input.dispose();
});

test('uses the updated camera heading after all movement keys are released', () => {
  const target = new EventTarget();
  let cameraForward = { x: 0, z: -1 };
  const input = createInputController(target);
  const dispatchKey = (type, code) => {
    const event = new Event(type);
    Object.defineProperty(event, 'code', { value: code });
    target.dispatchEvent(event);
  };

  dispatchKey('keydown', 'KeyW');
  assert.deepEqual(
    movementVectorRelativeToCamera(input.movementVector(), cameraForward),
    { x: 0, z: -1 },
  );
  dispatchKey('keyup', 'KeyW');

  cameraForward = { x: 1, z: 0 };
  dispatchKey('keydown', 'KeyW');
  assert.deepEqual(
    movementVectorRelativeToCamera(input.movementVector(), cameraForward),
    { x: 1, z: 0 },
  );

  input.dispose();
});

test('repeated A presses keep moving camera-left as the third-person camera turns', () => {
  const target = new EventTarget();
  const player = createPlayerState();
  const camera = new THREE.PerspectiveCamera(55, 1, 0.1, 100);
  camera.position.set(0, 5.2, 6);
  camera.lookAt(0, 1.35, 0);
  const cameraState = createFollowCameraState();
  const cameraForward = new THREE.Vector3();
  const input = createInputController(target);
  const dispatchKey = (type, code) => {
    const event = new Event(type);
    Object.defineProperty(event, 'code', { value: code });
    target.dispatchEvent(event);
  };
  const tick = (deltaSeconds) => {
    camera.getWorldDirection(cameraForward);
    cameraForward.y = 0;
    cameraForward.normalize();
    const movement = movementVectorRelativeToCamera(input.movementVector(), {
      x: cameraForward.x,
      z: cameraForward.z,
    });
    updatePlayer(player, movement, deltaSeconds);
    updateFollowCamera(
      camera,
      player.position,
      Math.PI - player.facing,
      deltaSeconds,
      cameraState,
    );
    return movement;
  };

  for (const { code, x, z, direction } of [
    { code: 'KeyW', x: 0, z: -1, direction: 'forward' },
    { code: 'KeyS', x: 0, z: 1, direction: 'backward' },
    { code: 'KeyA', x: -1, z: 0, direction: 'left' },
    { code: 'KeyD', x: 1, z: 0, direction: 'right' },
  ]) {
    for (let press = 0; press < 10; press += 1) {
      dispatchKey('keydown', code);

      for (let frame = 0; frame < 2; frame += 1) {
        camera.getWorldDirection(cameraForward);
        cameraForward.y = 0;
        cameraForward.normalize();
        const forward = { x: cameraForward.x, z: cameraForward.z };
        const movement = tick(1 / 60);
        const expectedX = x * -forward.z - z * forward.x;
        const expectedZ = x * forward.x - z * forward.z;
        const dotProduct = movement.x * expectedX + movement.z * expectedZ;

        assert.ok(
          dotProduct > 0.999,
          `${direction} press ${press + 1}, frame ${frame + 1} must move camera-${direction}: `
            + JSON.stringify({
              movement,
              expected: { x: expectedX, z: expectedZ },
              dotProduct,
              cameraYaw: cameraState.yaw,
              playerFacing: player.facing,
            }),
        );
      }

      dispatchKey('keyup', code);
      assert.deepEqual(input.movementVector(), { x: 0, z: 0 });

      for (let frame = 0; frame < 120; frame += 1) {
        tick(1 / 60);
      }
    }
  }

  input.dispose();
});

test('tracks keydown and keyup and stops tracking after dispose', () => {
  const target = new EventTarget();
  const input = createInputController(target);

  const dispatchKey = (type, code) => {
    const event = new Event(type);
    Object.defineProperty(event, 'code', { value: code });
    target.dispatchEvent(event);
  };

  dispatchKey('keydown', 'KeyW');
  dispatchKey('keydown', 'KeyD');
  assert.deepEqual(input.movementVector(), { x: 1, z: -1 });

  dispatchKey('keyup', 'KeyW');
  assert.deepEqual(input.movementVector(), { x: 1, z: 0 });

  input.dispose();
  assert.deepEqual(input.movementVector(), { x: 0, z: 0 });

  dispatchKey('keydown', 'KeyA');
  assert.deepEqual(input.movementVector(), { x: 0, z: 0 });
});

test('clears held keys when the browser window loses focus', () => {
  const target = new EventTarget();
  const input = createInputController(target);
  for (const code of ['KeyW', 'KeyA']) {
    const keydown = new Event('keydown');
    Object.defineProperty(keydown, 'code', { value: code });
    target.dispatchEvent(keydown);
  }
  assert.deepEqual(input.movementVector(), { x: -1, z: -1 });

  target.dispatchEvent(new Event('blur'));
  assert.deepEqual(input.movementVector(), { x: 0, z: 0 });

  const freshKeydown = new Event('keydown');
  Object.defineProperty(freshKeydown, 'code', { value: 'KeyW' });
  target.dispatchEvent(freshKeydown);
  assert.deepEqual(input.movementVector(), { x: 0, z: -1 });

  input.dispose();
});

test('clears held keys when the document becomes hidden and accepts a fresh press', () => {
  const target = new EventTarget();
  const visibilityTarget = new EventTarget();
  Object.defineProperty(visibilityTarget, 'hidden', { value: false, writable: true });
  const input = createInputController(target, visibilityTarget);
  const dispatchKey = (type, code) => {
    const event = new Event(type);
    Object.defineProperty(event, 'code', { value: code });
    target.dispatchEvent(event);
  };

  dispatchKey('keydown', 'KeyA');
  assert.deepEqual(input.movementVector(), { x: -1, z: 0 });

  visibilityTarget.hidden = true;
  visibilityTarget.dispatchEvent(new Event('visibilitychange'));
  assert.deepEqual(input.movementVector(), { x: 0, z: 0 });

  visibilityTarget.hidden = false;
  dispatchKey('keydown', 'KeyA');
  assert.deepEqual(input.movementVector(), { x: -1, z: 0 });
  dispatchKey('keyup', 'KeyA');
  assert.deepEqual(input.movementVector(), { x: 0, z: 0 });

  input.dispose();
});

test('ignores repeated keydown events and clears keys on pagehide', () => {
  const target = new EventTarget();
  const input = createInputController(target);
  const dispatchKey = (type, code, repeat = false) => {
    const event = new Event(type);
    Object.defineProperty(event, 'code', { value: code });
    Object.defineProperty(event, 'repeat', { value: repeat });
    target.dispatchEvent(event);
  };

  dispatchKey('keydown', 'KeyA', true);
  assert.deepEqual(input.movementVector(), { x: 0, z: 0 });

  dispatchKey('keydown', 'KeyA');
  dispatchKey('keydown', 'KeyA', true);
  assert.deepEqual(input.movementVector(), { x: -1, z: 0 });

  target.dispatchEvent(new Event('pagehide'));
  assert.deepEqual(input.movementVector(), { x: 0, z: 0 });
  input.dispose();
});

test('derives every repeated A press from the current camera direction without cached heading', () => {
  const target = new EventTarget();
  const input = createInputController(target);
  const dispatchKey = (type, code, repeat = false) => {
    const event = new Event(type);
    Object.defineProperty(event, 'code', { value: code });
    Object.defineProperty(event, 'repeat', { value: repeat });
    target.dispatchEvent(event);
  };

  for (let press = 0; press < 10; press += 1) {
    const angle = press * 0.23;
    const cameraForward = { x: Math.sin(angle), z: -Math.cos(angle) };

    dispatchKey('keydown', 'KeyA');
    dispatchKey('keydown', 'KeyA', true);

    const movement = movementVectorRelativeToCamera(input.movementVector(), cameraForward);
    const expectedLeft = { x: cameraForward.z, z: -cameraForward.x };
    assert.ok(Math.abs(movement.x - expectedLeft.x) < 1e-10);
    assert.ok(Math.abs(movement.z - expectedLeft.z) < 1e-10);

    dispatchKey('keyup', 'KeyA');
    assert.deepEqual(input.movementVector(), { x: 0, z: 0 });
  }

  input.dispose();
});

test('computes movement from the current camera direction while a key is held', () => {
  const target = new EventTarget();
  const input = createInputController(target);
  const event = new Event('keydown');
  Object.defineProperty(event, 'code', { value: 'KeyW' });
  target.dispatchEvent(event);

  assert.deepEqual(
    movementVectorRelativeToCamera(input.movementVector(), { x: 0, z: -1 }),
    { x: 0, z: -1 },
  );
  assert.deepEqual(
    movementVectorRelativeToCamera(input.movementVector(), { x: 1, z: 0 }),
    { x: 1, z: 0 },
  );

  input.dispose();
});
test('disables movement while an overlay is open and resumes from a clean key state', () => {
  const target = new EventTarget();
  const input = createInputController(target);
  const dispatchKey = (type, code) => {
    const event = new Event(type);
    Object.defineProperty(event, 'code', { value: code });
    target.dispatchEvent(event);
  };

  dispatchKey('keydown', 'KeyW');
  assert.deepEqual(input.movementVector(), { x: 0, z: -1 });

  input.setEnabled(false);
  assert.deepEqual(input.movementVector(), { x: 0, z: 0 });
  dispatchKey('keydown', 'KeyD');
  assert.deepEqual(input.movementVector(), { x: 0, z: 0 });

  input.setEnabled(true);
  assert.deepEqual(input.movementVector(), { x: 0, z: 0 });
  dispatchKey('keydown', 'KeyD');
  assert.deepEqual(input.movementVector(), { x: 1, z: 0 });

  input.dispose();
});

