(() => {
  const data = window.mapV8;
  if (!data) return;
  const panels = document.querySelector('#panels');
  const select = document.querySelector('#view');
  const layers = document.querySelector('#layers');
  const samples = document.querySelector('#samples');
  const buttons = [...document.querySelectorAll('[data-mode]')];
  const enabled = new Set(Object.keys(data.layers));
  const observations = document.querySelector('#observations');
  let mode = 'compare';
  for (const region of data.views) {
    select.add(new Option(region.title, region.id));
  }
  const requestedView = window.location.hash.slice(1);
  if (data.views.some((region) => region.id === requestedView)) select.value = requestedView;
  for (const [key, name] of Object.entries(data.layers)) {
    const label = document.createElement('label');
    const input = document.createElement('input');
    input.type = 'checkbox';
    input.checked = true;
    input.addEventListener('change', () => {
      if (input.checked) enabled.add(key);
      else enabled.delete(key);
      render();
    });
    label.append(input, name);
    layers.append(label);
  }
  for (const landmark of data.landmarks) {
    const entry = document.createElement('li');
    entry.textContent = landmark.name;
    document.querySelector('#landmarks').append(entry);
  }
  const { roads, buildings, blocks, parks } = data.counts;
  document.querySelector('#statistics').textContent =
    `${roads.toLocaleString()} 道路要素 · ${buildings.toLocaleString()} 建筑轮廓 · ${blocks.toLocaleString()} 街坊 · ${parks.toLocaleString()} 公园与绿地`;

  function renderStatistics(audit) {
    const output = document.querySelector('#overlap-tables');
    if (!audit) {
      observations.disabled = true;
      output.textContent = '本地抽样结果尚未生成，可查看已提交的统计 JSON。';
      return;
    }
    const layerNames = { roads: '道路中心线', rivers: '水系中心线', blocks: '街坊围合边', buildings: '建筑轮廓' };
    for (const [source, label] of [['geotiff', 'GeoTIFF 分区抽样'], ['osm', 'OSM 源数据一致性']]) {
      const heading = document.createElement('h3');
      heading.textContent = label;
      const scroll = document.createElement('div');
      scroll.className = 'table-scroll';
      scroll.tabIndex = 0;
      scroll.setAttribute('role', 'region');
      scroll.setAttribute('aria-label', label);
      const table = document.createElement('table');
      const headers = table.createTHead().insertRow();
      for (const title of ['范围', '图层', '样本', '平均', 'P90', 'P95', '阈值', '超阈值', '阈值内']) {
        const th = document.createElement('th');
        th.scope = 'col';
        th.textContent = title;
        headers.append(th);
      }
      const body = table.createTBody();
      for (const [scope, scopeName] of [['core', '核心区'], ['full', '全图']]) {
        for (const [layer, name] of Object.entries(layerNames)) {
          const stats = audit[source][scope][layer];
          const row = body.insertRow();
          const values = [scopeName, name, stats.samples.toLocaleString(), stats.meanPx.toFixed(2),
            stats.p90Px.toFixed(2), stats.p95Px.toFixed(2), stats.thresholdPx,
            `${stats.abovePct.toFixed(1)}%`, `${stats.withinPct.toFixed(1)}%`];
          for (const value of values) row.insertCell().textContent = value;
        }
      }
      scroll.append(table);
      output.append(heading, scroll);
    }
    const coverage = audit.riverCoverage.full;
    const summary = document.createElement('p');
    summary.textContent = `全图水系样本中，${coverage.outsideScreeningDistance} 个距已导出主河中心线超过 ${coverage.screeningDistancePx} px，其中 ${coverage.waterSurfaceCoversOutsidePoints} 个仍落在已导出的水面内。`;
    output.append(summary);
  }

  function makePanel(view, name, sources) {
    const figure = document.createElement('figure');
    const label = document.createElement('figcaption');
    label.textContent = name;
    const map = document.createElement('div');
    map.className = 'map';
    map.style.aspectRatio = `${view.width} / ${view.height}`;
    map.setAttribute('role', 'img');
    map.setAttribute('aria-label', `${view.title}，${name}`);
    for (const suffix of sources) {
      const image = document.createElement('img');
      image.alt = '';
      image.src = `private/v8/${view.id}-${suffix}`;
      map.append(image);
    }
    figure.append(label, map);
    return figure;
  }

  function render() {
    const view = data.views.find((region) => region.id === select.value);
    const active = Object.keys(data.layers).filter((key) => enabled.has(key));
    const base = 'reference.jpg';
    const all = active.length === Object.keys(data.layers).length;
    const overlay = () => makePanel(view, '底图与 v8 矢量', [base, ...(all
      ? ['v8.svg'] : active.map((key) => `overlay-${key}.svg`)),
      ...(observations.checked ? ['observations.png'] : [])]);
    const vector = () => makePanel(view, 'v8 纯矢量', all
      ? ['vector.svg'] : active.map((key) => `vector-${key}.svg`));
    const choices = {
      compare: () => [overlay(), vector()],
      before: () => [makePanel(view, '底图与 v7 矢量', [base, 'v7.svg']), overlay()],
      source: () => [makePanel(view, '原始底图', [base])],
      vector: () => [vector()],
    };
    panels.replaceChildren(...choices[mode]());
    samples.replaceChildren();
    const selected = data.summary.samples.filter((sample) => view.samples.includes(sample.id));
    if (!selected.length) {
      const cell = samples.insertRow().insertCell();
      cell.colSpan = 4;
      cell.textContent = '此视口保留目视叠图，暂无定量样点。';
    }
    for (const sample of selected) {
      const row = samples.insertRow();
      for (const value of [`${sample.id} · ${sample.name}`, sample.beforePx?.toFixed(1) ?? '—',
        sample.afterPx.toFixed(1), sample.note]) {
        row.insertCell().textContent = value;
      }
    }
  }

  select.addEventListener('change', render);
  observations.addEventListener('change', render);
  for (const button of buttons) {
    button.addEventListener('click', () => {
      mode = button.dataset.mode;
      for (const item of buttons) item.setAttribute('aria-pressed', String(item === button));
      render();
    });
  }
  render();
  renderStatistics(window.mapV8Overlap);
})();
