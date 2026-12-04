// Application wiring: state, controls, panel rendering and view switching.

import { api } from './api.js';
import { METRICS, scoreColor } from './palette.js';
import { createPlan2D } from './plan2d.js';

const state = {
  villa: null,
  seasons: [],
  season: 'winter',
  comfort: null,
  simulated: null,
  results: new Map(),
  metric: 'comfort',
  explode: 0,
  selected: null,
  isolated: false,
  labels: true,
  view: '3d',
  overrides: {},
  webglError: null,
  error: null,
  ready: false,
};

let view = null;
let simulateTimer = null;

const $ = (id) => document.getElementById(id);

function toMap(payload) {
  const map = new Map();
  ((payload && payload.rooms) || []).forEach((room) => map.set(room.room_id, room));
  return map;
}

function activeResults() {
  return state.simulated ? toMap(state.simulated) : state.results;
}

function seasonById(id) {
  return state.seasons.find((season) => season.id === id) || null;
}

function roomById(id) {
  return (state.villa && state.villa.rooms.find((room) => room.id === id)) || null;
}

function roomName(id) {
  const room = roomById(id);
  return room ? room.name : id;
}

function floorName(floorId) {
  const floor = state.villa && state.villa.floors.find((f) => f.id === floorId);
  return floor ? floor.name : '';
}

function banner(message) {
  const node = $('banner');
  if (!message) {
    node.hidden = true;
    node.textContent = '';
    return;
  }
  node.hidden = false;
  node.textContent = message;
}

// --- data -----------------------------------------------------------------

async function loadComfort() {
  state.comfort = await api.comfort(state.season);
  state.results = toMap(state.comfort);
  state.simulated = null;
  if (Object.keys(state.overrides).length > 0) {
    state.simulated = await api.simulate(state.season, state.overrides);
  }
}

function viewState() {
  return {
    season: state.season,
    metric: state.metric,
    explode: state.explode,
    selected: state.selected,
    isolated: state.isolated,
    labels: state.labels,
    results: activeResults(),
  };
}

function refresh() {
  if (view) view.update(viewState());
  renderSeasonInfo();
  renderSummary();
  renderPanel();
  syncControls();
}

// --- views ----------------------------------------------------------------

async function initView() {
  if (view) {
    view.dispose();
    view = null;
  }
  const root = $('view-root');
  root.innerHTML = '';
  $('labels').innerHTML = '';
  $('labels').style.display = state.view === '3d' ? '' : 'none';

  if (state.view === '3d') {
    try {
      const { createScene3D } = await import('./scene3d.js');
      view = await createScene3D({
        container: root,
        labelLayer: $('labels'),
        villa: state.villa,
        onSelect: selectRoom,
      });
      banner('');
      $('view-note').textContent = '3D：拖拽旋转，滚轮缩放，点击房间选中。';
      view.update(viewState());
      return;
    } catch (error) {
      state.webglError = error.message || String(error);
      state.view = '2d';
      $('labels').style.display = 'none';
      banner(`WebGL 不可用（${state.webglError}），已自动切换到 2D 平面拆解图。`);
    }
  }

  view = createPlan2D({ container: root, villa: state.villa, onSelect: selectRoom });
  $('view-note').textContent = state.webglError
    ? '2D 平面拆解图（自动降级）：点击房间选中。'
    : '2D 平面拆解图：点击房间选中。';
  view.update(viewState());
}

// --- actions --------------------------------------------------------------

function selectRoom(roomId) {
  state.selected = roomId;
  if (!roomId) state.isolated = false;
  refresh();
}

async function setSeason(seasonId) {
  state.season = seasonId;
  await loadComfort();
  refresh();
}

function setExplode(value) {
  state.explode = Math.max(0, Math.min(1, Number(value) || 0));
  refresh();
}

function setMetric(metric) {
  if (METRICS[metric]) {
    state.metric = metric;
    refresh();
  }
}

async function setView(kind) {
  state.view = kind === '2d' ? '2d' : '3d';
  if (state.view === '3d') state.webglError = null;
  await initView();
  refresh();
}

function scheduleSimulate() {
  if (simulateTimer) clearTimeout(simulateTimer);
  simulateTimer = setTimeout(async () => {
    try {
      state.simulated = await api.simulate(state.season, state.overrides);
    } catch (error) {
      banner(`模拟失败：${error.message}`);
      return;
    }
    applyPanelValues();
    renderSummary();
    if (view) view.update(viewState());
  }, 120);
}

