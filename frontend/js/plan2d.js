// 2D exploded plan (SVG). Used when WebGL is unavailable and as an explicit
// view: floors stack vertically, rooms spread sideways, walls slide outwards.

import { METRICS, scoreColor, seasonPalette } from './palette.js';

const SVG_NS = 'http://www.w3.org/2000/svg';
const SCALE = 16;            // px per metre
const FLOOR_GAP = 34;        // px between storeys at e = 0
const FLOOR_GAP_EXTRA = 70;  // extra gap at e = 1
const ROOM_SPREAD = 44;      // px at e = 1
const WALL_SLIDE = 20;       // px at e = 1
const WALL = 5;              // wall thickness in px
const YARD_GAP = 40;
const PADDING = 26;

function el(name, attrs = {}, parent = null) {
  const node = document.createElementNS(SVG_NS, name);
  Object.entries(attrs).forEach(([key, value]) => node.setAttribute(key, String(value)));
  if (parent) parent.appendChild(node);
  return node;
}

export function createPlan2D({ container, villa, onSelect }) {
  const minX = Math.min(...villa.rooms.map((r) => r.x));
  const maxX = Math.max(...villa.rooms.map((r) => r.x + r.w));
  const minZ = Math.min(...villa.rooms.map((r) => r.z));
  const maxZ = Math.max(...villa.rooms.map((r) => r.z + r.d));
  const centreX = (minX + maxX) / 2;
  const buildW = (maxX - minX) * SCALE;
  const buildD = (maxZ - minZ) * SCALE;
  const levels = villa.floors.map((f) => f.level).sort((a, b) => b - a);
  const yardW = Math.max(...villa.yards.map((y) => y.w)) * SCALE;
  const yardD = Math.max(...villa.yards.map((y) => y.d)) * SCALE;

  const svg = el('svg', {
    xmlns: SVG_NS,
    preserveAspectRatio: 'xMidYMid meet',
    role: 'img',
    'aria-label': '别墅平面拆解图',
  }, container);
  const yardLayer = el('g', { id: 'plan-yards' }, svg);
  const floorLayer = el('g', { id: 'plan-floors' }, svg);
  const labelLayer = el('g', { id: 'plan-labels' }, svg);

  const viewWidth = PADDING * 2 + Math.max(buildW + ROOM_SPREAD * 2,
    villa.yards.length * yardW + (villa.yards.length - 1) * YARD_GAP);
  const yardRowY = (e) => PADDING + levels.length * (buildD + FLOOR_GAP + FLOOR_GAP_EXTRA * e) + 24;
  const viewHeight = yardRowY(1) + yardD + PADDING;
  svg.setAttribute('viewBox', `0 0 ${viewWidth} ${viewHeight}`);

  const rowY = (level, e) => {
    const index = levels.indexOf(level);
    return PADDING + index * (buildD + FLOOR_GAP + FLOOR_GAP_EXTRA * e);
  };
  const spreadFor = (xCentre, e) => (xCentre < centreX ? -1 : 1) * ROOM_SPREAD * e;

  // --- rooms ---
  const roomNodes = new Map();
  villa.rooms.forEach((room) => {
    const group = el('g', {
      class: 'room', 'data-room': room.id, 'data-floor': room.floor_id,
    }, floorLayer);
    const floor = el('rect', {
      class: 'room-floor', width: room.w * SCALE, height: room.d * SCALE,
      fill: '#cccccc', stroke: '#2b3644', 'stroke-width': 1,
    }, group);

    const wallNodes = {
      north: el('rect', { class: 'wall', width: room.w * SCALE, height: WALL, fill: '#2b3644' }, group),
      south: el('rect', { class: 'wall', width: room.w * SCALE, height: WALL, fill: '#2b3644' }, group),
      west: el('rect', { class: 'wall', width: WALL, height: room.d * SCALE, fill: '#2b3644' }, group),
      east: el('rect', { class: 'wall', width: WALL, height: room.d * SCALE, fill: '#2b3644' }, group),
    };

    const furnishingNodes = (room.furnishings || []).map((item) => {
      const node = el('rect', {
        class: 'furnishing',
        x: item.x * SCALE,
        y: item.z * SCALE,
        width: Math.max(item.w * SCALE, 2),
        height: Math.max(item.d * SCALE, 2),
        fill: item.color,
        opacity: 0.92,
      }, group);
      el('title', {}, node).textContent = `${item.name}（${item.category}）`;
      return node;
    });

    const label = el('text', {
      class: 'room-label', 'text-anchor': 'middle', 'font-size': 13,
      fill: '#10151c', 'data-room': room.id,
    }, labelLayer);

    group.addEventListener('click', () => onSelect(room.id));
    roomNodes.set(room.id, { room, group, floor, wallNodes, furnishingNodes, label });
  });

  // --- balconies ---
  const balconyNodes = villa.balconies.map((balcony) => {
    const group = el('g', { class: 'balcony', 'data-balcony': balcony.id }, floorLayer);
    el('rect', {
      width: balcony.w * SCALE, height: balcony.d * SCALE,
      fill: '#d9cbb5', stroke: '#7a6a58', 'stroke-width': 1.5, 'stroke-dasharray': '6 3',
    }, group);
    (balcony.furnishings || []).forEach((item) => {
      el('rect', {
        x: item.x * SCALE, y: item.z * SCALE,
        width: Math.max(item.w * SCALE, 2), height: Math.max(item.d * SCALE, 2),
        fill: item.color, opacity: 0.9,
      }, group);
    });
    const label = el('text', {
      'text-anchor': 'middle', 'font-size': 11, fill: '#5b6673',
    }, labelLayer);
    label.textContent = balcony.name;
    return { balcony, group, label };
  });

  // --- yards ---
  const yardNodes = villa.yards.map((yard, index) => {
    const group = el('g', { class: 'yard', 'data-yard': yard.id }, yardLayer);
    const lawn = el('rect', {
      width: yard.w * SCALE, height: yard.d * SCALE,
      fill: '#7cc26b', stroke: '#4f7f4a', 'stroke-width': 1,
    }, group);
    const plantNodes = yard.plants.map((plant) => {
      const circle = el('circle', {
        class: 'plant', 'data-kind': plant.kind,
        cx: (plant.x - yard.x) * SCALE,
        cy: (plant.z - yard.z) * SCALE,
        r: Math.max(3, plant.canopy_radius * SCALE),
        fill: plant.color, opacity: 0.9,
      }, group);
      el('title', {}, circle).textContent = plant.name;
      return { plant, circle };
    });
    const label = el('text', { 'font-size': 12, fill: '#3c4652' }, group);
    label.textContent = yard.name;
    return { yard, index, group, lawn, plantNodes, label };
  });

  function update(state) {
    const e = state.explode;
    svg.dataset.explode = String(e);

    roomNodes.forEach((entry, roomId) => {
      const { room } = entry;
      const baseX = PADDING + (room.x - minX) * SCALE + spreadFor(room.x + room.w / 2, e);
      const baseY = rowY(room.floor_id, e) + (room.z - minZ) * SCALE;
      entry.group.setAttribute('transform', `translate(${baseX.toFixed(1)}, ${baseY.toFixed(1)})`);

      const slide = WALL_SLIDE * e;
      const w = room.w * SCALE;
      const d = room.d * SCALE;
      entry.wallNodes.north.setAttribute('x', (-slide).toFixed(1));
      entry.wallNodes.north.setAttribute('y', (-WALL / 2 - slide).toFixed(1));
      entry.wallNodes.south.setAttribute('x', (-slide).toFixed(1));
      entry.wallNodes.south.setAttribute('y', (d - WALL / 2 + slide).toFixed(1));
      entry.wallNodes.west.setAttribute('x', (-WALL / 2 - slide).toFixed(1));
      entry.wallNodes.west.setAttribute('y', (-slide).toFixed(1));
      entry.wallNodes.east.setAttribute('x', (w - WALL / 2 + slide).toFixed(1));
      entry.wallNodes.east.setAttribute('y', (-slide).toFixed(1));

      const result = state.results.get(roomId);
      if (result) {
        const color = scoreColor(result[METRICS[state.metric].field]);
        entry.floor.setAttribute('fill', color);
        Object.values(entry.wallNodes).forEach((node) => node.setAttribute('fill', color));
        entry.group.setAttribute('data-score', String(result[METRICS[state.metric].field]));
        entry.label.setAttribute('data-temp', result.indoor_temp_c.toFixed(1));
        entry.label.textContent = `${room.name} ${result.indoor_temp_c.toFixed(1)}°C`;
      } else {
        entry.label.textContent = room.name;
      }

      entry.group.classList.toggle('selected', state.selected === roomId);
      entry.label.classList.toggle('selected', state.selected === roomId);
      const dim = state.isolated && state.selected && state.selected !== roomId;
      entry.group.setAttribute('opacity', dim ? '0.15' : '1');
      entry.label.style.display = state.labels ? '' : 'none';
    });

    balconyNodes.forEach((entry) => {
      const { balcony } = entry;
      const x = PADDING + (balcony.x - minX) * SCALE + spreadFor(balcony.x + balcony.w / 2, e);
      const y = rowY(balcony.floor_id, e) + (balcony.z - minZ) * SCALE;
      entry.group.setAttribute('transform', `translate(${x.toFixed(1)}, ${y.toFixed(1)})`);
      entry.label.setAttribute('x', (x + (balcony.w * SCALE) / 2).toFixed(1));
      entry.label.setAttribute('y', (y + (balcony.d * SCALE) / 2 + 4).toFixed(1));
      entry.label.style.display = state.labels ? '' : 'none';
    });

    const palette = seasonPalette(state.season);
    yardNodes.forEach((entry) => {
      const { yard, index } = entry;
      const x = PADDING + index * (yardW + YARD_GAP);
      const y = yardRowY(e);
      entry.group.setAttribute('transform', `translate(${x.toFixed(1)}, ${y.toFixed(1)})`);
      entry.lawn.setAttribute('fill', palette.lawn);
      entry.label.setAttribute('x', 6);
      entry.label.setAttribute('y', 16);
      entry.plantNodes.forEach(({ plant, circle }) => {
        const blooming = plant.bloom_season && plant.bloom_season === state.season;
        circle.setAttribute('fill', blooming ? plant.color : (palette[plant.kind] || plant.color));
      });
    });
  }

  return {
    kind: '2d',
    update,
    resize() {},
    dispose() { container.innerHTML = ''; },
  };
}
