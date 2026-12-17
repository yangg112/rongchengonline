import { schema, t, type SchemaType } from '@colyseus/schema';

export const CityPlayerState = schema({
  x: t.number().default(0),
  z: t.number().default(0),
  facing: t.number().default(Math.PI),
  lastProcessedInputSequence: t.number().default(0),
  mounted: t.boolean().default(false),
  vehicleUpgraded: t.boolean().default(false),
}, 'CityPlayerState');

export const CityRoomState = schema({
  players: t.map(CityPlayerState),
}, 'CityRoomState');
export type CityRoomState = SchemaType<typeof CityRoomState>;