// --- sidebar rendering ----------------------------------------------------

function renderSeasonButtons() {
  const host = $('season-buttons');
  host.innerHTML = '';
  state.seasons.forEach((season) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.dataset.season = season.id;
    button.textContent = season.name;
    button.addEventListener('click', () => { setSeason(season.id); });
    host.appendChild(button);
  });
}

function renderSeasonInfo() {
  const season = seasonById(state.season);
  if (!season) return;
  $('season-info').textContent =
    `室外 ${season.outdoor_temp_c}°C · 湿度 ${season.humidity}% · 风 ${season.wind_mps} m/s · ` +
    `舒适区间 ${season.comfort_min_c}–${season.comfort_max_c}°C · 开窗 ${Math.round(season.window_open_ratio * 100)}%`;
}

function renderSummary() {
  const base = state.comfort && state.comfort.summary;
  if (!base) return;
  const sim = state.simulated && state.simulated.summary;
  const rows = [
    ['平均舒适度', sim ? `${base.avg_comfort} → ${sim.avg_comfort}` : String(base.avg_comfort)],
    ['最差房间', roomName(base.worst_room)],
    ['平均室温', `${base.avg_indoor_temp_c} °C`],
    ['总热负荷', `${base.total_heating_load_w} W`],
    ['总冷负荷', `${base.total_cooling_load_w} W`],
  ];
  $('summary').innerHTML = rows
    .map(([key, value]) => `<div><span>${key}</span><span>${value}</span></div>`)
    .join('');
}

function syncControls() {
  document.querySelectorAll('#season-buttons button').forEach((button) => {
    button.classList.toggle('active', button.dataset.season === state.season);
  });
  document.querySelectorAll('#metric-buttons button').forEach((button) => {
    button.classList.toggle('active', button.dataset.metric === state.metric);
  });
  $('explode').value = String(Math.round(state.explode * 100));
  $('toggle-isolate').checked = state.isolated;
  $('toggle-labels').checked = state.labels;
  $('view-3d').classList.toggle('active', state.view === '3d');
  $('view-2d').classList.toggle('active', state.view === '2d');
}

function bindControls() {
  document.querySelectorAll('#metric-buttons button').forEach((button) => {
    button.addEventListener('click', () => setMetric(button.dataset.metric));
  });
  $('explode').addEventListener('input', (event) => setExplode(event.target.value / 100));
  $('btn-explode-all').addEventListener('click', () => setExplode(1));
  $('btn-reset').addEventListener('click', async () => {
    state.overrides = {};
    state.selected = null;
    state.isolated = false;
    setExplode(0);
    await loadComfort();
    refresh();
  });
  $('toggle-isolate').addEventListener('change', (event) => {
    state.isolated = event.target.checked;
    if (state.isolated && !state.selected && state.villa.rooms.length) {
      state.selected = state.villa.rooms[0].id;
    }
    refresh();
  });
  $('toggle-labels').addEventListener('change', (event) => {
    state.labels = event.target.checked;
    refresh();
  });
  $('view-3d').addEventListener('click', () => { setView('3d'); });
  $('view-2d').addEventListener('click', () => { setView('2d'); });
}

// --- panel ----------------------------------------------------------------

function setText(id, text) {
  const node = $(id);
  if (node) node.textContent = text;
}

function setMeter(id, value) {
  const label = $(id);
  if (label) label.textContent = value.toFixed(1);
  const fill = $(`${id}-fill`);
  if (fill) {
    fill.style.width = `${Math.max(0, Math.min(100, value))}%`;
    fill.style.background = scoreColor(value);
  }
}

function meterHtml(label, id) {
  return `
    <div class="meter">
      <div class="meter-head"><span>${label}</span><span id="${id}">–</span></div>
      <div class="meter-track"><div class="meter-fill" id="${id}-fill" style="width:0%"></div></div>
    </div>`;
}

