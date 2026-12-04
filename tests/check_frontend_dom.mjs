// DOM-level check of the app: jsdom + a real relax server.
//
//   node tests/check_frontend_dom.mjs http://127.0.0.1:8765
//
// Boots frontend/js/app.js against a jsdom document. jsdom has no WebGL, so the
// 3D path fails and the 2D fallback must take over — exactly the degradation
// path real users hit on GPU-less machines. Then the UI is driven end to end.

import assert from 'node:assert/strict';
import { JSDOM, VirtualConsole } from 'jsdom';

const base = process.argv[2];
if (!base) {
  console.error('usage: node tests/check_frontend_dom.mjs <base-url>');
  process.exit(2);
}

const html = await (await fetch(new URL('/', base))).text();
const virtualConsole = new VirtualConsole();
virtualConsole.on('jsdomError', () => {});   // swallow "getContext not implemented"
const dom = new JSDOM(html, { url: `${base}/`, pretendToBeVisual: true, virtualConsole });
const { window } = dom;

// Unhandled rejections are recorded and force a non-zero exit; uncaught
// exceptions are deliberately NOT caught, so a crash stays loud.
const errors = [];
process.on('unhandledRejection', (reason) => {
  errors.push(`unhandledRejection: ${reason}`);
  process.exitCode = 1;
});

globalThis.window = window;
globalThis.document = window.document;
globalThis.Event = window.Event;
globalThis.MouseEvent = window.MouseEvent;
globalThis.requestAnimationFrame = window.requestAnimationFrame
  ? window.requestAnimationFrame.bind(window)
  : (callback) => setTimeout(callback, 16);
globalThis.cancelAnimationFrame = window.cancelAnimationFrame
  ? window.cancelAnimationFrame.bind(window)
  : (id) => clearTimeout(id);
// Wrap the real fetch: resolve relative URLs against the server. Capture the
// original first, otherwise the shim would call itself.
const nodeFetch = globalThis.fetch;
globalThis.fetch = (input, init) => nodeFetch(
  typeof input === 'string' ? new URL(input, base) : input, init);
window.__errors = errors;

await import('../frontend/js/app.js');

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
for (let i = 0; i < 100 && !(window.__relax && window.__relax.ready); i += 1) {
  await sleep(100);
}

const app = window.__relax;
const doc = window.document;
const summary = {};

assert.ok(app && app.ready, 'app booted');
assert.equal(app.state.error, null, `boot error: ${app.state.error}`);

// --- initial render ---
summary.view = app.viewKind();
summary.webglError = app.state.webglError;
summary.banner = doc.getElementById('banner').textContent;
summary.rooms = doc.querySelectorAll('#plan-floors .room').length;
summary.balconies = doc.querySelectorAll('#plan-floors .balcony').length;
summary.yards = doc.querySelectorAll('#plan-yards .yard').length;
summary.plants = doc.querySelectorAll('#plan-yards .plant').length;
summary.furnishings = doc.querySelectorAll('#plan-floors .furnishing').length;
summary.seasonButtons = doc.querySelectorAll('#season-buttons button').length;
summary.roomLabels = Array.from(doc.querySelectorAll('#plan-labels text[data-room]'))
  .map((t) => t.textContent);
summary.balconyLabels = doc.querySelectorAll('#plan-labels text:not([data-room])').length;
summary.seasonInfo = doc.getElementById('season-info').textContent;
summary.summaryText = doc.getElementById('summary').textContent.replace(/\s+/g, ' ').trim();

assert.equal(summary.view, '2d', 'falls back to 2D without WebGL');
assert.equal(summary.rooms, 6, 'six rooms rendered');
assert.equal(summary.balconies, 3, 'three balconies rendered');
assert.equal(summary.yards, 2, 'two yards rendered');
assert.ok(summary.plants >= 20, 'plants rendered');
assert.ok(summary.furnishings >= 30, 'furnishings rendered');
assert.equal(summary.seasonButtons, 4, 'four season buttons');
assert.equal(summary.roomLabels.length, 6, 'six room labels');
assert.equal(summary.balconyLabels, 3, 'three balcony labels');

