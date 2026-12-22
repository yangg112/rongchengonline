import type { PerformanceStats } from '../renderer/performance-stats.js';
import type { CityConnectionStatus } from '../network/city-connection.js';

export interface GameHud {
  updateDistrict(name: string): void;
  updateObjective(text: string, angle?: number, notice?: string): void;
  updatePerformance(stats: PerformanceStats): void;
  updateConnection(status: CityConnectionStatus | 'solo' | 'solo-unsaved', players: number): void;
  updateVehicle(online: boolean, mounted: boolean, speed: number, notice?: string): void;
  dispose(): void;
}

export function createHud(container: HTMLElement, districtName = '春熙路街区', playable = false, showPerformance = !playable): GameHud {
  const hud = document.createElement('div');
  hud.className = 'game-hud';
  hud.setAttribute('aria-label', '游戏信息');

  const objective = document.createElement('section');
  objective.className = 'objective-chip';
  objective.setAttribute('aria-label', '当前目标');

  const neighborhood = document.createElement('p');
  neighborhood.className = 'objective-neighborhood';
  neighborhood.textContent = `成都 · ${districtName}`;

  const destination = document.createElement('p');
  destination.className = 'objective-destination';
  const arrow = document.createElement('span');
  arrow.className = 'objective-arrow';
  arrow.textContent = '↑';
  arrow.hidden = true;
  arrow.setAttribute('aria-hidden', 'true');
  const guidance = document.createElement('span');
  destination.append(arrow, guidance);
  const notice = document.createElement('p');
  notice.className = 'objective-notice';
  notice.setAttribute('role', 'status');

  objective.append(neighborhood, destination, notice);

  const connection = document.createElement('p');
  connection.className = 'connection-status';
  connection.setAttribute('role', 'status');
  objective.append(connection);

  const performance = document.createElement('output');
  performance.className = 'performance-stats';
  // Keep this node for automation sampling, but show the minimap in play.
  performance.hidden = !showPerformance;
  performance.setAttribute('aria-label', '性能统计');
  performance.setAttribute('aria-live', 'off');
  performance.textContent = 'FPS -- · -- ms · -- calls';

  const controls = document.createElement('p');
  controls.className = 'controls-hint';
  controls.setAttribute('aria-label', '移动控制');
  controls.textContent = playable ? 'W A S D 移动 · Shift 慢走 · 空格跳跃 · 拖动转视角' : 'W A S D  或  方向键移动';
  const vehicle = document.createElement('span');
  vehicle.className = 'vehicle-hint';
  vehicle.hidden = true;
  controls.append(vehicle);

  hud.append(objective, performance, controls);
  container.append(hud);

  return {
    updateDistrict(name) {
      const label = `成都 · ${name}`;
      if (neighborhood.textContent !== label) neighborhood.textContent = label;
    },
    updateObjective(label, angle, nextNotice = '') {
      if (guidance.textContent !== label) guidance.textContent = label;
      if (notice.textContent !== nextNotice) notice.textContent = nextNotice;
      const hidden = angle === undefined;
      if (arrow.hidden !== hidden) arrow.hidden = hidden;
      if (angle !== undefined) {
        const rotation = `rotate(${Math.round(angle * 180 / Math.PI)}deg)`;
        if (arrow.style.transform !== rotation) arrow.style.transform = rotation;
      }
    },
    updateConnection(status, players) {
      const label = status === 'online'
        ? `在线 ${players} 人`
        : status === 'solo' ? '单人试玩 · 本机存档'
        : status === 'solo-unsaved' ? '单人试玩 · 存档不可用'
        : status === 'connecting' ? '正在连接街区' : '街区联机已断开';
      if (connection.textContent !== label) {
        connection.textContent = label;
      }
    },
    updatePerformance(stats) {
      performance.textContent = `FPS ${stats.fps} · ${stats.frameTimeMs.toFixed(1)} ms · ${stats.drawCalls} calls`;
    },
    updateVehicle(online, mounted, speed, notice) {
      const label = notice || (mounted ? `骑行 ${speed} 米/秒 · V 下车` : 'V 上车');
      if (vehicle.textContent !== label) vehicle.textContent = label;
      vehicle.hidden = !online;
    },
    dispose() {
      hud.remove();
    },
  };
}
