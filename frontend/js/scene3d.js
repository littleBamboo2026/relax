// WebGL view: renderer, camera, orbit controls, picking and HTML labels.
// The scene graph itself lives in villa3d.js so it can be tested headless.

import {
  applyExplode, applyScores, applySeason, buildVilla, setIsolate,
} from './villa3d.js';
import { METRICS, scoreColor, seasonPalette } from './palette.js';

export async function createScene3D({ container, labelLayer, villa, onSelect }) {
  const THREE = await import('../vendor/three.module.min.js');
  const model = buildVilla(THREE, villa);

  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  container.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#cfe8f7');
  scene.add(model.root);

  const hemi = new THREE.HemisphereLight('#ffffff', '#8a97a6', 0.95);
  const sun = new THREE.DirectionalLight('#fff4d6', 1.15);
  sun.position.set(16, 24, 14);
  scene.add(hemi, sun);

  const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 500);
  const target = new THREE.Vector3(0, 5.5, 0);
  const orbit = { radius: 46, theta: 0.7, phi: 1.08 };

  function placeCamera() {
    const { radius, theta, phi } = orbit;
    camera.position.set(
      target.x + radius * Math.sin(phi) * Math.sin(theta),
      target.y + radius * Math.cos(phi),
      target.z + radius * Math.sin(phi) * Math.cos(theta),
    );
    camera.lookAt(target);
  }

  function resize() {
    const width = container.clientWidth || 900;
    const height = container.clientHeight || 600;
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
  }

  // --- labels ---
  const labels = new Map();
  model.rooms.forEach((entry, roomId) => {
    const node = document.createElement('div');
    node.className = 'room-label';
    node.dataset.room = roomId;
    labelLayer.appendChild(node);
    labels.set(roomId, node);
  });

  const scratch = new THREE.Vector3();
  let current = null;

  function updateLabels() {
    if (!current) return;
    const width = container.clientWidth || 900;
    const height = container.clientHeight || 600;
    model.rooms.forEach((entry, roomId) => {
      const node = labels.get(roomId);
      if (!current.labels) {
        node.style.display = 'none';
        return;
      }
      entry.group.getWorldPosition(scratch);
      scratch.y += entry.height + 0.6;
      scratch.project(camera);
      const visible = scratch.z > -1 && scratch.z < 1;
      node.style.display = visible ? 'block' : 'none';
      node.style.left = `${(scratch.x * 0.5 + 0.5) * width}px`;
      node.style.top = `${(-scratch.y * 0.5 + 0.5) * height}px`;
      const result = current.results.get(roomId);
      node.textContent = result
        ? `${entry.room.name} ${result.indoor_temp_c.toFixed(1)}°C`
        : entry.room.name;
      node.classList.toggle('selected', current.selected === roomId);
      node.dataset.temp = result ? result.indoor_temp_c.toFixed(1) : '';
    });
  }

  // --- picking ---
  const raycaster = new THREE.Raycaster();
  const pointer = new THREE.Vector2();

  function pick(event) {
    const rect = renderer.domElement.getBoundingClientRect();
    pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
    pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
    raycaster.setFromCamera(pointer, camera);
    const hits = raycaster.intersectObjects(model.root.children, true);
    for (const hit of hits) {
      let node = hit.object;
      while (node) {
        if (node.userData && node.userData.roomId) return node.userData.roomId;
        node = node.parent;
      }
    }
    return null;
  }

  // --- orbit controls (drag to rotate, wheel to zoom, click to select) ---
  let dragging = false;
  let moved = 0;
  let lastX = 0;
  let lastY = 0;

  function onPointerDown(event) {
    dragging = true;
    moved = 0;
    lastX = event.clientX;
    lastY = event.clientY;
  }

  function onPointerMove(event) {
    if (!dragging) return;
    const dx = event.clientX - lastX;
    const dy = event.clientY - lastY;
    lastX = event.clientX;
    lastY = event.clientY;
    moved += Math.abs(dx) + Math.abs(dy);
    orbit.theta -= dx * 0.006;
    orbit.phi = Math.max(0.25, Math.min(1.5, orbit.phi - dy * 0.006));
    placeCamera();
  }

  function onPointerUp(event) {
    if (!dragging) return;
    dragging = false;
    if (moved < 6) {
      const roomId = pick(event);
      if (roomId) onSelect(roomId);
    }
  }

  function onWheel(event) {
    event.preventDefault();
    orbit.radius = Math.max(16, Math.min(120, orbit.radius * (1 + event.deltaY * 0.001)));
    placeCamera();
  }

  const dom = renderer.domElement;
  dom.addEventListener('pointerdown', onPointerDown);
  dom.addEventListener('pointermove', onPointerMove);
  dom.addEventListener('pointerup', onPointerUp);
  dom.addEventListener('wheel', onWheel, { passive: false });
  window.addEventListener('resize', resize);

  // --- state -> scene ---
  function apply(state) {
    current = state;
    const isolated = state.isolated && state.selected;
    const e = isolated ? Math.max(state.explode, 0.6) : state.explode;
    applyExplode(model, e, isolated ? state.selected : null);
    applyScores(model, state.results, METRICS[state.metric].field, scoreColor);
    const palette = seasonPalette(state.season);
    applySeason(model, palette, state.season);
    setIsolate(model, isolated ? state.selected : null);
    scene.background.set(palette.sky);
    sun.intensity = 1.15 * palette.light;
  }

  let frame = 0;
  function loop() {
    frame = requestAnimationFrame(loop);
    model.root.updateMatrixWorld(true);
    updateLabels();
    renderer.render(scene, camera);
  }

  resize();
  placeCamera();
  loop();

  return {
    kind: '3d',
    update(state) {
      apply(state);
      model.root.updateMatrixWorld(true);
      updateLabels();
    },
    resize,
    dispose() {
      cancelAnimationFrame(frame);
      dom.removeEventListener('pointerdown', onPointerDown);
      dom.removeEventListener('pointermove', onPointerMove);
      dom.removeEventListener('pointerup', onPointerUp);
      dom.removeEventListener('wheel', onWheel);
      window.removeEventListener('resize', resize);
      renderer.dispose();
      labelLayer.innerHTML = '';
      container.innerHTML = '';
    },
  };
}
