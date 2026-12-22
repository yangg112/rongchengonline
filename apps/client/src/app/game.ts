import * as THREE from 'three';
import { cityMovementSpeed, type CityMovementInput, type DeliveryCommand, type DeliveryUpdate } from '@rongcheng/shared';
import { createCityPhone } from '../ui/city-phone.js';
import { deliveryTarget, getDeliveryNavigation } from '../ui/delivery-navigation.js';
import { createDeliveryMarker } from '../renderer/delivery-marker.js';
import { createRouteArrows } from '../renderer/route-arrows.js';
import '../ui/city-phone.css';
import { createInputController, movementVectorRelativeToCamera } from '../controls/input.js';
import { bindPlayableControls } from '../controls/playable-controls.js';
import type { connectToCity } from '../network/city-connection.js';
import { createCityScene, type RemotePlayerSnapshot } from '../renderer/city-scene.js';
import { createTianfuScene } from '../renderer/tianfu-scene.js';
import { chengduCamera, createFollowCameraState, updateFollowCamera } from '../renderer/camera.js';
import { clampRenderPixelRatio, createFramePacer } from '../renderer/performance.js';
import { createPerformanceSampler } from '../renderer/performance-stats.js';
import { createMovementSync } from '../simulation/movement-sync.js';
import { createLocalDelivery, LOCAL_SAVE_KEY } from '../simulation/local-delivery.js';
import { createPlayerState, updatePlayer, wrapAngle } from '../simulation/player.js';
import { createLocomotion } from '../simulation/v9-locomotion.js';
import {
  moveWithinTianfu, TIANFU_LIMIT, TIANFU_NAME, TIANFU_ORIGIN, tianfuCameraClearance, tianfuGroundHeight,
} from '../simulation/tianfu-layout.js';
import { createHud } from '../ui/hud.js';
import { createWardrobe } from '../ui/wardrobe.js';
import { createRouteGuidance } from '../ui/route-guidance.js';
import { createSliceCollision, SLICE_BOUNDS, SLICE_ORIGIN } from '../simulation/chengdu-slice.js';
import type { SliceData } from '../simulation/chengdu-slice.js';
import type { SliceScene } from '../renderer/chengdu-slice-scene.js';
import type { createPlayableScene, loadPlayableStage } from '../renderer/chengdu-playable-scene.js';
import { rideLimit, vehicles, type RideGear } from '../simulation/garage.js';
import { createDrivingHud } from '../ui/driving-hud.js';
import { createSliceMap, createTianfuMap } from '../ui/tianfu-map.js';

const tianfuCamera = { distance: 7.2, height: 4.4, lookHeight: 1.6, lookAhead: 1.4, clearance: tianfuCameraClearance };
const taikooReviewCamera = { ...chengduCamera, distance: 13.6, lookHeight: 4.6, lookAhead: 3.2 };
const reviewPositions = {
  plaza: { x: 0, z: 4, facing: Math.PI },
  chunxi: { x: 144, z: 51, facing: -3 },
  taikoo: { x: 176, z: 39, facing: .45 },
};

function deliveryErrorText(code: string): string {
  switch (code) {
    case 'guest_invalid': return '游客凭据无效，无法继续使用原存档';
    case 'too_far_from_pickup': return '请先进入取餐点的标记范围';
    case 'too_far_from_delivery': return '请先进入送达点的标记范围';
    case 'order_not_found':
    case 'order_not_ready': return '订单状态已变化，请查看最新进度';
    default: return '订单服务暂不可用，请稍后重试';
  }
}

function vehicleErrorText(code: string, garage = false): string {
  switch (code) {
    case 'insufficient_funds': return '蓉币余额不足';
    case 'phone_open': return '收起手机后再上下车';
    case 'vehicle_mounted': return '请先下车，再换一辆车';
    case 'phone_closed': return garage ? '请在 RPhone 车库选择载具' : '请在 RPhone 钱包里升级';
    default: return '载具服务暂不可用，请稍后重试';
  }
}

