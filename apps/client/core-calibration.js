import config from '../../docs/maps/chengdu-core-calibration.json';
import drawing from '../../docs/maps/chengdu-core-calibration.svg?raw';

const root = new DOMParser().parseFromString(drawing, 'image/svg+xml').documentElement;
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
  `${config.roads.length} 条道路 · ${config.junctions.length} 个候选路口 · ${config.buildingFootprints.length} 个建筑轮廓 · 北 −Z / 东 +X`;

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
const fullView = svg.getAttribute('viewBox');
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
