import type { CityMovementInput } from './index.js';

export type DistrictStage = 1 | 2 | 3;
export type DistrictUnlockState = 'playable' | 'locked' | 'horizon';

export interface DistrictTransportLink {
  id: string;
  mode: 'metro' | 'ride-hailing' | 'portal';
  label: string;
  targetDistrictId?: string | undefined;
  enabled: boolean;
  /** A signposted wayfinding cue or a future transport plan. Neither is live transport. */
  status: 'signposted' | 'planned';
}

export interface DistrictWorldBounds {
  minX: number;
  maxX: number;
  minZ: number;
  maxZ: number;
}

export interface CityDistrictConfig {
  districtId: string;
  name: string;
  center: { x: number; z: number };
  worldBounds?: DistrictWorldBounds;
  mapPosition: { x: number; y: number };
  mapLabel?: string;
  landmarks: readonly string[];
  stage: DistrictStage;
  unlockState: DistrictUnlockState;
  isPlayable: boolean;
  transportLinks: readonly DistrictTransportLink[];
  raceTrackHook: string | null;
  parkourRouteHook: string | null;
  shopPoints: readonly string[];
  pickupPoints: readonly string[];
}

// Chengdu schematic axes use +X east and +Z south, preserving district relationships without survey precision.


const transport = (
  id: string,
  mode: DistrictTransportLink['mode'],
  label: string,
  targetDistrictId?: string,
  status: DistrictTransportLink['status'] = 'planned',
): DistrictTransportLink => ({
  id,
  mode,
  label,
  ...(targetDistrictId ? { targetDistrictId } : {}),
  enabled: false,
  status,
});