export async function createGame(container: HTMLElement): Promise<{ dispose(): void }> {
  const endpoint = import.meta.env.VITE_CITY_SERVER_URL?.trim();
  const mobile = matchMedia('(pointer: coarse)').matches || innerWidth < 620;
  const query = new URLSearchParams(location.search);
  const classic = query.get('map') === 'classic';
  const requestedReview = query.get('review');
  const reviewPositionBase = requestedReview && Object.hasOwn(reviewPositions, requestedReview)
    ? reviewPositions[requestedReview as keyof typeof reviewPositions] : undefined;
  const facingQuery = requestedReview === 'taikoo' ? query.get('facing')?.trim() : undefined;
  const requestedReviewFacing = facingQuery ? Number(facingQuery) : Number.NaN;
  const reviewPosition = reviewPositionBase ? {
    ...reviewPositionBase,
    ...(Number.isFinite(requestedReviewFacing) ? { facing: requestedReviewFacing } : {}),
  } : undefined;
  let sliceData: SliceData | undefined;
  let slice: SliceScene | undefined;
  let playable: Awaited<ReturnType<typeof loadPlayableStage>> | undefined;
  let playableScene: Awaited<ReturnType<typeof createPlayableScene>> | undefined;
  let loading: HTMLElement | undefined;
  let playableCamera: typeof chengduCamera | undefined;
  if (!endpoint && !classic && query.get('map')!=='v8' && !requestedReview) {
    loading=document.createElement('p');
    loading.className='scene-loading';
    loading.setAttribute('role','status');
    loading.textContent='正在载入天府广场 · 单人版';
    container.append(loading);
    const app=await import('../renderer/chengdu-playable-scene.js');
    playable=await app.loadPlayableStage();
    playableScene=await app.createPlayableScene(playable,mobile,error=>showAssetFailure(container,error));
    playableCamera=app.playableCamera;
  } else if (!endpoint && !classic) {
    const { createSliceScene, loadSliceData } = await import('../renderer/chengdu-slice-scene.js');
    sliceData = await loadSliceData();
    if (requestedReview === 'taikoo') {
      for (const zone of sliceData.zones) {
        zone.previewOnly = true;
        if (zone.id === 'taikoo') zone.signs = zone.street?.signs ?? [];
      }
    }
    slice = await createSliceScene(sliceData, mobile, (error) => showAssetFailure(container, error), query.get('light') === 'dusk');
    container.dataset.cityLayout = 'chengdu-v8';
  }
  const collision = playable?.navigation ?? (sliceData && createSliceCollision(sliceData.zones));
  const cameraProfile = requestedReview === 'taikoo' ? taikooReviewCamera : collision ? {
    ...(playableCamera ?? chengduCamera), clearance: collision.cameraClearance, frameFeet:Boolean(playable),
    ...(playable && mobile ? {distance:10.8} : {}),
  } : tianfuCamera;
  const groundHeight = playable?.navigation.groundHeight ?? (slice ? () => .061 : tianfuGroundHeight);
  const soloLayout = playable ? 'chengdu-v9' : slice ? 'chengdu-v8' : 'tianfu';
  // Smooth small silhouettes and distant road paint on desktops. Software
  // WebGL and touch devices keep the single-sample fallback.
  const canvas=document.createElement('canvas');
  const context=playable && !mobile ? canvas.getContext('webgl2',{
    antialias:true,alpha:true,failIfMajorPerformanceCaveat:true,
  }) : null;
  const renderer = new THREE.WebGLRenderer({ canvas, ...(context && {context}), antialias: !playable });
  const baseRatio = mobile ? 1 : clampRenderPixelRatio(window.devicePixelRatio);
  let renderRatio = baseRatio;
  let slowSamples = 0;
  renderer.setPixelRatio(baseRatio);
  renderer.shadowMap.enabled = Boolean((slice || playable) && !mobile);
  renderer.shadowMap.type = THREE.PCFShadowMap;
  if (playableScene) {
    playableScene.configureDaylight(Boolean(context),renderer);
    // Count all passes, including the projected rider and the reflecting pond.
    renderer.info.autoReset=false;
  }
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = playable ? .98 : 1.08;
  renderer.setClearColor('#b5c6b5');
  renderer.domElement.setAttribute('aria-label', '蓉城Online 三维成都街区');
  container.append(renderer.domElement);

  const soloCity = endpoint ? undefined : playableScene ?? slice ??
    createTianfuScene((await import('../renderer/chengdu-assets.js')).loadRide);
  const city = soloCity ?? createCityScene();
  // The chase camera stays metres from the rider. Use that room to improve
  // depth precision where distant facade glass and stone meet.
  const camera = new THREE.PerspectiveCamera((slice || playable) ? chengduCamera.fov : soloCity ? 62 : 55, 1, playable ? 0.38 : 0.1,
    playable ? 950 : slice ? 400 : soloCity ? 155 : 100);
  const player = createPlayerState();
  if (soloCity) Object.assign(player.position, playable?.start ?? (slice ? SLICE_ORIGIN : TIANFU_ORIGIN));
  if (slice && reviewPosition && collision?.canStand(reviewPosition.x, reviewPosition.z)) {
    player.position = { x: reviewPosition.x, z: reviewPosition.z };
    player.facing = reviewPosition.facing;
  }
  let browserStorage: Storage | undefined;
  if (!endpoint) {
    try {
      // Fixed-camera reviews use an isolated tab-session save so they never
      // overwrite the player's persistent local save while still exercising persistence.
      browserStorage = reviewPosition ? window.sessionStorage : window.localStorage;
      if (reviewPosition) browserStorage.removeItem(LOCAL_SAVE_KEY);
    } catch { /* Play in memory when browser storage is blocked. */ }
  }
  const local = soloCity ? createLocalDelivery(player,browserStorage,Date.now,soloLayout,collision?.canStand,playable?.map.routes) : undefined;
  const motion = playable && createLocomotion(playable.navigation,player,
    () => local?.garage ? rideLimit(local.garage) : cityMovementSpeed(player.mounted,player.vehicleUpgraded));
  if (motion) playableScene!.bindMotion(motion);
  if (local && soloCity) {
    await soloCity.prepareRide(local.garage.selected);
    soloCity.selectRide(local.garage.selected);
  }
  if (slice || playableScene) {
    // Restore the saved neighborhood before presenting the first frame.
    await (playableScene ?? slice)!.prepareAt(player.position.x,player.position.z);
  }
  if (playable) container.dataset.cityLayout='chengdu-v9';
  let connection: ReturnType<typeof connectToCity> | undefined;
  const cameraState = createFollowCameraState();
  const input = createInputController(window, document);
  const hud = createHud(container, soloCity ? TIANFU_NAME : undefined, Boolean(playable),
    !soloCity || Boolean(requestedReview) || query.get('debug')==='perf');
  const marker = createDeliveryMarker(city.scene, soloCity ? groundHeight : undefined);
  let deliveryProfile: DeliveryUpdate['profile'];
  let authoritativePosition: CityMovementInput | undefined;
  let deliveryNotice = '';
  let upgradeNotice = '';
  let garageNotice = '';
  let garageLoading = false;
  let mountNotice = '';
  let pendingAction: ReturnType<typeof setTimeout> | undefined;
  let pendingMount: { mounted: boolean; timeout: ReturnType<typeof setTimeout> } | undefined;
  let wardrobeOpen = false;
  const routing=playable?.routing();
  const routeGuide=routing && createRouteGuidance(routing.request,playable?.navigation.canTraverse);
  const routeArrows=playable && createRouteArrows(city.scene,playable.navigation);
  const phone = createCityPhone(container, {
    canOpen:()=>!wardrobeOpen,
    onToggle(open) {
      input.setEnabled(!open);
      movementSync.discardPartialInput();
      connection?.setPhoneOpen(open);
    },
    onCommand: sendDelivery,
    onNavigate:goal=>routeGuide?.select(goal),
    ...(local && soloCity && {
      onSelectVehicle:async (id,buy)=>{
        if (garageLoading) return;
        const precheck=local.validateVehicleSelection(id,buy,phone.open);
        if (precheck) {
          garageNotice=vehicleErrorText(precheck,true);
          refreshPhone();
          return;
        }
        garageLoading=true;
        garageNotice='正在载入 · '+vehicles[id].name;
        refreshPhone();
        try {
          // Charge only after the requested model and animation hierarchy validate.
          await soloCity.prepareRide(id);
          if (isDisposed) return;
          const error=local.selectVehicle(id,buy,phone.open);
          garageNotice=error ? vehicleErrorText(error,true) : '';
          if (!error) {
            soloCity.selectRide(id);
            deliveryProfile=local.dispatch({action:'sync'},phone.open).profile;
          }
        } catch (error) {
          console.warn('无法载入车库车型',error);
          garageNotice='车模载入失败，请重试 · '+vehicles[id].name;
        } finally { garageLoading=false; }
        if (isDisposed) return;
        refreshVehicleHud();
        refreshPhone();
      },
      onSelectGear:(gear)=>{
        local.selectGear(gear);
        refreshVehicleHud();
        refreshPhone();
      },
    }),
  }, soloCity ? 'tianfu' : undefined, sliceData, playable?.map);
  const map=playable?.map ?? (local && {
    bounds:sliceData?SLICE_BOUNDS:[-TIANFU_LIMIT,-TIANFU_LIMIT,TIANFU_LIMIT,TIANFU_LIMIT] as const,
    url:(sliceData?createSliceMap(sliceData):createTianfuMap()).toDataURL(),
  });
  const driving=map && !requestedReview ? createDrivingHud(container,map,()=>phone.showMap(),()=>phone.showGarage(),gear=>{
    if (!wardrobeOpen && !phone.open && player.mounted) interact(`Digit${gear+1}`);
  }) : undefined;
  const closet=playableScene && createWardrobe(container,playableScene.courier,browserStorage,
    ()=>!phone.open,open=>{
      wardrobeOpen=open;
      input.setEnabled(!open);
    });
  const performanceSampler = createPerformanceSampler();
  // Desktop v9 follows the display's refresh. A hard 60 Hz deadline on 90/144 Hz
  // panels alternates intervals and makes even fixed-position poses stutter.
  const framePacer = createFramePacer(playable && !mobile ? Infinity : (slice || playable) && mobile ? 30 : 60);
  let viewYaw=Math.PI-player.facing, tiltTarget=0, tilt=0;
  const controls=playable && bindPlayableControls(container,renderer.domElement,input.setDirection,interact,
    (yaw,vertical)=>{
      if (phone.open || wardrobeOpen) return;
      viewYaw=wrapAngle(viewYaw+yaw);
      tiltTarget=THREE.MathUtils.clamp(tiltTarget+vertical,-1,1);
    });
  const runtimeDiagnostics=query.get('debug')==='runtime' && Boolean(playable);
  const attribution=playable && document.createElement('a');
  if (attribution && playable) {
    attribution.className='world-attribution';
    attribution.href='https://www.openstreetmap.org/copyright';
    attribution.target='_blank';
    attribution.rel='noopener';
    attribution.textContent=playable.map.attribution;
    container.append(attribution);
  }
  const cameraForward = new THREE.Vector3();
  const resizeObserver = new ResizeObserver(resize);
  let previousDeliveryHudTime = 0;
  let lastLocalSaveTime = 0;
  let animationFrame = 0;
  let isDisposed = false;
  let prepareRenderResources = true;
  let travelSpeed = 0;
  let hasRenderedSlice = false;
  let isOnline = false;
  const movementSync = createMovementSync((command) => connection?.send(command));

  const networkCallbacks: Parameters<typeof connectToCity>[0] = {
    onStatus(status) {
      isOnline = status === 'online';
      if (!isOnline) {
        movementSync.reset();
        authoritativePosition = undefined;
        player.mounted = false;
        clearPendingAction();
        clearPendingMount();
        city.syncRemotePlayers([]);
      }
      hud.updateConnection(status, 0);
      refreshVehicleHud();
      refreshPhone();
    },
    onDelivery: applyDeliveryUpdate,
    onVehicle(update) {
      clearPendingMount();
      mountNotice = update.error ? vehicleErrorText(update.error) : '';
      refreshVehicleHud();
    },
    onState(sessionId, state) {
      const ownPlayer = state.players.get(sessionId);
      if (!ownPlayer) {
        return;
      }

      const vehicleChanged = !authoritativePosition || player.mounted !== ownPlayer.mounted
        || player.vehicleUpgraded !== ownPlayer.vehicleUpgraded;
      authoritativePosition ??= { x: 0, z: 0 };
      authoritativePosition.x = ownPlayer.x;
      authoritativePosition.z = ownPlayer.z;

      if (movementSync.receiveSnapshot(player, ownPlayer)) {
        cameraState.targetX = player.position.x;
        cameraState.targetZ = player.position.z;
        cameraState.yaw = Math.PI - player.facing;
        updateFollowCamera(camera, player.position, cameraState.yaw, 0, cameraState);
      }
      if (pendingMount?.mounted === player.mounted) clearPendingMount();
      if (vehicleChanged) {
        mountNotice = '';
        refreshVehicleHud();
        refreshPhone();
      }

      const others: RemotePlayerSnapshot[] = [];
      for (const [id, { x, z, facing, mounted }] of state.players) {
        if (id !== sessionId) {
          others.push({ id, x, z, facing, mounted });
        }
      }
      city.syncRemotePlayers(others);
      hud.updateConnection('online', state.players.size);
    },
  };

  if (local) {
    applyDeliveryUpdate(local.dispatch({ action: 'sync' }, false));
    hud.updateConnection(local.canSave ? 'solo' : 'solo-unsaved', 1);
    refreshVehicleHud();
  } else if (endpoint) {
    hud.updateConnection('connecting', 0);
    void import('../network/city-connection.js').then(({ connectToCity }) => {
      if (isDisposed) return;
      connection = connectToCity(networkCallbacks, endpoint);
      connection.setPhoneOpen(phone.open);
    }).catch(() => {
      if (!isDisposed) hud.updateConnection('offline', 0);
    });
  }

  function applyDeliveryUpdate(update: DeliveryUpdate): void {
    clearPendingAction();
    if (update.vehicleUpgrade) {
      upgradeNotice = update.error ? vehicleErrorText(update.error) : '';
      refreshVehicleHud();
    } else {
      deliveryNotice = update.error ? deliveryErrorText(update.error) : '';
    }
    if (update.profile) {
      deliveryProfile = update.profile;
      const target = deliveryTarget(deliveryProfile.order);
      marker.show(target?.point, target?.action === 'pickup');
    }
    refreshPhone();
  }

  function interactionPosition(): CityMovementInput | undefined {
    return local ? player.position : authoritativePosition;
  }

  function clearPendingAction(): void {
    clearTimeout(pendingAction);
    pendingAction = undefined;
  }

  function clearPendingMount(): void {
    clearTimeout(pendingMount?.timeout);
    pendingMount = undefined;
  }

  function refreshVehicleHud(): void {
    const speed = player.mounted && local ? rideLimit(local.garage)
      : cityMovementSpeed(player.mounted, player.vehicleUpgraded);
    const ride = local ? vehicles[local.garage.selected].name : undefined;
    hud.updateVehicle(Boolean(local) || isOnline, player.mounted, speed,
      mountNotice || (ride ? player.mounted ? `${ride} · 1 / 2 / 3 调速 · V 下车` : `V 骑${ride}` : ''));
  }

  function refreshPhone(): void {
    const vehicle = interactionPosition()
      ? { mounted: player.mounted, upgraded: player.vehicleUpgraded }
      : undefined;
    const nextRoute = local?.nextRoute();
    phone.update(deliveryProfile, Boolean(local) || isOnline, pendingAction !== undefined, deliveryNotice,
      vehicle, garageNotice || upgradeNotice, nextRoute, local?.garage);
  }

  function sendDelivery(command: DeliveryCommand): void {
    if (local) {
      const result=local.dispatch(command, phone.open);
      if (!result.error && (command.action==='accept' || command.action==='pickup')) routeGuide?.select(undefined);
      applyDeliveryUpdate(result);
      updateDeliveryHud();
      return;
    }
    if (!isOnline || !deliveryProfile || pendingAction !== undefined || !connection?.sendDelivery(command)) return;
    const upgrading = command.action === 'upgrade_vehicle';
    if (upgrading) upgradeNotice = '';
    else deliveryNotice = '';
    pendingAction = setTimeout(() => {
      clearPendingAction();
      if (upgrading) upgradeNotice = '升级响应超时，正在重新同步';
      else deliveryNotice = '订单响应超时，正在重新同步';
      refreshPhone();
      connection?.sendDelivery({ action: 'sync' });
    }, 5000);
    refreshPhone();
  }

  function onInteract(event: KeyboardEvent): void {
    if (wardrobeOpen || event.ctrlKey || event.altKey || event.metaKey || event.defaultPrevented) return;
    if (motion && event.code==='Space' && !phone.open) {
      if (event.target instanceof Element && event.target.closest('button, input, select, textarea, [contenteditable="true"]')) return;
      event.preventDefault();
    }
    if (event.repeat) return;
    interact(event.code);
  }

  function interact(code: string): void {
    if (phone.open || wardrobeOpen) return;
    if (code==='KeyG' && local) { phone.showGarage(); return; }
    if (code==='Space') {
      motion?.jump();
      return;
    }
    if (code==='Digit1' || code==='Digit2' || code==='Digit3') {
      if (player.mounted && local) {
        local.selectGear(Number(code.slice(-1))-1 as RideGear);
        refreshVehicleHud();
        refreshPhone();
      }
      return;
    }
    if (motion?.airborne) return;
    if (code === 'KeyV') {
      if (local) {
        player.mounted = !player.mounted;
        local.save();
        refreshVehicleHud();
        refreshPhone();
        return;
      }
      if (!isOnline || !authoritativePosition || pendingMount) return;
      const mounted = !player.mounted;
      if (!connection?.sendVehicle({ mounted })) return;
      mountNotice = '';
      refreshVehicleHud();
      pendingMount = { mounted, timeout: setTimeout(() => {
        clearPendingMount();
        mountNotice = '载具响应超时，请重试';
        refreshVehicleHud();
      }, 5000) };
      return;
    }
    if (code !== 'KeyE') return;
    const order = deliveryProfile?.order;
    const target = deliveryTarget(order);
    const position = interactionPosition();
    if (!order || !target || !position) return;
    if (getDeliveryNavigation(position, cameraForward, target.point).nearby) {
      sendDelivery({ action: target.action, orderId: order.id });
    }
  }

  function onContextRestored(): void {
    prepareRenderResources = true;
  }

  function resetFrameTime(): void {
    framePacer.reset();
  }

  function saveOnPageExit(): void {
    local?.save();
  }

  function onVisibilityChange(): void {
    resetFrameTime();
    if (document.hidden) saveOnPageExit();
  }

  city.setPlayerTransform(player.position, player.facing, player.mounted);
  cameraState.targetX = player.position.x;
  cameraState.targetZ = player.position.z;
  cameraState.targetHeight = soloCity ? groundHeight(player.position.x, player.position.z) : 0;
  cameraState.yaw = Math.PI - player.facing;
  updateFollowCamera(camera, player.position, cameraState.yaw, 0, cameraState, cameraState.targetHeight,
    soloCity ? cameraProfile : undefined);
  window.addEventListener('keydown', onInteract);
  window.addEventListener('blur', resetFrameTime);
  document.addEventListener('visibilitychange', onVisibilityChange);
  window.addEventListener('pagehide', saveOnPageExit);
  renderer.domElement.addEventListener('webglcontextrestored', onContextRestored);
  resizeObserver.observe(container);
  resize();
  animationFrame = requestAnimationFrame(frame);

  function resize(): void {
    const { clientWidth, clientHeight } = container;
    if (clientWidth === 0 || clientHeight === 0) {
      return;
    }

    camera.aspect = clientWidth / clientHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(clientWidth, clientHeight);
  }

  function frame(frameTime: number): void {
    if (isDisposed) {
      return;
    }

    const deltaSeconds = framePacer.nextDelta(frameTime);
    if (deltaSeconds === null) {
      animationFrame = requestAnimationFrame(frame);
      return;
    }

    camera.getWorldDirection(cameraForward);
    cameraForward.y = 0;
    cameraForward.normalize();

    const movement = movementVectorRelativeToCamera(input.movementVector(), cameraForward);
    const simulationDelta = Math.min(deltaSeconds, 0.1);
    const beforeX = player.position.x;
    const beforeZ = player.position.z;
    if (motion) motion.advance(movement,simulationDelta,deliveryTarget(deliveryProfile?.order)?.point,input.walking());
    else updatePlayer(player, movement, simulationDelta, soloCity ? collision?.move ?? moveWithinTianfu : undefined,
      local && player.mounted ? rideLimit(local.garage) : undefined);
    if (connection) movementSync.update(player, movement, simulationDelta);
    city.setPlayerTransform(player.position, player.facing, player.mounted);
    const traveled=Math.hypot(player.position.x-beforeX,player.position.z-beforeZ);
    travelSpeed=simulationDelta>0?traveled/simulationDelta:0;
    soloCity?.animatePlayer(simulationDelta,traveled,player.mounted);
    if (connection) city.updateRemotePlayers(simulationDelta);
    if (playable && playableCamera) {
      // Lower the lens to see roofs without cropping the rider. Keep yaw,
      // navigation and the horizontal collision ray independent of pitch.
      tilt=THREE.MathUtils.damp(tilt,tiltTarget,12,simulationDelta);
      cameraProfile.height=playableCamera.height-tilt*(tilt>0?2.55:5.4);
      cameraProfile.lookHeight=playableCamera.lookHeight+Math.max(0,tilt)*1.94;
    }
    updateFollowCamera(camera,player.position,playable ? viewYaw : Math.PI-player.facing,simulationDelta,cameraState,
      motion?.cameraHeight ?? (soloCity ? groundHeight(player.position.x, player.position.z) : 0), soloCity ? cameraProfile : undefined);
    if (playableScene) {
      renderer.info.reset();
      playableScene.drawShadow(renderer,camera);
    }
    if (prepareRenderResources) {
      city.withVehicleWarmup(() => {
        marker.withWarmup(() => renderer.render(city.scene, camera));
      });
      prepareRenderResources = false;
    } else {
      renderer.render(city.scene, camera);
    }
    if ((slice || playable) && !hasRenderedSlice) {
      performance.mark('chengdu-first-frame');
      loading?.remove();
      hasRenderedSlice = true;
    }

    const performanceStats = performanceSampler.record(
      deltaSeconds * 1000,
      renderer.info.render.calls,
    );
    if (performanceStats) {
      hud.updatePerformance(performanceStats);
      if (playable && performanceStats.fps < (mobile ? 27 : 53)) slowSamples++;
      else slowSamples=0;
      if (slowSamples>=3 && renderRatio>baseRatio*.73) {
        slowSamples=0;
        renderRatio=Math.max(baseRatio*.72,renderRatio*.87);
        renderer.setPixelRatio(renderRatio);
      }
    }
    if (frameTime - previousDeliveryHudTime >= 70) {
      previousDeliveryHudTime = frameTime;
      if (local?.updateDeadline()) applyDeliveryUpdate(local.dispatch({ action: 'sync' }, phone.open));
      updateDeliveryHud();
    }
    if (local && frameTime - lastLocalSaveTime >= 1_000) {
      lastLocalSaveTime = frameTime;
      local.save();
      hud.updateConnection(local.canSave ? 'solo' : 'solo-unsaved', 1);
    }
    animationFrame = requestAnimationFrame(frame);
  }

  function updateDeliveryHud(): void {
    let district=TIANFU_NAME as string;
    if (playable) {
      district=playable.map.districtAt(player.position.x,player.position.z).name;
      if (runtimeDiagnostics) {
        container.dataset.runtime=JSON.stringify({
          position:player.position, facing:player.facing, cameraYaw:cameraState.yaw, cameraTilt:tilt, mounted:player.mounted,
          ground:groundHeight(player.position.x,player.position.z), height:motion?.height, airborne:motion?.airborne,
          verticalSpeed:motion?.verticalSpeed, outfit:playableScene?.courier.outfit, ...playableScene?.diagnostics(),
          speed:motion?.speed, gear:local?.garage.gear,arrows:routeArrows?.count,
        });
      }
    } else if (slice) {
      const { x, z } = player.position;
      district=x >= 151 ? '太古里' : x >= 101 ? '春熙路'
        : x >= 42 ? '蜀都大道' : z <= -40 ? '成都体育中心' : z <= -11 ? '四川科技馆' : TIANFU_NAME;
    }
    if (soloCity) hud.updateDistrict(district);
    const target = deliveryTarget(deliveryProfile?.order);
    const position = interactionPosition();
    const nearby = Boolean(target && position && getDeliveryNavigation(position, cameraForward, target.point).nearby);
    const guide=routeGuide?.update(player.position,target && {...target.point,name:target.name},nearby);
    routeArrows?.update(guide);
    camera.getWorldDirection(cameraForward);
    cameraForward.y=0;
    cameraForward.normalize();
    const guideAngle=guide?.next ? getDeliveryNavigation(player.position,cameraForward,guide.next).angle : undefined;
    if (driving && local) {
      driving.speed(local.garage,player.mounted,motion?.speed ?? travelSpeed);
      driving.route(player.position,player.facing,guide,district,guideAngle,nearby && target
        ? `${mobile?'点交互':'按 E'} ${target.action==='pickup'?'取餐':'送达'}` : undefined);
    }
    const turn=guide?.turn;
    const turnHint=guide?.rerouting ? '正在重新规划路线' : guide?.currentStreet ??
      (turn && turn.meters<=80 ? `${turn.meters} 米后${turn.direction}` : '');
    if (guide?.manual && !nearby && guide.goal) {
      const detail=guide.status==='arrived' ? '已抵达'
        : guide.status==='unavailable' ? '暂无可通行路线' : guide.meters===undefined ? '正在规划' : `约 ${Math.ceil(guide.meters)} 米`;
      hud.updateObjective(`${guide.goal.name} · ${detail}`,guideAngle,deliveryNotice || turnHint);
    } else if (target) {
      const angle = guideAngle ?? getDeliveryNavigation(player.position,cameraForward,target.point).angle;
      const amount = !guide?.manual && guide?.status==='ready' && guide.meters!==undefined ? Math.ceil(guide.meters) :
        Math.ceil(Math.hypot(player.position.x-target.point.x,player.position.z-target.point.z));
      hud.updateObjective(
        nearby
          ? `${playable && mobile ? '点交互' : '按 E'} ${target.action === 'pickup' ? '取餐' : '送达'} · ${target.name}`
          : `${target.name} · ${amount} 米${guide?.status==='unavailable'?'（直线）':''}`,
        nearby || guide?.status==='searching' ? undefined : angle,
        deliveryNotice || (nearby?'':turnHint),
      );
    } else {
      const order = deliveryProfile?.order;
      const objective = order?.status === 'settled' ? `已送达 · +${order.reward} 蓉币`
        : order?.status === 'timeout' ? '订单已超时，打开 RPhone 查看'
        : playable && mobile ? '点 RPhone，开始配送' : '按 M 打开 RPhone，开始配送';
      hud.updateObjective(objective, undefined, deliveryNotice);
    }
    phone.updateLocation(player.position, nearby,player.facing,guide);
  }

  return {
    dispose() {
      isDisposed = true;
      cancelAnimationFrame(animationFrame);
      resizeObserver.disconnect();
      window.removeEventListener('keydown', onInteract);
      window.removeEventListener('blur', resetFrameTime);
      clearPendingAction();
      clearPendingMount();
      document.removeEventListener('visibilitychange', onVisibilityChange);
      window.removeEventListener('pagehide', saveOnPageExit);
      saveOnPageExit();
      connection?.dispose();
      routing?.dispose();
      closet?.dispose();
      input.dispose();
      controls?.();
      if (attribution) attribution.remove();
      phone.dispose();
      driving?.dispose();
      routeArrows?.dispose();
      hud.dispose();
      marker.dispose();
      city.dispose();
      renderer.domElement.removeEventListener('webglcontextrestored', onContextRestored);
      renderer.dispose();
      renderer.domElement.remove();
    },
  };
}

function showAssetFailure(container: HTMLElement, error: unknown) {
  console.error(error);
  const status = container.querySelector('.asset-error') ?? document.createElement('p');
  status.className = 'asset-error';
  status.setAttribute('role', 'alert');
  status.textContent = error instanceof Error ? error.message : String(error);
  container.append(status);
}
