import {
  CHUNXI_DISTRICT, CHUNXI_STREET_LAYOUT, CITY_DISTRICTS, CITY_WORLD_LIMIT, DELIVERY_ROUTE, KUANZHAI_WALK_ENTRANCE,
  findDistrictForWorldPosition, getDistrictUnlockLabel,
  type CityDistrictConfig, type CityMovementInput, type DeliveryCommand, type DeliveryMessage,
  CITY_VEHICLE_SPEED, CITY_VEHICLE_UPGRADED_SPEED, CITY_VEHICLE_UPGRADE_COST,
  type DeliveryUpdate, type VehicleState,
} from '@rongcheng/shared';
import { deliveryTarget } from './delivery-navigation.js';
import {
  TIANFU_DISTRICT_ID, TIANFU_EXITS, TIANFU_LIMIT, TIANFU_NAME, TIANFU_ROUTES,
} from '../simulation/tianfu-layout.js';
import { createSliceMap, createTianfuMap } from './tianfu-map.js';
import { SLICE_BOUNDS, SLICE_ROUTES, type SliceData } from '../simulation/chengdu-slice.js';
import type { PlayableMap } from '../renderer/chengdu-playable-scene.js';
import { createStreetMap } from './rphone-map.js';
import type { Place, RouteView } from './route-guidance.js';
import { gears, vehicles, type GarageState, type RideGear, type VehicleId } from '../simulation/garage.js';

type Page = 'orders' | 'map' | 'wallet' | 'inbox' | 'garage';
type JobRoute = { pickup: CityMovementInput & { name: string }; delivery: CityMovementInput & { name: string }; reward: number };
const apps: { id: Page; icon: string; title: string }[] = [
  { id: 'orders', icon: 'M5 8h14l1 12H4L5 8Zm4 2V7a3 3 0 0 1 6 0v3', title: '订单' },
  { id: 'map', icon: 'm3 6 6-3 6 3 6-3v15l-6 3-6-3-6 3V6Zm6-3v15m6-12v15', title: '地图' },
  { id: 'wallet', icon: 'M3 7a2 2 0 0 1 2-2h12v4m1 10H5a2 2 0 0 1-2-2V7m0 2h16a2 2 0 0 1 2 2v1m0 0h-5a2 2 0 1 0 0 4h5v-4Zm0 4v1a2 2 0 0 1-2 2h-1', title: '钱包' },
  { id: 'inbox', icon: 'M4 4h16v13H9l-5 4V4Zm4 5h8m-8 4h5', title: '消息' },
  { id: 'garage', icon: 'M2 10 12 4l10 6v10H2V10Zm5 10v-8h10v8m-10-4h10', title: '车库' },
];

const number = new Intl.NumberFormat('zh-CN');
const svgNS='http://www.w3.org/2000/svg';
function glyph(d:string) {
  const svg=document.createElementNS(svgNS,'svg');
  svg.setAttribute('viewBox','0 0 24 24');
  svg.setAttribute('aria-hidden','true');
  const path=document.createElementNS(svgNS,'path');
  path.setAttribute('d',d);svg.append(path);
  return svg;
}

function element<K extends keyof HTMLElementTagNameMap>(tag: K, className: string, label?: string) {
  const node = document.createElement(tag);
  node.className = className;
  if (label !== undefined) node.textContent = label;
  return node;
}

function button(className: string, label: string, click: () => void) {
  const node = element('button', className, label);
  node.type = 'button';
  node.addEventListener('click', click);
  return node;
}

function mapLegend(entries: readonly (readonly [className: string, label: string])[]) {
  const legend = element('ul', 'phone-map-legend');
  legend.setAttribute('aria-label', '地图图例');
  for (const [kind, label] of entries) {
    const item = element('li', `phone-map-key ${kind}`, label);
    legend.append(item);
  }
  return legend;
}

function messageText(message: DeliveryMessage): string {
  if (message.status === 'settled') return `配送完成 · +${message.amount} 蓉币`;
  const label = message.status === 'timeout' ? '订单超时'
    : message.status === 'crashed' ? '摔车中止'
    : message.status === 'cancelled' ? '订单取消' : '配送失败';
  return `${label} · ${message.amount === '0' ? '无扣罚' : `${message.amount} 蓉币`}`;
}