export const CITY_DISTRICTS: readonly CityDistrictConfig[] = [
  {
    districtId: 'chunxi-taikoo', name: '春熙路—太古里', mapLabel: '春熙·太古里', center: { x: 0, z: 0 }, worldBounds: { minX: -20, maxX: 20, minZ: -20, maxZ: 20 }, mapPosition: { x: 60, y: 50 },
    landmarks: ['熊猫爬楼剪影', '灰瓦玻璃街巷', '春熙小食铺与巷口冰粉'], stage: 1, unlockState: 'playable', isPlayable: true,
    transportLinks: [transport('chunxi-metro', 'metro', '春熙路站', 'tianfu-square'), transport('chunxi-ride', 'ride-hailing', '网约车上车点', 'kuanzhai')],
    raceTrackHook: 'chunxi-night-loop', parkourRouteHook: 'taikoo-rooftop-placeholder',
    shopPoints: ['春熙小食铺', '蓉城茶铺'], pickupPoints: ['春熙小食铺'],
  },
  {
    districtId: 'kuanzhai', name: '宽窄巷子', center: { x: -36, z: -15 }, mapPosition: { x: 28, y: 34 },
    landmarks: ['灰砖院墙', '木格窗巷口'], stage: 1, unlockState: 'locked', isPlayable: false,
    transportLinks: [transport('kuanzhai-walk', 'portal', '西巷步行入口（指示牌）', 'chunxi-taikoo', 'signposted')],
    raceTrackHook: null, parkourRouteHook: 'kuanzhai-roofline-placeholder', shopPoints: [], pickupPoints: [],
  },
  {
    districtId: 'gaoxin-global', name: '高新—环球中心方向', mapLabel: '高新·环球', center: { x: 5, z: 62 }, mapPosition: { x: 64, y: 91 },
    landmarks: ['高新区天际线意象', '环球中心方向剪影'], stage: 2, unlockState: 'locked', isPlayable: false,
    transportLinks: [transport('gaoxin-ride', 'ride-hailing', '高新方向上车点')], raceTrackHook: null, parkourRouteHook: null,
    shopPoints: [], pickupPoints: [],
  },
  {
    districtId: 'renmin-park', name: '人民公园', center: { x: -24, z: -13 }, mapPosition: { x: 47, y: 41 },
    landmarks: ['茶馆意象', '林荫水岸'], stage: 2, unlockState: 'locked', isPlayable: false,
    transportLinks: [transport('renmin-metro', 'metro', '人民公园站')], raceTrackHook: null, parkourRouteHook: null,
    shopPoints: [], pickupPoints: [],
  },
  {
    districtId: 'tianfu-square', name: '天府广场', center: { x: -13, z: 15 }, mapPosition: { x: 54, y: 58 },
    landmarks: ['城市中心广场', '南北中轴'], stage: 2, unlockState: 'locked', isPlayable: false,
    transportLinks: [transport('tianfu-metro', 'metro', '天府广场换乘站', 'chunxi-taikoo')], raceTrackHook: 'central-axis-placeholder', parkourRouteHook: null,
    shopPoints: [], pickupPoints: [],
  },
  {
    districtId: 'jinli', name: '锦里', center: { x: -26, z: 34 }, mapPosition: { x: 45, y: 72 },
    landmarks: ['红灯笼街巷', '川西屋檐'], stage: 2, unlockState: 'locked', isPlayable: false,
    transportLinks: [transport('jinli-ride', 'ride-hailing', '锦里网约车点')], raceTrackHook: null, parkourRouteHook: null,
    shopPoints: [], pickupPoints: [],
  },
  {
    districtId: 'yulin', name: '玉林路', center: { x: 1, z: 45 }, mapPosition: { x: 62, y: 81 },
    landmarks: ['社区街巷', '夜生活灯牌'], stage: 2, unlockState: 'locked', isPlayable: false,
    transportLinks: [transport('yulin-ride', 'ride-hailing', '玉林路上车点')], raceTrackHook: null, parkourRouteHook: null,
    shopPoints: [], pickupPoints: [],
  },
  {
    districtId: 'jianshe-road', name: '建设路', center: { x: 35, z: -18 }, mapPosition: { x: 80, y: 37 },
    landmarks: ['小吃街意象', '街角夜市'], stage: 2, unlockState: 'locked', isPlayable: false,
    transportLinks: [transport('jianshe-ride', 'ride-hailing', '建设路上车点')], raceTrackHook: null, parkourRouteHook: null,
    shopPoints: [], pickupPoints: [],
  },
  {
    districtId: 'tower-339', name: '339片区', mapLabel: '339', center: { x: 28, z: 8 }, mapPosition: { x: 76, y: 55 },
    landmarks: ['电视塔剪影', '锦江东岸'], stage: 2, unlockState: 'locked', isPlayable: false,
    transportLinks: [transport('tower-portal', 'portal', '339观景入口')], raceTrackHook: 'riverside-placeholder', parkourRouteHook: null,
    shopPoints: [], pickupPoints: [],
  },
  {
    districtId: 'erxianqiao', name: '成华大道—二仙桥', mapLabel: '二仙桥', center: { x: 48, z: -18 }, mapPosition: { x: 90, y: 32 },
    landmarks: ['成华大道路牌', '二仙桥方向牌'], stage: 2, unlockState: 'locked', isPlayable: false,
    transportLinks: [transport('erxianqiao-ride', 'ride-hailing', '二仙桥上车点')], raceTrackHook: 'chenghua-avenue-placeholder', parkourRouteHook: null,
    shopPoints: [], pickupPoints: [],
  },
  {
    districtId: 'panda-horizon', name: '熊猫基地方向', mapLabel: '熊猫基地', center: { x: 28, z: -62 }, mapPosition: { x: 76, y: 13 },
    landmarks: ['熊猫基地远景入口', '北部林地剪影'], stage: 3, unlockState: 'horizon', isPlayable: false,
    transportLinks: [transport('panda-express', 'portal', '熊猫基地专线入口')], raceTrackHook: null, parkourRouteHook: null,
    shopPoints: [], pickupPoints: [],
  },
  {
    districtId: 'qingcheng-horizon', name: '青城山远景', mapLabel: '青城山', center: { x: -82, z: -46 }, mapPosition: { x: 12, y: 22 },
    landmarks: ['青城山剪影', '西北远景专线'], stage: 3, unlockState: 'horizon', isPlayable: false,
    transportLinks: [transport('qingcheng-express', 'portal', '青城山专线入口')], raceTrackHook: null, parkourRouteHook: null,
    shopPoints: [], pickupPoints: [],
  },
] as const;

export const CHUNXI_DISTRICT = CITY_DISTRICTS[0]!;

export function getDistrictUnlockLabel(state: DistrictUnlockState): string {
  return state === 'playable' ? '一期可玩' : state === 'locked' ? '敬请期待' : '远景';
}

export const KUANZHAI_WALK_ENTRANCE: CityMovementInput = { x: -18, z: 12 };

// World-space layout shared by the street renderer and the phone map.
export const CHUNXI_STREET_LAYOUT = {
  promenadeWidth: 9,
  sideRoadX: 17.2,
  sideRoadWidth: 4.8,
  crossStreetZ: [-14, 14],
  crossStreetWidth: 5.6,
  stationPlaza: { x: -12, z: 8, name: '春熙路站外广场' },
} as const;

export function findDistrictForWorldPosition(position: CityMovementInput): CityDistrictConfig | undefined {
  const bounds = CHUNXI_DISTRICT.worldBounds;
  if (bounds
    && position.x >= bounds.minX && position.x <= bounds.maxX
    && position.z >= bounds.minZ && position.z <= bounds.maxZ) {
    return CHUNXI_DISTRICT;
  }
  return undefined;
}