function compareHtml(base, sim) {
  if (!sim) return '<p class="hint">拖动滑块查看改造效果。</p>';
  const rows = [
    ['室内温度', base.indoor_temp_c, sim.indoor_temp_c, ' °C'],
    ['温度分', base.temp_score, sim.temp_score, ''],
    ['保暖分', base.insulation_score, sim.insulation_score, ''],
    ['通风分', base.ventilation_score, sim.ventilation_score, ''],
    ['综合舒适度', base.comfort_score, sim.comfort_score, ''],
  ];
  const cells = rows.map(([label, before, after, unit]) => {
    const delta = after - before;
    const cls = delta > 0.05 ? 'up' : (delta < -0.05 ? 'down' : '');
    return `<span>${label}</span>` +
      `<span class="num">${before.toFixed(1)}${unit}</span>` +
      `<span class="num ${cls}">${after.toFixed(1)}${unit}</span>`;
  }).join('');
  return `<div class="compare">
      <span class="head">指标</span><span class="head num">基准</span><span class="head num">模拟</span>
      ${cells}
    </div>`;
}

function renderPanel() {
  const body = $('panel-body');
  const room = state.selected ? roomById(state.selected) : null;
  if (!room) {
    $('panel-title').textContent = '房间详情';
    body.innerHTML = '<p class="hint">点击任意房间查看温度、保暖、通风与陈设。</p>';
    return;
  }

  const season = seasonById(state.season);
  const vent = room.ventilation || {};
  const override = state.overrides[room.id] || {};
  const wallScale = override.wall_u_scale ?? 1;
  const windowRatio = override.window_open_ratio ?? season.window_open_ratio;
  const mechAch = override.mech_ach ?? vent.mech_ach ?? 0;
  const glazing = state.villa.glazing_types.find((g) => g.id === room.glazing);

  $('panel-title').textContent = `${room.name} · ${floorName(room.floor_id)} · ${room.area} m²`;

  body.innerHTML = `
    <div class="card">
      <h3>室内温度（自由运行，无空调）</h3>
      <div class="big"><span id="panel-temp">–</span><span class="unit"> °C</span></div>
      <div class="kv">
        <span>室外</span><span id="panel-outdoor">–</span>
        <span>舒适区间</span><span>${season.comfort_min_c}–${season.comfort_max_c} °C</span>
        <span>热负荷</span><span id="panel-heat">–</span>
        <span>冷负荷</span><span id="panel-cool">–</span>
      </div>
    </div>

    <div class="card">
      <h3>舒适度</h3>
      ${meterHtml('温度分', 'panel-score-temp')}
      ${meterHtml('保暖分（保暖程度）', 'panel-score-insulation')}
      ${meterHtml('通风分', 'panel-score-ventilation')}
      ${meterHtml('综合舒适度', 'panel-score-comfort')}
    </div>

    <div class="card">
      <h3>通风设计</h3>
      <div class="kv">
        <span>总换气</span><span id="panel-ach">–</span>
        <span>自然通风</span><span id="panel-ach-natural">–</span>
        <span>机械新风</span><span id="panel-ach-mech">–</span>
        <span>缝隙渗风</span><span id="panel-ach-infil">–</span>
        <span>开窗比例</span><span id="panel-window-ratio">–</span>
        <span>穿堂风</span><span>${vent.cross_vent ? '有' : '无'}</span>
        <span>热回收</span><span>${vent.heat_recovery ? '有' : '无'}</span>
        <span>说明</span><span>${vent.notes || '-'}</span>
      </div>
    </div>

    <div class="card">
      <h3>围护结构</h3>
      <div class="kv">
        <span>墙体 U 值</span><span id="panel-wall-u">–</span>
        <span>玻璃</span><span>${glazing ? glazing.label : room.glazing}</span>
        <span>墙体传热</span><span id="panel-ua-wall">–</span>
        <span>窗户传热</span><span id="panel-ua-window">–</span>
        <span>屋顶传热</span><span id="panel-ua-roof">–</span>
        <span>地面传热</span><span id="panel-ua-floor">–</span>
        <span>围护合计</span><span id="panel-ua-total">–</span>
      </div>
    </div>

    <div class="card">
      <h3>陈设（${room.furnishings.length}）</h3>
      <ul class="items">
        ${room.furnishings.map((item) => `<li>${item.name} · ${item.category}</li>`).join('')}
      </ul>
    </div>

    <div class="card">
      <h3>改造模拟</h3>
      <div class="sim-row">
        <label for="sim-wall"><span>墙体保温倍率（越小越保温）</span><span id="sim-wall-val">${wallScale.toFixed(2)}</span></label>
        <input type="range" id="sim-wall" min="0.4" max="1.6" step="0.05" value="${wallScale}">
      </div>
      <div class="sim-row">
        <label for="sim-window"><span>开窗比例</span><span id="sim-window-val">${Math.round(windowRatio * 100)}%</span></label>
        <input type="range" id="sim-window" min="0" max="1" step="0.05" value="${windowRatio}">
      </div>
      <div class="sim-row">
        <label for="sim-mech"><span>机械新风（次/h）</span><span id="sim-mech-val">${mechAch.toFixed(2)}</span></label>
        <input type="range" id="sim-mech" min="0" max="2" step="0.1" value="${mechAch}">
      </div>
      <div class="row"><button type="button" id="sim-reset">清除模拟</button></div>
      <div id="sim-compare"></div>
    </div>`;

  const bind = (id, key, format) => {
    const input = $(id);
    if (!input) return;
    input.addEventListener('input', () => {
      const value = Number(input.value);
      setText(`${id}-val`, format(value));
      state.overrides[room.id] = { ...(state.overrides[room.id] || {}), [key]: value };
      scheduleSimulate();
    });
  };
  bind('sim-wall', 'wall_u_scale', (v) => v.toFixed(2));
  bind('sim-window', 'window_open_ratio', (v) => `${Math.round(v * 100)}%`);
  bind('sim-mech', 'mech_ach', (v) => v.toFixed(2));

  const reset = $('sim-reset');
  if (reset) {
    reset.addEventListener('click', async () => {
      delete state.overrides[room.id];
      state.simulated = null;
      if (Object.keys(state.overrides).length > 0) {
        state.simulated = await api.simulate(state.season, state.overrides);
      }
      refresh();
    });
  }

  applyPanelValues();
}