// --- explode ---
const living = doc.querySelector('#plan-floors .room[data-room="living"]');
const slider = doc.getElementById('explode');
const before = living.getAttribute('transform');
slider.value = '100';
slider.dispatchEvent(new window.Event('input', { bubbles: true }));
const after = living.getAttribute('transform');
assert.notEqual(before, after, 'explode moves the rooms');
summary.explode = { before, after };
slider.value = '0';
slider.dispatchEvent(new window.Event('input', { bubbles: true }));

// --- select a room ---
living.dispatchEvent(new window.MouseEvent('click', { bubbles: true }));
assert.equal(app.state.selected, 'living', 'room selected');
summary.panelTitle = doc.getElementById('panel-title').textContent;
summary.winterTemp = doc.getElementById('panel-temp').textContent;
summary.winterScores = ['panel-score-temp', 'panel-score-insulation',
  'panel-score-ventilation', 'panel-score-comfort'].map((id) => doc.getElementById(id).textContent);
summary.furnishingItems = doc.querySelectorAll('#panel-body .items li').length;
assert.ok(summary.furnishingItems >= 5, 'furnishing list shown');

// --- season switch ---
doc.querySelector('#season-buttons button[data-season="summer"]').click();
for (let i = 0; i < 60 && app.state.season !== 'summer'; i += 1) await sleep(50);
await sleep(250);
assert.equal(app.state.season, 'summer', 'season switched');
summary.summerTemp = doc.getElementById('panel-temp').textContent;
summary.summerSummary = doc.getElementById('summary').textContent.replace(/\s+/g, ' ').trim();
assert.notEqual(summary.winterTemp, summary.summerTemp, 'season changes the temperature');

// --- metric switch ---
doc.querySelector('#metric-buttons button[data-metric="insulation"]').click();
assert.equal(app.state.metric, 'insulation', 'metric switched');
summary.insulationAttr = living.getAttribute('data-score');
assert.ok(Number(summary.insulationAttr) >= 0 && Number(summary.insulationAttr) <= 100);

// --- simulation ---
const simWall = doc.getElementById('sim-wall');
simWall.value = '0.6';
simWall.dispatchEvent(new window.Event('input', { bubbles: true }));
await sleep(700);
assert.ok(app.state.simulated, 'simulation ran');
summary.compare = doc.getElementById('sim-compare').textContent.replace(/\s+/g, ' ').trim();
assert.ok(summary.compare.includes('模拟'), 'comparison table rendered');

// --- isolate ---
const isolate = doc.getElementById('toggle-isolate');
isolate.checked = true;
isolate.dispatchEvent(new window.Event('change', { bubbles: true }));
assert.equal(app.state.isolated, true, 'isolate enabled');
summary.kitchenOpacity = doc.querySelector('#plan-floors .room[data-room="kitchen"]').getAttribute('opacity');
assert.equal(summary.kitchenOpacity, '0.15', 'other rooms are dimmed');

// --- labels toggle ---
const labelsToggle = doc.getElementById('toggle-labels');
labelsToggle.checked = false;
labelsToggle.dispatchEvent(new window.Event('change', { bubbles: true }));
summary.labelsHidden = doc.querySelector('#plan-labels text').style.display === 'none';
assert.equal(summary.labelsHidden, true, 'labels can be hidden');

// --- explicit 3D attempt still degrades cleanly ---
doc.getElementById('view-3d').click();
await sleep(900);
summary.viewAfter3dAttempt = app.viewKind();
assert.equal(summary.viewAfter3dAttempt, '2d', '3D attempt degrades to 2D');

summary.errors = errors;
assert.equal(errors.length, 0, `unexpected errors: ${errors.join('; ')}`);

console.log(JSON.stringify(summary));
dom.window.close();
