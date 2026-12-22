export interface MovementVector {
  x: number;
  z: number;
}

export function movementVectorFromKeys(keys: ReadonlySet<string>): MovementVector {
  const movingRight = keys.has('KeyD') || keys.has('ArrowRight');
  const movingLeft = keys.has('KeyA') || keys.has('ArrowLeft');
  const movingDown = keys.has('KeyS') || keys.has('ArrowDown');
  const movingUp = keys.has('KeyW') || keys.has('ArrowUp');

  return {
    x: Number(movingRight) - Number(movingLeft),
    z: Number(movingDown) - Number(movingUp),
  };
}

const MOVEMENT_KEYS = new Set([
  'KeyW',
  'KeyA',
  'KeyS',
  'KeyD',
  'ArrowUp',
  'ArrowLeft',
  'ArrowDown',
  'ArrowRight',
]);

export function movementVectorRelativeToCamera(
  input: MovementVector,
  cameraForward: { x: number; z: number },
): MovementVector {
  const forwardLength = Math.hypot(cameraForward.x, cameraForward.z);
  const forwardX = forwardLength > 0 ? cameraForward.x / forwardLength : 0;
  const forwardZ = forwardLength > 0 ? cameraForward.z / forwardLength : -1;
  const rightX = -forwardZ;
  const rightZ = forwardX;
  const forwardInput = -input.z;
  const movementX = input.x * rightX + forwardInput * forwardX;
  const movementZ = input.x * rightZ + forwardInput * forwardZ;
  const movementLength = Math.hypot(movementX, movementZ);
  const scale = movementLength > 1 ? 1 / movementLength : 1;

  return {
    x: movementX === 0 ? 0 : movementX * scale,
    z: movementZ === 0 ? 0 : movementZ * scale,
  };
}

export function createInputController(
  target: Window = window,
  visibilityTarget?: EventTarget & { hidden?: boolean },
): {
  movementVector(): MovementVector;
  walking(): boolean;
  setDirection(code: string, down: boolean): void;
  setEnabled(enabled: boolean): void;
  dispose(): void;
} {
  const pressedKeys = new Set<string>();
  const touchKeys = new Set<string>();
  let enabled = true;

  function clearPressedKeys(): void {
    pressedKeys.clear();
    touchKeys.clear();
  }

  function handleKeyDown(event: KeyboardEvent): void {
    if (!enabled || event.repeat ||
      (!MOVEMENT_KEYS.has(event.code) && event.code!=='ShiftLeft' && event.code!=='ShiftRight')) {
      return;
    }

    pressedKeys.add(event.code);
  }

  function handleKeyUp(event: KeyboardEvent): void {
    pressedKeys.delete(event.code);
  }

  function handleBlur(): void {
    clearPressedKeys();
  }

  function handleVisibilityChange(): void {
    if (visibilityTarget?.hidden) {
      clearPressedKeys();
    }
  }

  target.addEventListener('keydown', handleKeyDown);
  target.addEventListener('keyup', handleKeyUp);
  target.addEventListener('blur', handleBlur);
  target.addEventListener('pagehide', handleBlur);
  visibilityTarget?.addEventListener('visibilitychange', handleVisibilityChange);

  return {
    walking: () => pressedKeys.has('ShiftLeft') || pressedKeys.has('ShiftRight'),
    movementVector: () => enabled ? movementVectorFromKeys(touchKeys.size ? new Set([...pressedKeys,...touchKeys]) : pressedKeys)
      : { x: 0, z: 0 },
    setDirection(code, down) {
      if (enabled && down && MOVEMENT_KEYS.has(code)) touchKeys.add(code);
      else touchKeys.delete(code);
    },
    setEnabled(nextEnabled) {
      enabled = nextEnabled;
      clearPressedKeys();
    },
    dispose: () => {
      target.removeEventListener('keydown', handleKeyDown);
      target.removeEventListener('keyup', handleKeyUp);
      target.removeEventListener('blur', handleBlur);
      target.removeEventListener('pagehide', handleBlur);
      visibilityTarget?.removeEventListener('visibilitychange', handleVisibilityChange);
      clearPressedKeys();
    },
  };
}
