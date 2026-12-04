// Scene-graph construction for the villa.
//
// Pure by design: every function takes the THREE namespace as an argument and
// touches no DOM, so the same code runs in the browser and headless in Node
// (see tests/check_villa3d.mjs).

export const EXPLODE = {
  floorLift: 4.0,     // metres each storey rises at e = 1
  roomSpread: 3.0,    // metres each room moves away from the centre line
  wallSlide: 2.2,     // metres each wall slides outwards
  ceilingLift: 3.0,   // metres the ceiling rises
  yardSlide: 2.5,     // metres the yards slide away from the house
  balconySlide: 1.5,  // metres the balconies slide outwards
};

export const WALL_THICKNESS = 0.14;
export const SLAB_THICKNESS = 0.16;
export const CEILING_THICKNESS = 0.12;
const WINDOW_HEIGHT = 1.5;
const WINDOW_SILL = 0.9;
const ISOLATE_BOOST = 1.7;

function remember(object, dx, dy, dz, boostable = false) {
  object.userData.base = {
    x: object.position.x, y: object.position.y, z: object.position.z,
  };
  object.userData.explode = { x: dx, y: dy, z: dz };
  object.userData.boostable = boostable;
  return object;
}

function material(THREE, color, options = {}) {
  return new THREE.MeshStandardMaterial({ color, roughness: 0.85, ...options });
}

function box(THREE, w, h, d, mat, x = 0, y = 0, z = 0) {
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
  mesh.position.set(x, y, z);
  return mesh;
}

/** Lighten (amount > 0) or darken (amount < 0) a #rrggbb colour. */
export function shade(hex, amount) {
  const clean = String(hex).replace('#', '');
  const full = clean.length === 3 ? clean.split('').map((c) => c + c).join('') : clean;
  const num = parseInt(full, 16);
  const shift = Math.round(255 * amount);
  const channels = [(num >> 16) & 255, (num >> 8) & 255, num & 255]
    .map((v) => Math.min(255, Math.max(0, v + shift)));
  return '#' + channels.map((v) => v.toString(16).padStart(2, '0')).join('');
}

