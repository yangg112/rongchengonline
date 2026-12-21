import { updatePlayer, type PlayerState, type MovementInput } from './player.ts';
import type { decodeV9Navigation } from './v9-navigation.ts';

type Navigation = ReturnType<typeof decodeV9Navigation>;
const gravity = 15.8;
const liftSpeed = 5.05;

/** Transient vertical state. A save always restores on the local walking surface. */
export function createLocomotion(nav: Navigation, player: PlayerState, rideSpeed?:()=>number) {
  const floor = () => nav.groundHeight(player.position.x, player.position.z);
  let ground = floor();
  let height = ground;
  let cameraBase = ground;
  let verticalSpeed = 0;
  let airborne = false;
  let landing = 0;
  let stepLift = 0;
  let speed = 0;

  return {
    get airborne() { return airborne; },
    get height() { return height; },
    get ground() { return ground; },
    get landing() { return landing; },
    get stepLift() { return stepLift; },
    get speed() { return speed; },
    get verticalSpeed() { return verticalSpeed; },
    get cameraHeight() { return cameraBase + Math.max(0, height-ground)*.23; },
    jump() {
      if (player.mounted || airborne) return false;
      airborne = true;
      landing = 0;
      verticalSpeed = liftSpeed;
      return true;
    },
    advance(input: MovementInput, elapsed: number) {
      // Resolve vertical and horizontal movement together so a slow frame
      // cannot tunnel through the lip of a stair or a nearby solid wall.
      const count = Math.max(1, Math.ceil(elapsed * 120));
      const dt = elapsed / count;
      const rideLimit = player.mounted ? rideSpeed?.() : undefined;
      const wantsMove = input.x!==0 || input.z!==0;
      for (let i=0; i<count; i++) {
        landing = Math.max(0, landing - dt*6);
        stepLift *= Math.exp(-dt*9);
        if (airborne) {
          height += verticalSpeed*dt - .5*gravity*dt*dt;
          verticalSpeed -= gravity*dt;
        }
        const x=player.position.x,z=player.position.z;
        const target=wantsMove ? rideLimit ?? (rideSpeed ? 5.8 : undefined) : 0;
        // Releasing a direction, pausing, and losing focus stop immediately.
        // Acceleration applies only to an engaged ride, including gear changes.
        const requested=rideLimit && wantsMove && target!==undefined
          ? speed+Math.sign(target-speed)*Math.min(Math.abs(target-speed),(target>speed?19:25)*dt)
          : target;
        updatePlayer(player,input,dt,(position,dx,dz) => {
          nav.move(position,dx,dz,airborne ? Math.max(height,ground) : undefined);
        },requested);
        if (dt>0) speed=Math.hypot(player.position.x-x,player.position.z-z)/dt;
        const next = floor();
        if (!airborne && next!==ground) stepLift = Math.min(1, Math.abs(next-ground)*5);
        ground = next;
        if (airborne && height<=ground && verticalSpeed<=0) {
          airborne = false;
          landing = Math.min(1,-verticalSpeed/liftSpeed);
          verticalSpeed = 0;
        }
        if (!airborne) height = ground;
        // The shoes meet every tread. The lens travels along a smoother path.
        cameraBase += (ground-cameraBase)*(1-Math.exp(-dt*10));
      }
    },
  };
}

export type Locomotion = ReturnType<typeof createLocomotion>;
