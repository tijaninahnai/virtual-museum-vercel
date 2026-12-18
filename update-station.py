"""Station v3: the train stands inside the mall (east end), it arrives when you walk past x 56,
you board, the doors shut, it rolls away, and the screen goes black into Prambanan.
Prambanan: temple to the north, the motorcycle near the arrival, drivable in its own area.
Run from the museum folder:  python3 update-station.py   (safe to run again, makes .bak copies)"""
import copy, json, os, shutil, sys

ROOMS_JS, MAIN_JS, ROOMS_JSON = 'js/rooms.js', 'js/main.js', 'data/rooms.json'

BOARD_JS = """  if (data.board) res.doors.push({          // a doorway into the train: it only works once the train has stopped
    to: data.board.to, spawn: data.board.spawn, radius: data.board.radius ?? 1, board: true,
    trigger: { x: data.board.x, z: data.board.z },
  });
  if (data.train) addTrain(data.train, ctx);
"""

ADD_TRAIN = """/* The station train. It rolls in when the visitor reaches waitForX (or when the room opens), stops at the platform,
   and its doors shut as the visitor boards. Then it rolls away and the room changes. With openOnArrival the doors
   open as soon as it is there. The fixed station parts are merged into one mesh per material (fewer draw calls). */
function addTrain(t, { res, pending }) {
  res.trainArrived = !t.slide;
  res.trainCanLeave = !!t.slide;
  pending.push(loadModel(t.model).then((gltf) => {
    const station = gltf.scene;
    station.position.set(t.x ?? 0, 0, t.z ?? 0);
    station.rotation.y = t.ry ?? 0;
    res.group.add(station);
    mergeStatic(station);
    const train = station.getObjectByName('CommuterTrain');
    const trainX = train ? train.position.x : 0;

    // Each door pair (L and R with the same number) slides to the middle of the pair when it is shut.
    const pairs = {};
    station.traverse((o) => {
      const m = /^train_door_([LR])_(\\d+)$/.exec(o.name || '');
      if (m) (pairs[m[2]] ??= {})[m[1]] = o;
    });
    const doors = [];
    for (const pair of Object.values(pairs)) {
      if (!pair.L || !pair.R) continue;
      const shut = (pair.L.position.x + pair.R.position.x) / 2;
      doors.push({ node: pair.L, x0: pair.L.position.x, shut }, { node: pair.R, x0: pair.R.position.x, shut });
    }

    const open = t.doorsOpen === false ? 0 : 1;
    const state = { open, target: t.openOnArrival ? 1 : open, last: null, arriveAt: null,
      departRequested: false, departAt: null, departDone: false };
    res.train = state;
    res.anim.push((tm) => {
      if (t.slide && train) {
        if (state.departRequested && state.departAt === null) state.departAt = tm;
        if (state.departAt !== null) {                                   // leaves: accelerates and rolls away
          const u = THREE.MathUtils.clamp((tm - state.departAt) / (t.slide.leaveDuration ?? 3), 0, 1);
          train.position.x = trainX + t.slide.to + (t.slide.exit - t.slide.to) * u * u;
          state.departDone = u >= 1;
        } else {                                                         // arrives: slows down as it stops
          if (state.arriveAt === null && (t.slide.waitForX === undefined || res.visitorX > t.slide.waitForX)) {
            state.arriveAt = t.slide.waitForX === undefined
              ? res.bornAt + (t.slide.start ?? 0)
              : tm + (t.slide.start ?? 0);
          }
          const u = state.arriveAt === null ? 0 : THREE.MathUtils.clamp((tm - state.arriveAt) / t.slide.duration, 0, 1);
          const e = 1 - Math.pow(1 - u, 3);
          train.position.x = trainX + t.slide.from + (t.slide.to - t.slide.from) * e;
          res.trainArrived = u >= 1;
        }
      }
      const dt = state.last === null ? 0 : Math.min(0.1, tm - state.last);
      state.last = tm;
      state.open += (state.target - state.open) * (1 - Math.exp(-dt * 3.5));   // smooth, frame-rate independent
      const s = state.open * state.open * (3 - 2 * state.open);                  // ease in and out
      for (const d of doors) d.node.position.x = d.x0 + (d.shut - d.x0) * (1 - s);
    });
  }).catch((err) => {
    res.trainArrived = true;                       // without the model the platform still works
    console.warn(`Could not load train ${t.model}:`, err);
  }));
}

/* True when a mesh belongs to the train (below its node), so it is not merged with the fixed parts. */
function insideTrain(o, root) {
  for (let n = o; n && n !== root; n = n.parent) if (n.name === 'CommuterTrain') return true;
  return false;
}

/* Merges the fixed parts of a station (track, platform, tunnels, canopy) into one mesh per material.
   Meshes that cannot be merged (different attributes) stay as they are. */
function mergeStatic(root) {
  root.updateMatrixWorld(true);
  const inv = new THREE.Matrix4().copy(root.matrixWorld).invert();
  const byMaterial = new Map();
  root.traverse((o) => {
    if (!o.isMesh || Array.isArray(o.material) || insideTrain(o, root)) return;
    if (!byMaterial.has(o.material)) byMaterial.set(o.material, []);
    byMaterial.get(o.material).push(o);
  });
  const rel = new THREE.Matrix4();
  for (const [mat, meshes] of byMaterial) {
    if (meshes.length < 2) continue;
    const geos = meshes.map((o) => {
      rel.multiplyMatrices(inv, o.matrixWorld);
      const g = o.geometry.clone().applyMatrix4(rel);
      return g.index ? g.toNonIndexed() : g;
    });
    const merged = mergeGeometries(geos, false);
    if (!merged) continue;
    for (const o of meshes) o.parent.remove(o);
    root.add(new THREE.Mesh(merged, mat));
  }
}

"""

