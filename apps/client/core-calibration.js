import config from '../../data/processed/chengdu-core-calibration.json';
import drawing from '../../docs/maps/chengdu-core-calibration.svg?raw';

const root = new DOMParser().parseFromString(drawing, 'image/svg+xml').documentElement;
const fullView = root.getAttribute('viewBox');
const svg = document.importNode(root, true);
const map = document.querySelector('#map');
map.prepend(svg);
svg.setAttribute('aria-describedby', 'map-caption');

function addDownload(selector, text, type) {
  document.querySelector(selector).href = URL.createObjectURL(new Blob([text], { type }));
}

addDownload('#download-json', JSON.stringify(config, null, 2) + '\n', 'application/json');
addDownload('#download-svg', drawing, 'image/svg+xml');
document.querySelector('#map-caption').textContent =
  `${config.roads.length} 条道路 · ${config.junctions.length} 个候选路口 · ${config.blocks.length} 个街坊 · ${config.buildingFootprints.length} 个建筑轮廓 · 北 −Z / 东 +X`;

const downloadPng = document.querySelector('#download-png');
const exportStatus = document.querySelector('#export-status');
downloadPng.addEventListener('click', async () => {
  downloadPng.disabled = true;
  exportStatus.textContent = '';
  try {
    const [,, fullWidth, fullHeight] = fullView.split(/\s+/).map(Number);
    const canvas = document.createElement('canvas');
    canvas.width = 1800;
    canvas.height = Math.round(canvas.width * fullHeight / fullWidth);
    const exportSvg = root.cloneNode(true);
    exportSvg.setAttribute('width', canvas.width);
    exportSvg.setAttribute('height', canvas.height);
    const source = new XMLSerializer().serializeToString(exportSvg);
    const svgUrl = URL.createObjectURL(new Blob([source], { type: 'image/svg+xml' }));
    try {
      const image = new Image();
      image.src = svgUrl;
      await image.decode();
      canvas.getContext('2d').drawImage(image, 0, 0);
    } finally {
      URL.revokeObjectURL(svgUrl);
    }
    const png = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'));
    if (!png) throw new Error('PNG export failed');
    const url = URL.createObjectURL(png);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'chengdu-core-calibration.png';
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  } catch {
    exportStatus.textContent = 'PNG 导出失败，请重试。';
  } finally {
    downloadPng.disabled = false;
  }
});

for (const toggle of document.querySelectorAll('[data-layer]')) {
  const features = svg.querySelectorAll(toggle.dataset.layer);
  const sync = () => {
    for (const feature of features) feature.style.display = toggle.checked ? '' : 'none';
  };
  toggle.addEventListener('change', sync);
  sync();
}

const landmarkIndex = document.querySelector('#landmark-index');
const selection = document.querySelector('#selection');
const resetMap = document.querySelector('#reset-map');
const { minX, minZ, maxX, maxZ } = config.bounds;
const zoomWidth = (maxX - minX) / 3;
const zoomHeight = (maxZ - minZ) / 3;
const highlight = document.createElementNS(svg.namespaceURI, 'circle');
highlight.setAttribute('r', '4');
highlight.setAttribute('fill', 'none');
highlight.setAttribute('stroke', '#c65b41');
highlight.setAttribute('stroke-width', '.7');
highlight.setAttribute('visibility', 'hidden');
svg.append(highlight);

function clearFocus() {
  landmarkIndex.querySelector('[aria-pressed="true"]')?.setAttribute('aria-pressed', 'false');
  highlight.setAttribute('visibility', 'hidden');
  svg.setAttribute('viewBox', fullView);
  selection.textContent = '';
  resetMap.disabled = true;
}

resetMap.addEventListener('click', clearFocus);

for (const landmark of config.landmarks) {
  const button = document.createElement('button');
  button.type = 'button';
  button.textContent = landmark.name;
  button.setAttribute('aria-pressed', 'false');
  landmarkIndex.append(button);
  button.addEventListener('click', () => {
    const selected = button.getAttribute('aria-pressed') === 'true';
    clearFocus();
    if (selected) return;

    const [x, z] = landmark.position;
    const left = Math.max(minX, Math.min(x - zoomWidth / 2, maxX - zoomWidth));
    const top = Math.max(minZ, Math.min(z - zoomHeight / 2, maxZ - zoomHeight));
    svg.setAttribute('viewBox', `${left} ${top} ${zoomWidth} ${zoomHeight}`);
    button.setAttribute('aria-pressed', 'true');
    highlight.setAttribute('visibility', 'visible');
    highlight.setAttribute('cx', x);
    highlight.setAttribute('cy', z);
    selection.textContent = landmark.name;
    resetMap.disabled = false;
  });
}
