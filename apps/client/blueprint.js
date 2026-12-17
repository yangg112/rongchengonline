import config from '../../docs/maps/chengdu-world-blueprint.json';

const canvas = document.querySelector('#blueprint');
const context = canvas.getContext('2d');
const layers = { streets: false, buildingRows: false };
const font = '"Microsoft YaHei", "Noto Sans SC", sans-serif';
const colors = {
  axis: '#233b55', road: '#718399', river: '#3587bd', area: '#7994ae',
  minor: '#c0cad6', building: '#cdd3da', node: '#294765',
};

const nodeGroups = {
  core: '核心片区', north: '北侧', south: '南侧与西南',
  river: '东南水岸', northeast: '东北远景',
};
const numberedNodes = config.nodes.map((node, index) => ({ ...node, number: index + 1 }));
const selectedButtons = new Map();
let selectedNode;

const configLink = document.querySelector('#config-link');
configLink.href = URL.createObjectURL(new Blob(
  [JSON.stringify(config, null, 2) + '\n'], { type: 'application/json' },
));

for (const [area, title] of Object.entries(nodeGroups)) {
  const group = document.createElement('section');
  group.className = 'group';
  const heading = document.createElement('h3');
  heading.textContent = title;
  group.append(heading);
  for (const node of numberedNodes.filter((item) => item.area === area)) {
    const button = document.createElement('button');
    button.className = 'node-label';
    button.type = 'button';
    button.setAttribute('aria-pressed', 'false');
    const badge = document.createElement('span');
    badge.className = 'index' + (area === 'river' ? ' river' : '');
    badge.textContent = String(node.number);
    badge.setAttribute('aria-hidden', 'true');
    button.append(badge, node.name);
    button.addEventListener('click', () => {
      selectedNode = selectedNode === node.id ? undefined : node.id;
      for (const [id, item] of selectedButtons) {
        item.setAttribute('aria-pressed', String(selectedNode === id));
      }
      render();
    });
    group.append(button);
    selectedButtons.set(node.id, button);
  }
  document.querySelector('#node-index').append(group);
}

for (const checkbox of document.querySelectorAll('[data-detail]')) {
  checkbox.checked = false;
  checkbox.addEventListener('change', () => {
    layers[checkbox.dataset.detail] = checkbox.checked;
    render();
  });
}

function drawLine(points, color, lineWidth, cap = 'round') {
  if (points.length < 2) return;
  context.beginPath();
  context.moveTo(points[0][0], points[0][1]);
  for (const [x, y] of points.slice(1)) context.lineTo(x, y);
  context.strokeStyle = color;
  context.lineWidth = lineWidth;
  context.lineCap = cap;
  context.lineJoin = 'round';
  context.stroke();
}

function dot(x, y, radius, color, border) {
  context.beginPath();
  context.arc(x, y, radius, 0, 2 * Math.PI);
  context.fillStyle = color;
  context.fill();
  if (border) {
    context.strokeStyle = border;
    context.lineWidth = 1.3;
    context.stroke();
  }
}

function overlaps(a, b, gap = 0) {
  return a.x < b.x + b.width + gap && a.x + a.width + gap > b.x
    && a.y < b.y + b.height + gap && a.y + a.height + gap > b.y;
}

