(() => {
  const data = window.mapV8;
  if (!data) return;
  const panels = document.querySelector('#panels');
  const select = document.querySelector('#view');
  const layers = document.querySelector('#layers');
  const samples = document.querySelector('#samples');
  const buttons = [...document.querySelectorAll('[data-mode]')];
  const enabled = new Set(Object.keys(data.layers));
  let mode = 'compare';
  for (const region of data.views) {
    select.add(new Option(region.title, region.id));
  }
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
      ? ['v8.svg'] : active.map((key) => `overlay-${key}.svg`))]);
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
    const selected = data.summary.samples.filter((sample) => view.id === 'overview' || sample.view === view.id);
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
  for (const button of buttons) {
    button.addEventListener('click', () => {
      mode = button.dataset.mode;
      for (const item of buttons) item.setAttribute('aria-pressed', String(item === button));
      render();
    });
  }
  render();
})();
