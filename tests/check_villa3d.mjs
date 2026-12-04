// Headless check of the 3D scene graph (no GPU, no DOM).
//
//   node tests/check_villa3d.mjs <villa.json>
//
// Prints a JSON summary as the last line and exits non-zero on any failure.

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import * as THREE from '../frontend/vendor/three.module.min.js';
import {
  EXPLODE, applyExplode, applyScores, applySeason, buildVilla, getRoom, setIsolate, shade,
} from '../frontend/js/villa3d.js';
import { scoreColor, seasonPalette } from '../frontend/js/palette.js';

const villaPath = process.argv[2];
if (!villaPath) {
  console.error('usage: node tests/check_villa3d.mjs <villa.json>');
  process.exit(2);
}
const villa = JSON.parse(readFileSync(villaPath, 'utf8'));
const summary = {};

const model = buildVilla(THREE, villa);

// --- structure ---
assert.equal(model.rooms.size, 6, 'six rooms');
model.rooms.forEach((entry, id) => {
  assert.equal(entry.walls.length, 4, `${id} has four walls`);
  assert.ok(entry.slab, `${id} has a slab`);
  assert.ok(entry.ceiling, `${id} has a ceiling`);
  assert.ok(entry.furnishings.length >= 1, `${id} has furnishings`);
});
assert.equal(model.balconies.length, 3, 'three balconies');
assert.equal(model.yards.length, 2, 'two yards');
const plantCount = villa.yards.reduce((n, yard) => n + yard.plants.length, 0);
assert.equal(model.plants.length, plantCount, 'every plant is built');
summary.rooms = model.rooms.size;
summary.balconies = model.balconies.length;
summary.yards = model.yards.length;
summary.plants = model.plants.length;

// --- explode ---
applyExplode(model, 0);
const living = getRoom(model, 'living');
const roomBase = living.group.position.clone();
const floorBase = living.group.parent.position.clone();
const frontWallBase = living.walls[1].position.clone();   // wallSpecs order: back, front, west, east

applyExplode(model, 1);
const roomMoved = living.group.position.clone();
const floorMoved = living.group.parent.position.clone();
const frontWallMoved = living.walls[1].position.clone();

assert.ok(Math.abs(roomMoved.x - roomBase.x) > 0.1, 'room spreads sideways');
assert.ok(Math.abs(floorMoved.y - floorBase.y - EXPLODE.floorLift) < 1e-6, 'storey lifts');
assert.ok(Math.abs(frontWallMoved.z - frontWallBase.z - EXPLODE.wallSlide) < 1e-6, 'front wall slides out');
summary.explode = {
  roomDx: Number((roomMoved.x - roomBase.x).toFixed(3)),
  floorDy: Number((floorMoved.y - floorBase.y).toFixed(3)),
  wallDz: Number((frontWallMoved.z - frontWallBase.z).toFixed(3)),
};

applyExplode(model, 1, 'living');
const boosted = living.walls[1].position.clone();
assert.ok(Math.abs(boosted.z - frontWallBase.z - EXPLODE.wallSlide * 1.7) < 1e-6,
  'isolated room walls get the boost');
applyExplode(model, 0);

// --- scores ---
const results = new Map();
villa.rooms.forEach((room, index) => {
  results.set(room.id, {
    comfort_score: index * 20,
    temp_score: 100 - index * 10,
    insulation_score: 50,
    ventilation_score: 70,
  });
});
applyScores(model, results, 'comfort_score', scoreColor);
assert.equal(`#${living.scoreMaterial.color.getHexString()}`, scoreColor(0));
summary.scoreColor = { zero: scoreColor(0), fifty: scoreColor(50), hundred: scoreColor(100) };

// --- seasons ---
applySeason(model, seasonPalette('summer'), 'summer');
const summerLawn = `#${model.yards[0].lawnMaterial.color.getHexString()}`;
applySeason(model, seasonPalette('winter'), 'winter');
const winterLawn = `#${model.yards[0].lawnMaterial.color.getHexString()}`;
assert.notEqual(summerLawn, winterLawn, 'lawn colour follows the season');
const blooming = model.plants.find((plant) => plant.bloomSeason === 'winter');
if (blooming) {
  assert.equal(`#${blooming.material.color.getHexString()}`, blooming.color,
    'a plant blooming in winter keeps its own colour');
}
summary.lawn = { summer: summerLawn, winter: winterLawn };

// --- isolate ---
setIsolate(model, 'living');
const kitchen = getRoom(model, 'kitchen');
assert.ok(kitchen.wallMaterial.opacity < 0.1, 'other rooms are ghosted');
assert.ok(kitchen.furnishings.every((item) => item.visible === false), 'other furnishings hidden');
assert.equal(living.wallMaterial.opacity, 0.55, 'isolated room stays solid');
setIsolate(model, null);
assert.equal(kitchen.wallMaterial.opacity, 0.55, 'reset restores opacity');
assert.ok(kitchen.furnishings.every((item) => item.visible === true), 'reset restores furnishings');

// --- world anchors ---
model.root.updateMatrixWorld(true);
const world = new THREE.Vector3();
living.group.getWorldPosition(world);
assert.ok(Number.isFinite(world.x) && Number.isFinite(world.y) && Number.isFinite(world.z));
summary.anchor = { x: Number(world.x.toFixed(2)), y: Number(world.y.toFixed(2)), z: Number(world.z.toFixed(2)) };

// --- colour helper ---
assert.equal(shade('#000000', 1), '#ffffff');
assert.equal(shade('#ffffff', -1), '#000000');
assert.equal(shade('#808080', 0), '#808080');

console.log(JSON.stringify(summary));