function render() {
  if (!context) return;
  const { width, height } = canvas.getBoundingClientRect();
  if (width < 1 || height < 1) return;
  const ratio = Math.min(2, window.devicePixelRatio || 1);
  canvas.width = Math.round(width * ratio);
  canvas.height = Math.round(height * ratio);
  context.setTransform(ratio, 0, 0, ratio, 0, 0);
  context.fillStyle = '#fff';
  context.fillRect(0, 0, width, height);

  const compact = width < 550;
  const padding = compact ? 18 : 30;
  const spanX = config.bounds.x[1] - config.bounds.x[0];
  const spanZ = config.bounds.z[1] - config.bounds.z[0];
  const scale = Math.min((width - padding * 2) / spanX, (height - padding * 2) / spanZ);
  if (scale <= 0) return;
  const project = ([x, z]) => [width / 2 + x * scale, height / 2 + z * scale];
  const surfaceLine = (points, color, lineWidth) => drawLine(points.map(project), color, lineWidth);
  const gridTop = (height - spanZ * scale) / 2;
  const gridLeft = (width - spanX * scale) / 2;
  const [gridRight, gridBottom] = [width - gridLeft, height - gridTop];

  context.fillStyle = '#fcfdff';
  context.fillRect(gridLeft, gridTop, gridRight - gridLeft, gridBottom - gridTop);
  const gridStep = compact ? 100 : 50;
  for (let x = Math.ceil(config.bounds.x[0] / gridStep) * gridStep; x <= config.bounds.x[1]; x += gridStep) {
    if (x === 0) continue;
    const [screenX] = project([x, 0]);
    drawLine([[screenX, gridTop], [screenX, gridBottom]], '#eaf0f6', 1, 'butt');
  }
  for (let z = Math.ceil(config.bounds.z[0] / gridStep) * gridStep; z <= config.bounds.z[1]; z += gridStep) {
    if (z === 0) continue;
    const [, screenY] = project([0, z]);
    drawLine([[gridLeft, screenY], [gridRight, screenY]], '#eaf0f6', 1, 'butt');
  }
  context.strokeStyle = '#e3eaf2';
  context.lineWidth = 1;
  context.strokeRect(gridLeft, gridTop, gridRight - gridLeft, gridBottom - gridTop);

  for (const district of config.districts) {
    const [left, top, right, bottom] = district.bounds;
    const [x, y] = project([left, top]);
    const w = (right - left) * scale;
    const h = (bottom - top) * scale;
    context.fillStyle = district.id === 'tianfu' ? '#e5edf7' : '#f2f7fc';
    context.strokeStyle = district.id === 'tianfu' ? colors.axis : colors.area;
    context.lineWidth = district.id === 'tianfu' ? 1.5 : 1;
    context.fillRect(x, y, w, h);
    context.strokeRect(x, y, w, h);
  }

  if (layers.buildingRows) {
    context.fillStyle = colors.building;
    for (const { start, size, step, count } of config.details.buildingRows) {
      for (let index = 0; index < count; index++) {
        const [x, y] = project([start[0] + index * step[0], start[1] + index * step[1]]);
        context.fillRect(x, y, size[0] * scale, size[1] * scale);
      }
    }
  }
  if (layers.streets) {
    for (const trace of config.details.streets) surfaceLine(trace, colors.minor, 1.6);
  }

  const roadWeight = (road) => Math.max(2, road.width * scale * 0.55);
  for (const isAxis of [false, true]) {
    const roads = config.roads.filter((road) => Boolean(road.axis) === isAxis);
    for (const road of roads) surfaceLine(road.points, '#fff', roadWeight(road) + 2);
    for (const road of roads) surfaceLine(road.points, isAxis ? colors.axis : colors.road, roadWeight(road));
  }
  const riverWeight = Math.max(3.1, 5.4 * scale);
  // Follow the two tributaries as a single Y-shaped stroke at the confluence.
  for (const river of config.rivers) surfaceLine(river.points, '#fff', riverWeight + 2.1);
  for (const river of config.rivers) surfaceLine(river.points, colors.river, riverWeight);

  const compassX = gridLeft + 20;
  const compassY = gridTop + 25;
  context.fillStyle = colors.axis;
  context.font = '700 11px ' + font;
  context.textAlign = 'center';
  context.textBaseline = 'middle';
  context.fillText('北', compassX, compassY - 13);
  context.beginPath();
  context.moveTo(compassX, compassY - 4);
  context.lineTo(compassX - 4.5, compassY + 9);
  context.lineTo(compassX + 4.5, compassY + 9);
  context.closePath();
  context.fill();

  const placed = [{ x: compassX - 12, y: compassY - 20, width: 24, height: 32 }];
  const screenNodes = numberedNodes.map((node) => ({ ...node, screen: project(node.point) }));
  const reservedDots = screenNodes.map(({ screen: [x, y] }) =>
    ({ x: x - 5, y: y - 5, width: 10, height: 10 }));

  function placeLabel(text, anchor, tint, { node = false, selected = false, preferBelow = false } = {}) {
    const [x, y] = anchor;
    const labelHeight = node ? 17 : 21;
    const size = node ? 10 : compact ? 10 : 12;
    context.font = (node ? '700 ' : '600 ') + size + 'px ' + font;
    const labelWidth = node ? 19 : Math.ceil(context.measureText(text).width) + 14;
    const directions = preferBelow
      ? [[0, 1], [1, 1], [-1, 1], [1, 0], [-1, 0], [0, -1], [1, -1], [-1, -1]]
      : [[0, -1], [1, -1], [1, 0], [-1, -1], [0, 1], [-1, 0], [1, 1], [-1, 1]];
    for (const gap of (node ? [7, 13, 20, 29, 40, 56, 70] : [9, 15, 23, 35, 49, 65, 82])) {
      for (const [dx, dy] of directions) {
        const box = {
          x: x + dx * (gap + labelWidth / 2) - labelWidth / 2,
          y: y + dy * (gap + labelHeight / 2) - labelHeight / 2,
          width: labelWidth, height: labelHeight,
        };
        if (box.x < 4 || box.y < 4 || box.x + box.width > width - 4 || box.y + box.height > height - 4) continue;
        if (placed.some((other) => overlaps(box, other, 4)) || reservedDots.some((other) => overlaps(box, other, 1))) continue;
        placed.push(box);
        const edgeX = Math.max(box.x, Math.min(x, box.x + box.width));
        const edgeY = Math.max(box.y, Math.min(y, box.y + box.height));
        drawLine([[x, y], [edgeX, edgeY]], tint, selected ? 1.25 : .7);
        context.beginPath();
        context.roundRect(box.x, box.y, box.width, box.height, node ? 3 : 4);
        context.fillStyle = selected ? '#e3f1fd' : '#fff';
        context.fill();
        context.strokeStyle = selected ? tint : node ? '#a7bacc' : '#dbe4ed';
        context.lineWidth = 1;
        context.stroke();
        context.fillStyle = tint;
        context.textAlign = 'center';
        context.textBaseline = 'middle';
        context.fillText(text, box.x + box.width / 2, box.y + box.height / 2);
        return true;
      }
    }
    return false;
  }

  const labelResults = [];
  for (const river of config.rivers) {
    labelResults.push(placeLabel(river.name, project(river.label), '#216e9e'));
  }
  for (const road of config.roads) {
    const name = compact && road.axis ? (road.axis === 'x=0' ? '人民路轴' : '蜀都大道') : road.name;
    labelResults.push(placeLabel(name, project(road.label), road.axis ? colors.axis : '#405775', { preferBelow: road.id === 'shudu-axis' }));
  }
  for (const node of screenNodes) {
    const tint = node.area === 'river' ? '#195b89' : colors.node;
    const selected = node.id === selectedNode;
    const isOrigin = node.id === 'tianfu';
    labelResults.push(placeLabel(String(node.number), node.screen, tint, { node: true, selected, preferBelow: isOrigin }));
    const [x, y] = node.screen;
    if (selected) dot(x, y, 8, '#d8eafa', '#7aabc9');
    dot(x, y, isOrigin ? 5 : 3.1, tint, '#fff');
  }

  canvas.dataset.labelsDrawn = String(labelResults.filter(Boolean).length);
  canvas.dataset.activeLayers = Object.keys(layers).filter((id) => layers[id]).join(',');
}

new ResizeObserver(render).observe(canvas);
render();