export function createCityPhone(container: HTMLElement, callbacks: {
  canOpen?(): boolean;
  onToggle(open: boolean): void;
  onCommand(command: DeliveryCommand): void;
  onNavigate?(goal:Place|undefined):void;
  onSelectVehicle?(id:VehicleId,buy:boolean):void;
  onSelectGear?(gear:RideGear):void;
}, layout?: 'tianfu', slice?: SliceData, playable?: PlayableMap) {
  const isTianfu = layout === 'tianfu';
  const districtName = playable ? '天府广场 · 城西' : slice ? '天府广场 · 春熙路' : isTianfu ? TIANFU_NAME : '春熙路';
  const garageEnabled = Boolean(callbacks.onSelectVehicle);
  const worldLimit = isTianfu ? TIANFU_LIMIT : CITY_WORLD_LIMIT;
  const districtId = isTianfu ? TIANFU_DISTRICT_ID : CHUNXI_DISTRICT.districtId;
  const districts = isTianfu ? CITY_DISTRICTS.map((district): CityDistrictConfig => {
    if (district.districtId === TIANFU_DISTRICT_ID) return {
      ...district, stage: 1, isPlayable: true, unlockState: 'playable',
      landmarks: slice || playable ? ['天府广场', '四川科技馆', '成都体育中心']
        : ['太极铺装', '西侧金色喷泉', '东侧下沉广场', '四川科技馆'],
    };
    if (playable && ['kuanzhai','renmin-park'].includes(district.districtId)) return {
      ...district, stage:1, isPlayable:true, unlockState:'playable', transportLinks:[],
    };
    if (district.districtId === CHUNXI_DISTRICT.districtId && !slice) return { ...district, isPlayable: false, unlockState: 'locked' };
    return district;
  }) : CITY_DISTRICTS;
  const currentDistrict = districts.find((district) => district.districtId === districtId)!;
  const defaultRoute = playable?.routes[0] ?? (slice ? SLICE_ROUTES[0]! : isTianfu ? TIANFU_ROUTES[0] : DELIVERY_ROUTE);
  const launch = button('phone-launch', '', () => setOpen(true));
  launch.setAttribute('aria-label', '打开 RPhone');
  launch.setAttribute('aria-haspopup', 'dialog');
  const badge = element('span', 'phone-badge');
  badge.hidden = true;
  launch.append(element('span', 'phone-icon', 'R'), element('span', 'phone-launch-label', 'RPhone'), element('kbd', '', 'M'), badge);

  const dialog = element('dialog', 'city-phone');
  dialog.setAttribute('aria-labelledby', 'phone-title');
  const speaker = element('div', 'phone-speaker');
  speaker.setAttribute('aria-hidden', 'true');
  const header = element('header', 'phone-header');
  const heading = element('div', '');
  const title = element('h1', '', 'RPhone');
  title.id = 'phone-title';
  heading.append(title, element('p', 'phone-area', `${districtName} · 城市随身服务`));
  const close = button('phone-close', '×', () => setOpen(false));
  close.setAttribute('aria-label', '收起手机');
  header.append(heading, close);

  const tabs = element('nav', 'phone-apps');
  tabs.setAttribute('aria-label', 'RPhone 应用');
  const appButtons = new Map<Page, HTMLButtonElement>();
  const inboxBadge = element('span', 'phone-badge');
  inboxBadge.hidden = true;
  for (const app of apps) {
    if (app.id==='garage' && !garageEnabled) continue;
    const item = button('phone-app', '', () => { page = app.id; render(); });
    const symbol=element('span','phone-app-icon');symbol.append(glyph(app.icon));
    item.append(symbol, element('span', '', app.title));
    if (app.id === 'inbox') item.append(inboxBadge);
    appButtons.set(app.id, item);
    tabs.append(item);
  }
  if (garageEnabled) tabs.classList.add('has-garage');

  const content = element('section', 'phone-content');
  const feedback = element('p', 'phone-feedback');
  feedback.setAttribute('role', 'status');
  const footer = element('footer', 'phone-footer', '收起后继续探索');
  dialog.append(speaker, header, tabs, content, feedback, footer);
  container.append(launch, dialog);

  let page: Page = 'orders';
  let profile: DeliveryUpdate['profile'];
  let nextRoute: JobRoute = defaultRoute;
  let vehicle: VehicleState | undefined;
  let garage: GarageState | undefined;
  let category: '全部' | '自行车' | '电摩' = '全部';
  let highFirst = false;
  let online = false;
  let pending = false;
  let nearby = false;
  let position: CityMovementInput = { x: 0, z: 0 };
  let facing = Math.PI;
  let route:RouteView|undefined;
  let streets:ReturnType<typeof createStreetMap>|undefined;
  let selectedDistrict = currentDistrict;
  let notice = '';
  let vehicleNotice = '';
  let actionButton: HTMLButtonElement | undefined;
  let refreshOrders: (() => void) | undefined;
  let cancelButton: HTMLButtonElement | undefined;
  let refreshMapLocation: (() => void) | undefined;
  let refreshMapStops: (() => void) | undefined;
  let deadline: HTMLElement | undefined;

  function setOpen(open: boolean) {
    if (open === dialog.open || (open && callbacks.canOpen?.()===false)) return;
    callbacks.onToggle(open);
    if (open) {
      render();
      dialog.showModal();
      close.focus();
    } else {
      streets?.dispose();
      dialog.close();
      launch.focus();
    }
  }

  function drawPosition(node: HTMLElement, point: CityMovementInput) {
    const [minX, minZ, maxX, maxZ] =
      (slice ? SLICE_BOUNDS : [-worldLimit,-worldLimit,worldLimit,worldLimit]);
    const left = `${(100 * (point.x - minX) / (maxX - minX)).toFixed(1)}%`;
    const top = `${(100 * (point.z - minZ) / (maxZ - minZ)).toFixed(1)}%`;
    if (node.style.left !== left) node.style.left = left;
    if (node.style.top !== top) node.style.top = top;
  }

  function updateControls() {
    if (actionButton) {
      const disabled = !online || !profile || pending || (Boolean(deliveryTarget(profile.order)) && !nearby);
      if (actionButton.disabled !== disabled) actionButton.disabled = disabled;
    }
    if (cancelButton && cancelButton.disabled !== (!online || pending)) {
      cancelButton.disabled = !online || pending;
    }
    if (deadline && !deadline.hidden && profile?.order) {
      const seconds = Math.max(0, Math.ceil((profile.order.expiresAt - Date.now()) / 1000));
      const label = `剩余 ${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
      if (deadline.textContent !== label) deadline.textContent = label;
    }
  }

  function updateFeedback() {
    const label = (page === 'garage' || page === 'wallet' && !garageEnabled ? vehicleNotice : notice)
      || (online && !profile ? '正在同步游客资料' : !online ? '联机恢复后可继续操作' : '');
    if (feedback.textContent !== label) feedback.textContent = label;
  }

  function render() {
    refreshOrders = undefined;
    actionButton = undefined;
    cancelButton = undefined;
    refreshMapLocation = undefined;
    refreshMapStops = undefined;
    streets?.dispose();
    streets=undefined;
    deadline = undefined;
    for (const [id, item] of appButtons) {
      if (page === id) item.setAttribute('aria-current', 'page');
      else item.removeAttribute('aria-current');
    }

    content.classList.toggle('street-page',Boolean(playable && page==='map'));
    dialog.classList.toggle('has-vehicle-list',page==='garage' && garageEnabled);
    content.scrollTop=0;
    const subordinate={orders:'本地配送',map:playable?'城西街区　↑ 北':'北向地图',wallet:'街区账户',inbox:'服务通知',garage:'本地车辆'};
    const appHeading=element('div','phone-page-heading');
    appHeading.append(element('h2','',apps.find((app) => app.id === page)!.title),element('span','',subordinate[page]));
    content.replaceChildren(appHeading);
    if (page === 'orders') {
      const route = element('div', 'phone-card phone-route');
      const routeStatus = element('p', 'phone-eyebrow');
      const reward = element('p', 'phone-reward');
      const countdown = element('p', 'phone-deadline');
      const note = element('p', 'phone-note');
      const from = element('strong', '');
      const to = element('strong', '');
      route.append(routeStatus, from, element('div', 'phone-route-line', '↓'), to, reward, countdown);

      const action = button('phone-action', '', () => {
        const order = profile?.order;
        const target = deliveryTarget(order);
        callbacks.onCommand(target && order ? { action: target.action, orderId: order.id } : { action: 'accept' });
      });
      const cancel = button('phone-read phone-cancel', '取消订单', () => {
        const order = profile?.order;
        if (order && deliveryTarget(order)) callbacks.onCommand({ action: 'cancel', orderId: order.id });
      });
      const showMap=button('phone-read phone-order-map','查看配送地图',()=>{
        callbacks.onNavigate?.(undefined);
        page='map';render();appButtons.get('map')?.focus();
      });
      actionButton = action;
      cancelButton = cancel;
      deadline = countdown;
      const utilities=element('div','phone-order-utilities');
      utilities.append(showMap,cancel);
      content.append(route, action, note, utilities);

      refreshOrders = () => {
        const order = profile?.order;
        const target = deliveryTarget(order);
        const stage = target ? (target.action === 'pickup' ? '等待取餐' : '配送中')
          : order?.status === 'settled' ? '上一单已结算' : order?.status === 'timeout' ? '上一单已超时'
          : order?.status === 'cancelled' ? '上一单已取消' : `${districtName}配送`;
        const pickupName = target ? order?.pickup.name ?? defaultRoute.pickup.name : nextRoute.pickup.name;
        const deliveryName = target ? order?.delivery.name ?? defaultRoute.delivery.name : nextRoute.delivery.name;
        if (from.textContent !== pickupName) from.textContent = pickupName;
        if (to.textContent !== deliveryName) to.textContent = deliveryName;
        const pay = `配送报酬 +${target && order ? order.reward : nextRoute.reward} 蓉币`;
        const actionLabel = target ? (target.action === 'pickup' ? '确认取餐' : '确认送达') : '接单';
        const guidance = target ? `到达「${target.name}」后，可在街区按 E 交互。` : '';
        if (routeStatus.textContent !== stage) routeStatus.textContent = stage;
        if (reward.textContent !== pay) reward.textContent = pay;
        if (action.textContent !== actionLabel) action.textContent = actionLabel;
        if (note.textContent !== guidance) note.textContent = guidance;
        const hideDetails = target === undefined;
        if (note.hidden !== hideDetails) note.hidden = hideDetails;
        if (countdown.hidden !== hideDetails) countdown.hidden = hideDetails;
        if (cancel.hidden !== hideDetails) cancel.hidden = hideDetails;
        showMap.hidden=hideDetails;
      };
      refreshOrders();
    } else if (page === 'map') {
      const mapSection = element('section', 'phone-map-section');
      const atlasHeading = element('h3', 'phone-map-heading', '成都全域示意图');
      const atlas = element('div', 'phone-city-map');
      atlas.setAttribute('role', 'group');
      atlas.setAttribute('aria-label', '成都全域片区示意图');
      const river = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
      river.classList.add('phone-atlas-river');
      river.setAttribute('aria-hidden', 'true');
      river.setAttribute('viewBox', '0 0 100 100');
      river.setAttribute('preserveAspectRatio', 'none');
      const riverPath = document.createElementNS('http://www.w3.org/2000/svg', 'path');
      riverPath.setAttribute('d', 'M76 -4 C70 13 82 24 76 39 S70 64 78 77 S78 93 72 104');
      river.append(riverPath);
      const axis = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
      axis.classList.add('phone-atlas-axis');
      axis.setAttribute('aria-hidden', 'true');
      axis.setAttribute('viewBox', '0 0 100 100');
      axis.setAttribute('preserveAspectRatio', 'none');
      const axisPath = document.createElementNS('http://www.w3.org/2000/svg', 'path');
      axisPath.setAttribute('d', 'M63 104 C61 83 60 69 57 55 S56 25 59 -4');
      axis.append(axisPath);
      atlas.append(river, axis, element('span', 'phone-atlas-label river', '锦江'),
        element('span', 'phone-atlas-label axis', '南北中轴'), element('span', 'phone-north', '↑ 北'));
      const districtButtons = new Map<string, HTMLButtonElement>();
      const detail = element('article', 'phone-card phone-district-detail');
      detail.setAttribute('aria-live', 'polite');
      detail.id = 'phone-district-detail';

      const selectDistrict = (district: CityDistrictConfig) => {
        selectedDistrict = district;
        for (const [id, item] of districtButtons) {
          const selected = id === district.districtId;
          item.classList.toggle('selected', selected);
          item.setAttribute('aria-pressed', String(selected));
        }
        const transport = district.transportLinks.length
          ? district.transportLinks.map((link) => {
            const label = link.label.replace(/（指示牌）$/, '');
            return `${label}（${link.status === 'signposted' ? '指示牌' : '筹备中'}）`;
          }).join('、')
          : '暂无交通入口';
        detail.replaceChildren(
          element('p', 'phone-eyebrow', `${getDistrictUnlockLabel(district.unlockState)} · 第 ${district.stage} 期`),
          element('strong', '', district.name),
          element('p', 'phone-note', district.landmarks.join(' · ')),
          element('p', 'phone-note', `交通入口 · ${transport}`),
        );
      };

      for (const district of districts) {
        const label = `${district.name} · ${getDistrictUnlockLabel(district.unlockState)}`;
        const item = button(`phone-district ${district.unlockState}`, district.mapLabel ?? district.name, () => selectDistrict(district));
        item.dataset.districtId = district.districtId;
        item.style.left = `${district.mapPosition.x}%`;
        item.style.top = `${district.mapPosition.y}%`;
        item.title = label;
        item.setAttribute('aria-label', label);
        item.setAttribute('aria-controls', detail.id);
        districtButtons.set(district.districtId, item);
        atlas.append(item);
      }
      selectDistrict(selectedDistrict);
      const location = element('p', 'phone-map-neighborhood');
      mapSection.append(atlasHeading, location, atlas, mapLegend([
        ['current', '所在片区'], ['playable', '可玩'], ['locked', '锁定'], ['horizon', '远景'],
      ]), detail);

      if (playable) {
        streets=createStreetMap(playable,place=>callbacks.onNavigate?.(place));
        refreshMapLocation=()=>{
          const job=deliveryTarget(profile?.order) ? profile?.order ?? undefined : undefined;
          streets?.update({player:position,facing,route,job});
          const current=playable.districtAt(position.x,position.z);
          const label='当前位置 · '+current.name;
          if (location.textContent===label) return;
          location.textContent=label;
          for (const [id,item] of districtButtons) {
            if (id===current.id && !item.classList.contains('current')) {
              item.classList.add('current');
              item.setAttribute('aria-current','location');
            } else if (id!==current.id && item.classList.contains('current')) {
              item.classList.remove('current');
              item.removeAttribute('aria-current');
            }
          }
        };
        refreshMapStops=refreshMapLocation;
        content.append(streets.root,mapSection);
        refreshMapLocation();
      } else {
        const localSection = element('section', 'phone-map-section phone-local-section');
        const localHeader=element('div','phone-local-header');
        const localLocation=element('p','phone-map-location phone-map-neighborhood');
        const localTitle=element('div','');
        localTitle.append(element('h3', 'phone-map-heading', `${districtName}局部导航`),localLocation);
        localHeader.append(localTitle);
        localSection.append(localHeader);
        const map = element('div', 'phone-map');
        map.setAttribute('role', 'group');
        map.setAttribute('aria-label', `${districtName}局部地图，含玩家、取餐点、送达点及地标`);
        const mapScale = 100 / (worldLimit * 2);
        let credit:HTMLAnchorElement|undefined;
        const addStreet = (point: CityMovementInput, width: number, height: number, kind = '') => {
          const street = element('span', `phone-local-street ${kind}`);
          drawPosition(street, point);
          street.style.width = `${width * mapScale}%`;
          street.style.height = `${height * mapScale}%`;
          map.append(street);
        };
        if (slice) {
          map.append(createSliceMap(slice));
          credit = element('a', 'phone-map-attribution', slice.attribution);
          credit.href = 'https://www.openstreetmap.org/copyright';
          credit.target = '_blank';
          credit.rel = 'noopener';
        } else if (isTianfu) {
          map.append(createTianfuMap());
        } else {
          const { promenadeWidth, crossStreetWidth, crossStreetZ, sideRoadWidth, sideRoadX } = CHUNXI_STREET_LAYOUT;
          addStreet({ x: 0, z: 0 }, promenadeWidth, worldLimit * 2, 'pedestrian');
          for (const x of [-sideRoadX, sideRoadX]) addStreet({ x, z: 0 }, sideRoadWidth, worldLimit * 2);
          for (const z of crossStreetZ) addStreet({ x: 0, z }, worldLimit * 2, crossStreetWidth);
        }
        map.append(element('span', 'phone-north', '↑ 北'));
        const pickup = element('span', 'phone-pin pickup', '取');
        const delivery = element('span', 'phone-pin delivery', '送');
        const mapPlayer = element('span', 'phone-pin you');
        mapPlayer.append(glyph('M12 3 5 19l7-3 7 3L12 3Z'));
        const exits = slice ? [
          { x: 0, z: 0, name: '天府广场' }, { x: 12, z: -61, name: '成都体育中心' },
          { x: 126, z: 23, name: '春熙路' }, { x: 174, z: 42, name: '太古里' },
        ] : isTianfu ? TIANFU_EXITS : [{ ...KUANZHAI_WALK_ENTRANCE, name: '宽窄巷子方向牌' }];
        for (const exit of exits) {
          const sign = element('span','phone-pin wayfinding','牌');
          sign.title=exit.name;
          drawPosition(sign,exit);
          map.append(sign);
        }
        map.append(pickup,delivery,mapPlayer);
        refreshMapStops = () => {
          const order = profile?.order;
          const active = deliveryTarget(order) ? order : undefined;
          pickup.classList.toggle('active',Boolean(active?.status==='heading_to_pickup'));
          delivery.classList.toggle('active',Boolean(active?.status==='heading_to_delivery'));
          drawPosition(pickup,active?.pickup ?? nextRoute.pickup);
          drawPosition(delivery,active?.delivery ?? nextRoute.delivery);
        };
        let previousDistrictId: string | undefined;
        let previousLocation: string | undefined;
        let hasLocation = false;
        refreshMapLocation = () => {
          const district = slice && position.x >= 101
            ? districts.find((item) => item.districtId === CHUNXI_DISTRICT.districtId)
            : isTianfu ? currentDistrict : findDistrictForWorldPosition(position);
          const districtId = district?.districtId;
          if (!hasLocation || previousDistrictId !== districtId) {
            if (previousDistrictId) {
              const previous = districtButtons.get(previousDistrictId);
              previous?.classList.remove('current');
              previous?.removeAttribute('aria-current');
            }
            const current = district ? districtButtons.get(district.districtId) : undefined;
            current?.classList.add('current');
            current?.setAttribute('aria-current', 'location');
            mapPlayer.hidden = !district?.isPlayable;
            previousDistrictId = districtId;
            hasLocation = true;
          }
          const label=district?.isPlayable ? `当前位置 · ${district.name}` : '当前位置 · 不在已开放片区';
          if (label!==previousLocation) {
            location.textContent=label;
            localLocation.textContent=label;
            previousLocation=label;
          }
          if (!mapPlayer.hidden) {
            drawPosition(mapPlayer,position);
            const angle=`${Math.round((Math.PI-facing)*180/Math.PI)}deg`;
            if(mapPlayer.style.getPropertyValue('--marker-angle')!==angle) mapPlayer.style.setProperty('--marker-angle',angle);
          }
        };
        refreshMapStops();
        refreshMapLocation();
        localSection.append(map, mapLegend([
          ['current', '你的位置'], ['pickup', '取餐点'], ['delivery', '送达点'], ['wayfinding', '道路方向牌'],
        ]));
        if (credit) localSection.append(credit);
        if (isTianfu) content.append(localSection, mapSection);
        else content.append(mapSection, localSection);
      }
    } else if (page === 'wallet') {
      const wallet = element('div', 'phone-card phone-wallet');
      wallet.append(
        element('p', 'phone-eyebrow', '可用余额'),
        element('strong', '', profile ? number.format(BigInt(profile.balance)) : '—'),
        element('span', '', '蓉币'),
      );
      content.append(wallet, element('p', 'phone-note', '订单结算和扣罚记录可在消息中查看。'));
      if (garageEnabled) {
        content.append(button('phone-read','前往车库',()=>{ page='garage';render(); }));
        updateFeedback();
        return;
      }
      const scooter = element('article', 'phone-card');
      const speed = vehicle?.upgraded ? CITY_VEHICLE_UPGRADED_SPEED : CITY_VEHICLE_SPEED;
      scooter.append(
        element('strong', '', '共享电摩'),
        element('p', 'phone-note', vehicle
          ? `${vehicle.mounted ? '骑行中' : '可免费使用'} · ${speed} 米/秒`
          : '正在同步载具状态'),
      );
      const upgrade = button('phone-action', vehicle?.upgraded
        ? '已提速'
        : `提速升级 · ${CITY_VEHICLE_UPGRADE_COST} 蓉币`, () => callbacks.onCommand({ action: 'upgrade_vehicle' }));
      upgrade.disabled = !online || !profile || !vehicle || pending || vehicle.upgraded;
      scooter.append(upgrade);
      content.append(scooter);
    } else if (page === 'garage' && garage) {
      const balance=profile ? Number(profile.balance) : 0;
      const current=vehicles[garage.selected];
      function preview(id:VehicleId) {
        const image=element('img','garage-preview');
        image.src=import.meta.env.BASE_URL+'assets/garage/'+id+'.webp';
        image.width=512;
        image.height=320;
        image.alt='';
        return image;
      }
      const active=element('article','phone-card garage-current');
      active.append(preview(garage.selected),element('p','phone-eyebrow',vehicle?.mounted?'骑行中 · 下车后可换车':'当前车辆 · 收起后按 V 上车'),
        element('strong','',current.name));
      const speeds=element('div','garage-filters');
      speeds.setAttribute('aria-label','骑行速度档位');
      gears.forEach((label,i)=>{
        const item=button('phone-read',label,()=>callbacks.onSelectGear?.(i as RideGear));
        item.title=`${Math.round(current.speeds[i as RideGear]*3.6)} km/h`;
        item.setAttribute('aria-pressed',String(i===garage!.gear));
        speeds.append(item);
      });
      active.append(element('p','phone-note',`当前限速 ${Math.round(current.speeds[garage.gear]*3.6)} km/h`),speeds);
      const filters=element('div','garage-filters');
      filters.setAttribute('aria-label','载具分类');
      for (const kind of ['全部','自行车','电摩'] as const) {
        const item=button('phone-read',kind,()=>{category=kind;render();content.querySelector<HTMLElement>('.garage-filters[aria-label="载具分类"] [aria-pressed="true"]')?.focus();});
        item.setAttribute('aria-pressed',String(kind===category));
        filters.append(item);
      }
      filters.append(button('phone-read garage-sort',highFirst?'价格 ↓':'价格 ↑',()=>{
        highFirst=!highFirst;render();content.querySelector<HTMLElement>('.garage-sort')?.focus();
      }));
      appHeading.lastElementChild?.remove();
      appHeading.append(element('span','garage-balance','余额 '+number.format(balance)+' 蓉币'));
      content.append(active,filters);
      for (const [id,model] of (Object.entries(vehicles) as [VehicleId,(typeof vehicles)[VehicleId]][])
        .sort((a,b)=>(a[1].price-b[1].price)*(highFirst?-1:1))) {
        if (category!=='全部' && category!==model.kind) continue;
        const owned=garage.owned.includes(id), selected=garage.selected===id;
        const card=element('article','phone-card garage-vehicle');
        const action=button('phone-action',selected?'已选用':owned?'选用':balance<model.price?'蓉币不足':'购买并选用',
          ()=>callbacks.onSelectVehicle?.(id,!owned));
        action.disabled=selected || Boolean(vehicle?.mounted) || !owned && balance<model.price;
        action.setAttribute('aria-label',action.textContent+' · '+model.name);
        const specs=element('div','garage-specs');
        specs.append(element('strong','',model.name),element('p','phone-note',
          `${owned?'已拥有':model.price+' 蓉币'} · 最高 ${Math.round(model.speeds[2]*3.6)} km/h`));
        card.classList.toggle('is-equipped',selected);
        card.append(preview(id),specs,action);
        content.append(card);
      }
    } else {
      const messages = profile?.messages ?? [];
      if (!messages.length) content.append(element('p', 'phone-note', '暂无系统消息'));
      for (const message of messages) {
        const row = element('article', 'phone-card phone-message');
        row.append(element('p', 'phone-eyebrow', message.unread ? '系统 · 未读' : '系统 · 已读'),
          element('strong', '', messageText(message)));
        if (message.unread) {
          const mark = button('phone-read', '标为已读', () => callbacks.onCommand({ action: 'read', orderId: message.orderId }));
          mark.disabled = !online || pending;
          row.append(mark);
        }
        content.append(row);
      }
    }
    updateFeedback();
    updateControls();
  }

  function onKey(event: KeyboardEvent) {
    if (event.code !== 'KeyM' || event.repeat || event.ctrlKey || event.altKey || event.metaKey) return;
    event.preventDefault();
    setOpen(!dialog.open);
  }

  dialog.addEventListener('cancel', (event) => {
    event.preventDefault();
    setOpen(false);
  });
  window.addEventListener('keydown', onKey);

  return {
    get open() { return dialog.open; },
    showMap() { page='map'; if (dialog.open) render(); else setOpen(true); },
    showGarage() { page='garage'; if (dialog.open) render(); else setOpen(true); },
    update(next: DeliveryUpdate['profile'], isOnline: boolean, isPending: boolean, status: string,
      nextVehicle?: VehicleState, nextVehicleNotice = '', availableRoute: JobRoute = defaultRoute, nextGarage?:GarageState) {
      profile = next;
      nextRoute = availableRoute;
      vehicle = nextVehicle;
      garage = nextGarage;
      vehicleNotice = nextVehicleNotice;
      online = isOnline;
      pending = isPending;
      notice = status;
      const unread = profile?.messages.filter((message) => message.unread).length ?? 0;
      for (const node of [badge, inboxBadge]) {
        if (node.hidden !== (unread === 0)) node.hidden = unread === 0;
        const label = unread > 9 ? '9+' : String(unread);
        if (node.textContent !== label) node.textContent = label;
      }
      const launchLabel = unread ? `打开 RPhone，${unread} 条未读消息` : '打开 RPhone';
      if (launch.getAttribute('aria-label') !== launchLabel) launch.setAttribute('aria-label', launchLabel);
      if (dialog.open && refreshOrders) {
        refreshOrders();
        updateControls();
        updateFeedback();
      } else if (dialog.open && refreshMapStops) {
        refreshMapStops();
        updateFeedback();
      } else if (dialog.open) {
        const focused = document.activeElement;
        const restoreFocus = focused instanceof HTMLElement && content.contains(focused);
        render();
        if (restoreFocus) {
          const nextFocus = content.querySelector<HTMLElement>('button:not(:disabled)') ?? appButtons.get(page);
          nextFocus?.focus();
        }
      }
    },
    updateLocation(next: CityMovementInput, near: boolean, playerFacing=Math.PI, guidance?:RouteView) {
      position = next;
      nearby = near;
      facing=playerFacing;
      route=guidance;
      if (!dialog.open) return;
      refreshMapLocation?.();
      updateControls();
    },
    dispose() {
      window.removeEventListener('keydown', onKey);
      streets?.dispose();
      dialog.close();
      dialog.remove();
      launch.remove();
    },
  };
}
