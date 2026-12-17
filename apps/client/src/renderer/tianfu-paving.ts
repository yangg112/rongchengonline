import { TIANFU_BASIN, TIANFU_PLAZA, TIANFU_RINGS } from '../simulation/tianfu-layout.ts';

// Paints in X/Z coordinates, for both the scene texture and the phone map.
export function drawTianfuPaving(context: CanvasRenderingContext2D, light: string, dark: string) {
  const { x, z, width, depth } = TIANFU_BASIN;
  context.save();
  context.translate(x, z);
  context.scale(width / 2, depth / 2);
  context.fillStyle = light;
  context.beginPath();
  context.arc(0, 0, 1, 0, Math.PI * 2);
  context.fill();
  context.fillStyle = dark;
  context.beginPath();
  context.arc(0.5, 0, 0.5, Math.PI, Math.PI * 2);
  context.arc(0, 0, 1, 0, Math.PI);
  context.arc(-0.5, 0, 0.5, Math.PI, 0, true);
  context.closePath();
  context.fill();
  context.restore();

  const west = TIANFU_RINGS[0];
  context.fillStyle = dark;
  context.beginPath();
  context.arc(west.x, west.z, west.radius + 1.28, 0, Math.PI * 2);
  context.fill();
}

export function createTianfuPavingCanvas() {
  if (typeof document === 'undefined') return undefined;
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 1024;
  const context = canvas.getContext('2d');
  if (!context) return undefined;
  const { x, z, width, depth } = TIANFU_PLAZA;
  context.setTransform(canvas.width / width, 0, 0, canvas.height / depth,
    canvas.width * (0.5 - x / width), canvas.height * (0.5 - z / depth));
  context.fillStyle = '#d6d5c9';
  context.fillRect(x - width / 2, z - depth / 2, width, depth);
  drawTianfuPaving(context, '#e0dac8', '#85918f');

  context.strokeStyle = 'rgba(79, 91, 90, 0.19)';
  context.lineWidth = 0.025;
  context.beginPath();
  for (let offset = 0; offset <= width; offset += 1.5) {
    const column = x - width / 2 + offset;
    context.moveTo(column, z - depth / 2);
    context.lineTo(column, z + depth / 2);
  }
  for (let offset = 0; offset <= depth; offset += 1.5) {
    const row = z - depth / 2 + offset;
    context.moveTo(x - width / 2, row);
    context.lineTo(x + width / 2, row);
  }
  context.stroke();
  return canvas;
}
