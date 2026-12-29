// Everything that moves in the Tumpak Sewu room: monkeys, fish, water, the stairs and the see-through walls.
// Started from rooms.js once the model is in the room (see "script" in rooms.json).
import * as THREE from 'three';

export default function setup({ pivot, res }) {
  pivot.updateMatrixWorld(true);
  const group = (name) => pivot.getObjectByName(name)?.children ?? [];
  const boxOf = (o) => new THREE.Box3().setFromObject(o);
  const centre = (o) => boxOf(o).getCenter(new THREE.Vector3());

  // Wraps a part in a new pivot at a world position, so it can turn around that point.
  const hinge = (node, at) => {
    const h = new THREE.Group();
    node.parent.add(h);
    h.position.copy(node.parent.worldToLocal(at.clone()));
    h.updateMatrixWorld(true);
    h.attach(node);
    return h;
  };

  /* Monkeys: the small parts between the trees. They swing from their highest point. */
  const monkeys = [...group('TallTreesAndMonkeysXL')]
    .filter((o) => { const s = boxOf(o).getSize(new THREE.Vector3()); return Math.max(s.x, s.y, s.z) < 6; })
    .map((o, i) => {
      const b = boxOf(o);
      const c = b.getCenter(new THREE.Vector3());
      const hang = b.max.y - b.min.y < 2 ? b.max.y + 1.1 : b.max.y;   // short ones swing from just above the hands
      return { h: hinge(o, new THREE.Vector3(c.x, hang, c.z)), phase: i * 1.7, speed: 1.5 + (i % 3) * 0.25 };
    });

  /* Fish: each swims a small loop around its own spot, nose first. */
  const fish = [...group('KleurrijkeVissenXL')].map((o, i) => {
    const parts = o.children;
    const home = centre(o);
    let heading = 0;
    if (parts.length >= 6) {                        // parts 4 and 5 are the eyes, part 6 is the tail
      const nose = centre(parts[3]).add(centre(parts[4])).multiplyScalar(0.5);
      const tail = centre(parts[5]);
      heading = Math.atan2(nose.x - tail.x, nose.z - tail.z);
    }
    const h = hinge(o, home);
    return { h, start: h.position.clone(), heading, r: 0.5 + (i % 5) * 0.18, speed: (i % 2 ? 1 : -1) * (0.35 + (i % 4) * 0.08), phase: i * 2.4 };
  });

  /* Water: slide the picture on the tall see-through sheets downwards. */
  const water = new Set();
  pivot.traverse((o) => {
    if (!o.isMesh || !o.material.transparent || !o.material.map) return;
    if (boxOf(o).getSize(new THREE.Vector3()).y > 3) water.add(o.material.map);
  });
  water.forEach((map) => { map.wrapS = map.wrapT = THREE.RepeatWrapping; map.needsUpdate = true; });

  /* Walls: one set of materials per side, so each side can fade on its own. */
  const sides = { N: [0, -1], S: [0, 1], W: [-1, 0], E: [1, 0] };
  const fade = { N: [], S: [], W: [], E: [] };
  const copies = new Map();
  for (const part of group('ToweringNatureWallsXL')) {
    const c = centre(part);
    const side = Math.abs(c.x) >= Math.abs(c.z) ? (c.x > 0 ? 'E' : 'W') : (c.z > 0 ? 'S' : 'N');
    part.traverse((o) => {
      if (!o.isMesh) return;
      const key = side + o.material.uuid;
      if (!copies.has(key)) {
        const m = o.material.clone();
        m.userData = { cachedTextures: true, full: m.opacity };
        m.transparent = true;
        copies.set(key, m);
        fade[side].push(m);
      }
      o.material = copies.get(key);
      o.userData.cachedMaterial = false;
    });
  }

  // A tiny invisible object that tells us where the camera is.
  let camera = null;
  const probe = new THREE.Mesh(new THREE.BoxGeometry(0.01, 0.01, 0.01), new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: false }));
  probe.frustumCulled = false;
  probe.onBeforeRender = (_r, _s, cam) => { camera = cam; };
  res.group.add(probe);

  // The ceiling lamp squares would float in the sky here.
  res.group.children.forEach((o) => {
    if (o.isMesh && o.geometry.type === 'PlaneGeometry' && o.geometry.parameters.width === 1.1) o.visible = false;
  });

  addStairs(pivot, res, boxOf);

  const camPos = new THREE.Vector3();
  const look = new THREE.Vector3();
  const amount = { N: 1, S: 1, W: 1, E: 1 };
  let last = 0;
  res.anim.push((tm) => {
    const dt = Math.min(0.1, Math.max(0, tm - last));
    last = tm;
    for (const m of monkeys) {
      m.h.rotation.z = Math.sin(tm * m.speed + m.phase) * 0.45;
      m.h.rotation.x = Math.sin(tm * m.speed * 0.7 + m.phase) * 0.12;
    }
    for (const f of fish) {
      const a = tm * f.speed + f.phase;
      f.h.position.set(f.start.x + Math.cos(a) * f.r, f.start.y, f.start.z + Math.sin(a) * f.r);
      // direction of travel around the loop, plus a little tail wiggle
      const way = Math.atan2(-Math.sin(a) * f.speed, Math.cos(a) * f.speed);
      f.h.rotation.y = way - f.heading + Math.sin(tm * 9 + f.phase) * 0.18;
    }
    water.forEach((map) => { map.offset.y = (tm * 0.35) % 1; });

    if (!camera) return;
    camera.getWorldPosition(camPos);
    camera.getWorldDirection(look);
    for (const [name, [nx, nz]] of Object.entries(sides)) {
      const nearThisSide = camPos.x * nx + camPos.z * nz > 9;     // camera is at, in or behind this wall
      const lookingAtIt = look.x * nx + look.z * nz > 0.5;
      const goal = nearThisSide && !lookingAtIt ? 0.12 : 1;
      amount[name] += (goal - amount[name]) * (1 - Math.exp(-dt * 8));
      for (const m of fade[name]) {
        m.opacity = m.userData.full * amount[name];
        m.depthWrite = amount[name] > 0.95;
      }
    }
  });
}