OPEN_DOOR_NEW = """  else if (d.open) {                       // an open doorway: two posts and the sign, nothing across the gap
    const postMat = new THREE.MeshStandardMaterial({ color: 0x3a3028, roughness: 0.5 });
    for (const sx of [-0.95, 0.95]) {
      const post = new THREE.Mesh(new THREE.BoxGeometry(0.1, 3.1, 0.12), postMat);
      post.position.set(sx, 1.55, 0.04);
      g.add(post);
    }
    g.add(sign);
  } else g.add(frame, opening, sign);"""

CLOSE_TRAINS = """/* Boarding: the train doors shut, the train rolls away, and only then does the screen go black. */
async function closeTrainDoors(res) {
  if (!res.train || !res.trainCanLeave) return;
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  res.train.target = 0;
  for (let i = 0; i < 40 && res.train.open > 0.02; i++) await wait(50);
  res.train.departRequested = true;
  for (let i = 0; i < 120 && !res.train.departDone; i++) await wait(50);
}
"""

CHEESE = {"model": "models/cheesecake_store.glb", "title": "Cheesecake store",
          "x": 60, "z": -7.9, "y": 0, "noPlinth": True, "height": 3.5, "ry": 1.5708}
MALL_TRAIN = {"model": "models/yogyakarta_station.glb", "x": 72, "z": 0, "doorsOpen": True,
              "slide": {"from": 40, "to": 0, "exit": 40, "start": 1.5, "duration": 5,
                        "leaveDuration": 3, "waitForX": 56},
              "deck": {"x": 72, "z": 0.05, "w": 14.2, "d": 6.5, "y": 0.88}}
MALL_BOARD = {"x": 73.65, "z": 0.4, "radius": 1.0, "to": "prambanan",
              "spawn": {"x": 1.65, "z": 28.8, "y": 0.88, "yaw": 3.1416}}
