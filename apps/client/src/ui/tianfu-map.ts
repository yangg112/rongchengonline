import {
  TIANFU_BUILDINGS, TIANFU_FORECOURT, TIANFU_GARDENS, TIANFU_LIMIT, TIANFU_PLAZA,
  TIANFU_RINGS, TIANFU_ROADS, TIANFU_ROAD_BRANCHES,
} from '../simulation/tianfu-layout.ts';
import { drawTianfuPaving } from '../renderer/tianfu-paving.ts';

export function createTianfuMap(): HTMLCanvasElement {
  const canvas = document.createElement('canvas');
  canvas.className = 'phone-map-drawing';
  canvas.width = canvas.height = 400;
  canvas.setAttribute('aria-hidden', 'true');
  const context = canvas.getContext('2d');
  if (!context) return canvas;

  const mapScale = canvas.width / (TIANFU_LIMIT * 2);
  const center = canvas.width / 2;
  context.fillStyle = '#d9e1cd';
  context.fillRect(0, 0, canvas.width, canvas.height);
  context.setTransform(mapScale, 0, 0, mapScale, center, center);

  type Rect = { x: number; z: number; width: number; depth: number };
  function rect({ x, z, width, depth }: Rect, color: string) {
    context!.fillStyle = color;
    context!.fillRect(x - width / 2, z - depth / 2, width, depth);
  }
  for (const road of TIANFU_ROADS) rect(road, '#a8b3ad');
  context.strokeStyle = '#a8b3ad';
  context.lineJoin = 'round';
  for (const branch of TIANFU_ROAD_BRANCHES) {
    context.lineWidth = branch.width;
    context.beginPath();
    for (const [index, point] of branch.points.entries()) {
      if (index === 0) context.moveTo(point.x, point.z);
      else context.lineTo(point.x, point.z);
    }
    context.stroke();
  }
  for (const building of TIANFU_BUILDINGS) rect(building, '#9fa698');
  rect(TIANFU_FORECOURT, '#c6c4b0');
  rect(TIANFU_PLAZA, '#e7e0cb');

  drawTianfuPaving(context, '#eee6cf', '#a2aca3');
  for (const garden of TIANFU_GARDENS) rect(garden, '#94ad78');
  for (const [index, ring] of TIANFU_RINGS.entries()) {
    context.fillStyle = index === 0 ? '#7c9c9e' : '#557e89';
    context.strokeStyle = '#f2e4bf';
    context.lineWidth = 0.55;
    context.beginPath();
    context.arc(ring.x, ring.z, ring.radius, 0, Math.PI * 2);
    context.fill();
    context.stroke();
    context.fillStyle = '#dfb15a';
    context.beginPath();
    context.arc(ring.x, ring.z, ring.radius * 0.26, 0, Math.PI * 2);
    context.fill();
  }
  return canvas;
}