/* The winding stairs: walk up them, stand on the summit, walk back down. No falling off the side. */
function addStairs(pivot, res, boxOf) {
  const steps = [];
  for (const o of pivot.getObjectByName('MonumentalCentralRockXL')?.children ?? []) {
    const b = boxOf(o);
    const s = b.getSize(new THREE.Vector3());
    if (s.x > 3 && s.x < 3.7 && s.y > 0.3 && s.y < 0.55) {
      const c = b.getCenter(new THREE.Vector3());
      steps.push({ x: c.x, z: c.z, y: b.max.y });
    }
  }
  if (!steps.length) return;
  steps.sort((a, b) => a.y - b.y);
  const summit = { x: 0, z: -1.8, r: 3.2, y: steps[steps.length - 1].y };
  const path = [{ x: steps[0].x - 0.3, z: steps[0].z + 1.6, y: 0 }, ...steps];

  const onStairs = (x, z, y) => {
    let best = null;
    for (let i = 0; i < path.length - 1; i++) {
      const a = path[i];
      const b = path[i + 1];
      const dx = b.x - a.x;
      const dz = b.z - a.z;
      const t = THREE.MathUtils.clamp(((x - a.x) * dx + (z - a.z) * dz) / (dx * dx + dz * dz || 1), 0, 1);
      const d = Math.hypot(x - a.x - dx * t, z - a.z - dz * t);
      const h = a.y + (b.y - a.y) * t;
      if (d < 1.2 && Math.abs(h - y) <= 0.7 && (!best || d < best.d)) best = { d, h };
    }
    return best;
  };
  const onSummit = (x, z, y) => y > summit.y - 0.7 && Math.hypot(x - summit.x, z - summit.z) < summit.r;

  const floorGround = res.groundY;
  res.groundY = (x, z, y) => {
    const s = onStairs(x, z, y);
    if (s && s.d < 0.8) return s.h;                  // the stairs win at the edge of the summit, so you can walk down
    if (onSummit(x, z, y)) return summit.y;
    return s ? s.h : floorGround(x, z, y);
  };
  const floorWalk = res.footprint.walkable;
  res.footprint.walkable = (x, z, r = 0.5, y = 0) => {
    if (y > 0.45) return onSummit(x, z, y) || !!onStairs(x, z, y);
    if (onStairs(x, z, y)) return true;
    return Math.hypot(x, z + 1.2) > 5.8 + r && floorWalk(x, z, r, y);      // the big rock in the middle
  };
}