MALL_RAMP = {"axis": "x", "x0": 61.9, "x1": 64.9, "z": 1.65, "w": 3, "from": 0, "to": 0.88, "color": "#8c8478"}
PRAMBANAN = {
    "id": "prambanan", "name": "Prambanan", "height": 15,
    "outline": [[-36, -52], [36, -52], [36, 36], [-36, 36]],
    "theme": {"wall": "#e2d6bd", "ceiling": "#f1e9d6", "floor": "#7a6e5c", "light": "#ffd9a0",
              "ambient": 0.9, "roomLight": 26, "spot": 18, "objectSpot": 24, "dust": 0, "background": "#1f1c18"},
    "drive": {"x": [-34, -10], "z": [14, 35]},
    "objects": [
        {"model": "models/prambanan.glb", "title": "Prambanan", "x": 0, "z": -18, "y": 0,
         "noPlinth": True, "length": 62, "ry": 0},
        {"model": "models/mbk_booster.glb", "title": "Motorcycle", "x": -12, "z": 26, "y": 0,
         "noPlinth": True, "length": 2.4, "ry": 3.14159, "drive": True, "id": "prambanan-bike"},
    ],
    "train": {"model": "models/prambanan_station.glb", "x": 0, "z": 30, "doorsOpen": False,
              "openOnArrival": True, "deck": {"x": 0, "z": 30.05, "w": 14.2, "d": 6.5, "y": 0.88}},
    "ramps": [{"axis": "x", "x0": -10.1, "x1": -7.1, "z": 30.05, "w": 6.5, "from": 0, "to": 0.88, "color": "#7a6e5c"}],
    "spawn": {"x": 1.65, "z": 28.8, "y": 0.88, "yaw": 3.1416},
    "doors": [{"x": 25, "z": 36, "to": "mall", "label": "Mall", "open": True,
               "spawn": {"x": 68, "z": 0.4, "y": 0.88, "yaw": 1.5708}}],
    "frames": [
        {"x": -35.6, "y": 2.2, "z": -30, "ry": 1.5708, "w": 1.6},
        {"x": -35.6, "y": 2.2, "z": -12, "ry": 1.5708, "w": 1.6},
        {"x": -35.6, "y": 2.2, "z": 6, "ry": 1.5708, "w": 1.6},
        {"x": 35.6, "y": 2.2, "z": -30, "ry": -1.5708, "w": 1.6},
        {"x": 35.6, "y": 2.2, "z": -12, "ry": -1.5708, "w": 1.6},
        {"x": 35.6, "y": 2.2, "z": 6, "ry": -1.5708, "w": 1.6},
    ],
}


def fail(msg):
    sys.exit(f'Stopped: {msg} Nothing was changed.')


def ensure(text, present, old, new, label):
    """Puts new in place of old, unless it is already there."""
    if present in text:
        return text
    found = text.count(old)
    if found != 1:
        fail(f'the text for "{label}" was found {found} times.')
    return text.replace(old, new)


def fix_mall(mall):
    pts = mall['outline']
    if [64, -12] in pts and [64, 12] in pts:               # widen the east end to x 88: the station platform lives here
        mall['outline'] = [[88 if p[0] == 64 else p[0], p[1]] for p in pts]
    elif not ([88, -12] in pts and [88, 12] in pts):
        fail('the mall outline is not as expected.')
    mall['doors'] = [d for d in mall['doors'] if d.get('to') != 'station']
    mall['objects'] = [o for o in mall['objects'] if 'yogyakarta' not in o.get('model', '')]
    if not any(o.get('title') == 'Cheesecake store' for o in mall['objects']):
        mall['objects'].append(copy.deepcopy(CHEESE))
    mall['train'] = copy.deepcopy(MALL_TRAIN)
    mall['board'] = copy.deepcopy(MALL_BOARD)
    mall['ramps'] = [copy.deepcopy(MALL_RAMP)]