function buildFurnishing(THREE, item) {
  const group = new THREE.Group();
  group.name = item.name;
  const main = material(THREE, item.color);
  const dark = material(THREE, shade(item.color, -0.22));
  const light = material(THREE, shade(item.color, 0.22));
  const { w, h, d } = item;

  switch (item.category) {
    case 'bed': {
      group.add(box(THREE, w, h * 0.45, d, dark, 0, h * 0.225, 0));
      group.add(box(THREE, w * 0.94, h * 0.35, d * 0.94, light, 0, h * 0.62, 0));
      group.add(box(THREE, w, h * 0.9, 0.08, dark, 0, h * 0.45, -d / 2 + 0.04));
      const pillows = w > 1.4 ? 2 : 1;
      for (let i = 0; i < pillows; i += 1) {
        const px = pillows === 1 ? 0 : (i === 0 ? -w * 0.22 : w * 0.22);
        group.add(box(THREE, w * 0.34, 0.12, 0.34, material(THREE, '#ffffff'),
          px, h * 0.86, -d / 2 + 0.32));
      }
      break;
    }
    case 'sofa': {
      group.add(box(THREE, w, h * 0.45, d, main, 0, h * 0.225, 0));
      group.add(box(THREE, w, h * 0.55, d * 0.22, main, 0, h * 0.72, -d / 2 + d * 0.11));
      group.add(box(THREE, w * 0.1, h * 0.35, d, dark, -w / 2 + w * 0.05, h * 0.6, 0));
      group.add(box(THREE, w * 0.1, h * 0.35, d, dark, w / 2 - w * 0.05, h * 0.6, 0));
      break;
    }
    case 'table':
    case 'desk': {
      group.add(box(THREE, w, 0.06, d, main, 0, h - 0.03, 0));
      const leg = 0.06;
      [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(([sx, sz]) => {
        group.add(box(THREE, leg, h - 0.06, leg, dark,
          sx * (w / 2 - leg), (h - 0.06) / 2, sz * (d / 2 - leg)));
      });
      break;
    }
    case 'chair': {
      group.add(box(THREE, w, 0.06, d, main, 0, h * 0.5, 0));
      group.add(box(THREE, w, h * 0.5, 0.06, main, 0, h * 0.75, -d / 2 + 0.03));
      [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(([sx, sz]) => {
        group.add(box(THREE, 0.05, h * 0.5, 0.05, dark,
          sx * (w / 2 - 0.03), h * 0.25, sz * (d / 2 - 0.03)));
      });
      break;
    }
    case 'lamp': {
      group.add(box(THREE, 0.05, h * 0.85, 0.05, dark, 0, h * 0.425, 0));
      const lampshade = new THREE.Mesh(
        new THREE.CylinderGeometry(w * 0.5, w * 0.35, h * 0.18, 16), main);
      lampshade.position.y = h * 0.91;
      group.add(lampshade);
      break;
    }
    case 'plant': {
      const pot = new THREE.Mesh(
        new THREE.CylinderGeometry(w * 0.4, w * 0.3, h * 0.3, 14),
        material(THREE, '#8a5a3b'));
      pot.position.y = h * 0.15;
      const foliage = new THREE.Mesh(
        new THREE.SphereGeometry(Math.max(w, d) * 0.55, 14, 10), main);
      foliage.position.y = h * 0.68;
      foliage.scale.y = 1.1;
      group.add(pot, foliage);
      break;
    }
    case 'rug': {
      const thickness = Math.max(h, 0.02);
      group.add(box(THREE, w, thickness, d, main, 0, thickness / 2, 0));
      break;
    }
    default:
      group.add(box(THREE, w, h, d, main, 0, h / 2, 0));
  }

  group.rotation.y = ((item.rotation_y || 0) * Math.PI) / 180;
  return group;
}

function buildPlant(THREE, plant) {
  const group = new THREE.Group();
  group.name = plant.name;
  const canopy = material(THREE, plant.color, { roughness: 0.95 });

  if (plant.kind === 'tree') {
    const trunk = new THREE.Mesh(
      new THREE.CylinderGeometry(0.12, 0.18, plant.height * 0.45, 10),
      material(THREE, '#6b4f3a'));
    trunk.position.y = plant.height * 0.225;
    const crown = new THREE.Mesh(
      new THREE.SphereGeometry(plant.canopy_radius, 16, 12), canopy);
    crown.position.y = plant.height * 0.45 + plant.canopy_radius * 0.6;
    crown.scale.y = 0.9;
    group.add(trunk, crown);
  } else if (plant.kind === 'shrub') {
    const bush = new THREE.Mesh(
      new THREE.SphereGeometry(plant.canopy_radius, 14, 10), canopy);
    bush.position.y = plant.height / 2;
    bush.scale.y = 0.8;
    group.add(bush);
  } else {
    const bloom = new THREE.Mesh(
      new THREE.SphereGeometry(Math.max(plant.canopy_radius, 0.18), 10, 8), canopy);
    bloom.position.y = plant.height / 2;
    group.add(bloom);
  }

  group.position.set(plant.x, 0, plant.z);
  return { group, material: canopy };
}

/** Build the whole villa scene graph. */
export function buildVilla(THREE, villa) {
  const root = new THREE.Group();
  root.name = 'villa';

  const movables = [];
  const rooms = new Map();
  const balconies = [];
  const yards = [];
  const plants = [];
  const height = villa.model?.ceiling_height ?? 3.0;

  // --- ground ---
  const groundMaterial = material(THREE, '#b9c7a8', { roughness: 1 });
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(70, 70), groundMaterial);
  ground.rotation.x = -Math.PI / 2;
  ground.position.y = -0.03;
  root.add(ground);

  // --- yards ---
  villa.yards.forEach((yard) => {
    const group = new THREE.Group();
    group.name = yard.id;
    const lawnMaterial = material(THREE, '#7cc26b', { roughness: 1 });
    const lawn = box(THREE, yard.w, 0.06, yard.d, lawnMaterial,
      yard.x + yard.w / 2, 0.03, yard.z + yard.d / 2);
    group.add(lawn);

    if (yard.id.includes('front')) {
      const path = box(THREE, 1.6, 0.07, yard.d, material(THREE, '#c9b79c', { roughness: 1 }),
        0, 0.035, yard.z + yard.d / 2);
      group.add(path);
    }

    yard.plants.forEach((plant) => {
      const built = buildPlant(THREE, plant);
      group.add(built.group);
      plants.push({
        plant,
        kind: plant.kind,
        color: plant.color,
        bloomSeason: plant.bloom_season || '',
        material: built.material,
      });
    });

    const slide = yard.z > 0 ? EXPLODE.yardSlide : -EXPLODE.yardSlide;
    remember(group, 0, 0, slide);
    movables.push(group);
    root.add(group);
    yards.push({ yard, group, lawnMaterial });
  });

  // --- floors ---
  const floorGroups = new Map();
  villa.floors.forEach((floor) => {
    const group = new THREE.Group();
    group.name = `floor-${floor.level}`;
    group.position.y = floor.base_y;
    remember(group, 0, floor.level * EXPLODE.floorLift, 0);
    movables.push(group);
    root.add(group);
    floorGroups.set(floor.id, group);
  });

  // --- rooms ---
  villa.rooms.forEach((room) => {
    const floorGroup = floorGroups.get(room.floor_id);
    const centreX = room.x + room.w / 2;
    const centreZ = room.z + room.d / 2;
    const direction = centreX < 0 ? -1 : 1;

    const group = new THREE.Group();
    group.name = room.id;
    group.userData.roomId = room.id;
    group.position.set(centreX, 0, centreZ);
    remember(group, direction * EXPLODE.roomSpread, 0, 0);
    movables.push(group);
    floorGroup.add(group);

    const scoreMaterial = material(THREE, '#cccccc');
    const wallMaterial = material(THREE, '#cccccc', { transparent: true, opacity: 0.55 });
    const ceilingMaterial = material(THREE, '#cccccc', { transparent: true, opacity: 0.3 });
    const glassMaterial = material(THREE, '#9fd3f5',
      { transparent: true, opacity: 0.45, roughness: 0.2 });

    const slab = box(THREE, room.w, SLAB_THICKNESS, room.d, scoreMaterial,
      0, SLAB_THICKNESS / 2, 0);
    slab.userData.roomId = room.id;
    group.add(slab);

    const wallSpecs = [
      { name: 'back', size: [room.w, height, WALL_THICKNESS], pos: [0, height / 2, -room.d / 2], delta: [0, 0, -EXPLODE.wallSlide] },
      { name: 'front', size: [room.w, height, WALL_THICKNESS], pos: [0, height / 2, room.d / 2], delta: [0, 0, EXPLODE.wallSlide] },
      { name: 'west', size: [WALL_THICKNESS, height, room.d], pos: [-room.w / 2, height / 2, 0], delta: [-EXPLODE.wallSlide, 0, 0] },
      { name: 'east', size: [WALL_THICKNESS, height, room.d], pos: [room.w / 2, height / 2, 0], delta: [EXPLODE.wallSlide, 0, 0] },
    ];

    const vent = room.ventilation || { cross_vent: 1 };
    const windowWalls = vent.cross_vent ? ['front', 'back'] : ['front'];
    const perWall = room.window_area / windowWalls.length;
    const windowWidth = Math.max(0.8, Math.min(room.w - 1.0, perWall / WINDOW_HEIGHT));

    const walls = wallSpecs.map((spec) => {
      const wall = box(THREE, spec.size[0], spec.size[1], spec.size[2], wallMaterial,
        spec.pos[0], spec.pos[1], spec.pos[2]);
      wall.name = `wall-${spec.name}`;
      wall.userData.roomId = room.id;
      remember(wall, spec.delta[0], spec.delta[1], spec.delta[2], true);
      movables.push(wall);
      group.add(wall);

      if (windowWalls.includes(spec.name)) {
        const pane = box(THREE, windowWidth, WINDOW_HEIGHT, WALL_THICKNESS + 0.03,
          glassMaterial, 0, WINDOW_SILL + WINDOW_HEIGHT / 2 - height / 2, 0);
        pane.name = `window-${spec.name}`;
        wall.add(pane);
      }
      return wall;
    });

    const ceiling = box(THREE, room.w, CEILING_THICKNESS, room.d, ceilingMaterial,
      0, height + CEILING_THICKNESS / 2, 0);
    ceiling.name = 'ceiling';
    ceiling.userData.roomId = room.id;
    remember(ceiling, 0, EXPLODE.ceilingLift, 0, true);
    movables.push(ceiling);
    group.add(ceiling);

    const furnishings = (room.furnishings || []).map((item) => {
      const built = buildFurnishing(THREE, item);
      built.userData.roomId = room.id;
      built.position.set(
        item.x + item.w / 2 - room.w / 2,
        SLAB_THICKNESS + item.y,
        item.z + item.d / 2 - room.d / 2,
      );
      group.add(built);
      return built;
    });

    rooms.set(room.id, {
      room, group, slab, walls, ceiling, furnishings,
      scoreMaterial, wallMaterial, ceilingMaterial, glassMaterial, height,
    });
  });

  // --- balconies ---
  villa.balconies.forEach((balcony) => {
    const floorGroup = floorGroups.get(balcony.floor_id);
    const group = new THREE.Group();
    group.name = balcony.id;
    group.position.set(balcony.x + balcony.w / 2, 0, balcony.z + balcony.d / 2);

    const deck = box(THREE, balcony.w, SLAB_THICKNESS, balcony.d,
      material(THREE, '#b8a58a'), 0, SLAB_THICKNESS / 2, 0);
    group.add(deck);

    const railMaterial = material(THREE, '#4b5563');
    const railHeight = 1.0;
    const rails = [
      box(THREE, balcony.w, 0.06, 0.06, railMaterial, 0, railHeight, balcony.d / 2 - 0.03),
      box(THREE, balcony.w, 0.06, 0.06, railMaterial, 0, railHeight, -balcony.d / 2 + 0.03),
      box(THREE, 0.06, 0.06, balcony.d, railMaterial, balcony.w / 2 - 0.03, railHeight, 0),
      box(THREE, 0.06, 0.06, balcony.d, railMaterial, -balcony.w / 2 + 0.03, railHeight, 0),
    ];
    rails.forEach((rail) => group.add(rail));

    (balcony.furnishings || []).forEach((item) => {
      const built = buildFurnishing(THREE, item);
      built.position.set(
        item.x + item.w / 2 - balcony.w / 2,
        SLAB_THICKNESS + item.y,
        item.z + item.d / 2 - balcony.d / 2,
      );
      group.add(built);
    });

    const slide = balcony.z >= 0 ? EXPLODE.balconySlide : -EXPLODE.balconySlide;
    remember(group, 0, 0, slide);
    movables.push(group);
    floorGroup.add(group);
    balconies.push({ balcony, group });
  });

  return { root, movables, rooms, balconies, yards, plants, groundMaterial, height };
}

/** Move every part along its explode vector. */
export function applyExplode(model, e, boostedRoomId = null) {
  model.movables.forEach((object) => {
    const { base, explode, boostable } = object.userData;
    const boost = boostable && object.userData.roomId === boostedRoomId ? ISOLATE_BOOST : 1;
    object.position.set(
      base.x + explode.x * e * boost,
      base.y + explode.y * e * boost,
      base.z + explode.z * e * boost,
    );
  });
}

/** Paint each room with the colour of the selected metric. */
export function applyScores(model, resultsByRoomId, field, colorFn) {
  model.rooms.forEach((entry, roomId) => {
    const result = resultsByRoomId.get(roomId);
    if (!result) return;
    const color = colorFn(result[field]);
    entry.scoreMaterial.color.set(color);
    entry.wallMaterial.color.set(color);
    entry.ceilingMaterial.color.set(color);
  });
}

/** Recolour lawn and plants for a season; blooming plants keep their own colour. */
export function applySeason(model, palette, seasonId) {
  model.groundMaterial.color.set(palette.ground);
  model.yards.forEach((entry) => entry.lawnMaterial.color.set(palette.lawn));
  model.plants.forEach((entry) => {
    const blooming = entry.bloomSeason && entry.bloomSeason === seasonId;
    entry.material.color.set(blooming ? entry.color : (palette[entry.kind] || entry.color));
  });
}

/** Ghost every room except the isolated one and hide the others' furnishings. */
export function setIsolate(model, roomId) {
  model.rooms.forEach((entry, id) => {
    const dim = Boolean(roomId) && id !== roomId;
    entry.wallMaterial.opacity = dim ? 0.05 : 0.55;
    entry.ceilingMaterial.opacity = dim ? 0.03 : 0.3;
    entry.glassMaterial.opacity = dim ? 0.03 : 0.45;
    entry.scoreMaterial.transparent = dim;
    entry.scoreMaterial.opacity = dim ? 0.12 : 1;
    entry.furnishings.forEach((item) => { item.visible = !dim; });
  });
}

export function getRoom(model, roomId) {
  return model.rooms.get(roomId) || null;
}