function applyPanelValues() {
  const room = state.selected ? roomById(state.selected) : null;
  if (!room) return;
  const base = state.results.get(room.id);
  if (!base) return;
  const sim = state.simulated ? toMap(state.simulated).get(room.id) : null;
  const shown = sim || base;
  const bd = shown.breakdown || {};

  setText('panel-temp', shown.indoor_temp_c.toFixed(1));
  setText('panel-outdoor', `${shown.outdoor_temp_c} °C`);
  setText('panel-heat', `${shown.heating_load_w} W`);
  setText('panel-cool', `${shown.cooling_load_w} W`);

  setMeter('panel-score-temp', shown.temp_score);
  setMeter('panel-score-insulation', shown.insulation_score);
  setMeter('panel-score-ventilation', shown.ventilation_score);
  setMeter('panel-score-comfort', shown.comfort_score);

  setText('panel-ach', `${shown.ach_total} 次/h`);
  setText('panel-ach-natural', `${bd.ach_natural} 次/h`);
  setText('panel-ach-mech', `${bd.ach_mech} 次/h`);
  setText('panel-ach-infil', `${bd.infiltration_ach} 次/h`);
  setText('panel-window-ratio', `${Math.round((bd.window_open_ratio || 0) * 100)}%`);

  setText('panel-wall-u', `${bd.wall_u} W/m²K`);
  setText('panel-ua-wall', `${bd.ua_wall} W/K`);
  setText('panel-ua-window', `${bd.ua_window} W/K`);
  setText('panel-ua-roof', `${bd.ua_roof} W/K`);
  setText('panel-ua-floor', `${bd.ua_floor} W/K`);
  setText('panel-ua-total', `${shown.ua_env} W/K`);

  const compare = $('sim-compare');
  if (compare) compare.innerHTML = compareHtml(base, sim);
}

// --- boot -----------------------------------------------------------------

window.__relax = {
  state,
  api,
  selectRoom,
  setSeason,
  setExplode,
  setMetric,
  setView,
  refresh,
  viewKind: () => (view ? view.kind : null),
  ready: false,
};

async function boot() {
  try {
    const [villa, seasonsPayload] = await Promise.all([api.villa(), api.seasons()]);
    state.villa = villa;
    state.seasons = seasonsPayload.seasons;
    renderSeasonButtons();
    bindControls();
    await loadComfort();
    await initView();
    refresh();
    state.ready = true;
    window.__relax.ready = true;
  } catch (error) {
    state.error = error.message || String(error);
    banner(`加载失败：${state.error}`);
    window.__relax.ready = true;
  }
}

boot();