def main():
    for path in (ROOMS_JS, MAIN_JS, ROOMS_JSON):
        if not os.path.exists(path):
            fail(f'{path} not found. Run this from the museum folder.')
    rooms = open(ROOMS_JS, encoding='utf-8').read()
    main_js = open(MAIN_JS, encoding='utf-8').read()
    data = json.load(open(ROOMS_JSON, encoding='utf-8'))

    # rooms.js
    rooms = ensure(rooms, 'data.train?.deck', "    ...(data.platforms ?? []),\n",
                   "    ...(data.platforms ?? []),\n    ...(data.train?.deck ? [data.train.deck] : []),\n", 'platforms')
    rooms = ensure(rooms, 'if (data.board) res.doors.push', "  (data.doors ?? []).forEach((d) => addDoor(d, ctx));\n",
                   "  (data.doors ?? []).forEach((d) => addDoor(d, ctx));\n" + BOARD_JS, 'doors')
    rooms = ensure(rooms, 'r.train?.model', "    r.environment?.model,\n",
                   "    r.environment?.model,\n    r.train?.model,\n", 'preload')
    end = rooms.find('/* A departure-board style plaque')
    if end == -1:
        fail('"/* A departure-board style plaque" not found in rooms.js.')
    start = rooms.find('/* The station train.')
    if start != -1 and start < end:
        rooms = rooms[:start] + ADD_TRAIN + rooms[end:]
    elif 'function addTrain(' not in rooms:
        rooms = rooms[:end] + ADD_TRAIN + rooms[end:]
    else:
        fail('the train code in rooms.js has an unknown layout.')
    rooms = ensure(rooms, 'else if (d.open)', "  else g.add(frame, opening, sign);", OPEN_DOOR_NEW, 'open doorway')

    # main.js
    main_js = ensure(main_js, 'boarding = false', "async function enterRoom(id, spawn) {",
                     "async function enterRoom(id, spawn, boarding = false) {", 'enterRoom')
    main_js = ensure(main_js, 'closeTrainDoors(current.res)', "    driving = null;\n    if (current) {\n      await fadeOut();",
                     "    driving = null;\n"
                     "    if (boarding && current) await closeTrainDoors(current.res);   // the train doors shut and the train leaves before the screen goes black\n"
                     "    if (current) {\n      await fadeOut();", 'boarding')
    main_js = ensure(main_js, '!d.board', "    (d) => Math.hypot(x - d.trigger.x, z - d.trigger.z) < d.radius",
                     "    (d) => (!d.board || current.res.trainArrived) && Math.hypot(x - d.trigger.x, z - d.trigger.z) < d.radius",
                     'door check')
    main_js = ensure(main_js, 'door.spawn, !!door.board', "    enterRoom(door.to, door.spawn);",
                     "    enterRoom(door.to, door.spawn, !!door.board);", 'door call')
    main_js = ensure(main_js, 'async function closeTrainDoors', "/* Walking into a doorway starts the transition. */",
                     CLOSE_TRAINS + "\n/* Walking into a doorway starts the transition. */", 'closeTrainDoors')
    main_js = ensure(main_js, 'res.visitorX', "    res.anim.forEach((fn) => fn(t, ramp));",
                     "    res.visitorX = player.state.x;\n    res.anim.forEach((fn) => fn(t, ramp));", 'visitor x')

    # rooms.json: the station room goes, the station lives in the mall, Prambanan is rebuilt
    mall = next((r for r in data['rooms'] if r['id'] == 'mall'), None)
    if mall is None:
        fail('no mall room in rooms.json.')
    fix_mall(mall)
    data['rooms'] = [r for r in data['rooms'] if r['id'] not in ('station', 'prambanan')] + [copy.deepcopy(PRAMBANAN)]

    for path in (ROOMS_JS, MAIN_JS, ROOMS_JSON):
        shutil.copy(path, path + '.bak')
    open(ROOMS_JS, 'w', encoding='utf-8').write(rooms)
    open(MAIN_JS, 'w', encoding='utf-8').write(main_js)
    with open(ROOMS_JSON, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write('\n')
    print('Done. The .bak files are the copies from before this run.')


if __name__ == '__main__':
    main()
