"""Adds the cheesecake store, the Yogyakarta station room with its train, and the Prambanan room.
Run it from the museum folder:  python3 apply-station.py
It keeps .bak copies. If a piece of text does not match exactly, it stops and changes nothing."""
import json, os, shutil, sys

ROOMS_JS = 'js/rooms.js'
MAIN_JS = 'js/main.js'
ROOMS_JSON = 'data/rooms.json'

# ---- rooms.js -------------------------------------------------------------
BOARD_JS = """  if (data.board) res.doors.push({          // a doorway into the train: it only works once the train has stopped
    to: data.board.to, spawn: data.board.spawn, radius: data.board.radius ?? 1, board: true,
    trigger: { x: data.board.x, z: data.board.z },
  });
  if (data.train) addTrain(data.train, ctx);
"""

ADD_TRAIN = """/* The station train. It rolls in when the room opens and stops at the platform. Boarding shuts its doors,
   the train rolls away, and only then does the room change. With openOnArrival the doors open as soon as it is there. */
function addTrain(t, { res, pending }) {
  res.trainArrived = !t.slide;
  res.trainCanLeave = !!t.slide;
  pending.push(loadModel(t.model).then((gltf) => {
    const station = gltf.scene;
    station.position.set(t.x ?? 0, 0, t.z ?? 0);
    station.rotation.y = t.ry ?? 0;
    res.group.add(station);
    const train = station.getObjectByName('CommuterTrain');
    const trainX = train ? train.position.x : 0;
    const doors = [];
    station.traverse((o) => {
      const m = /^train_door_([LR])_/.exec(o.name || '');
      if (m) doors.push({ node: o, side: m[1] === 'L' ? 1 : -1, x0: o.position.x });
    });
    const open = t.doorsOpen === false ? 0 : 1;
    const state = { open, target: t.openOnArrival ? 1 : open, last: null,
      departRequested: false, departAt: null, departDone: false };
    res.train = state;
    res.anim.push((tm) => {
      if (t.slide && train) {
        if (state.departRequested && state.departAt === null) state.departAt = tm;
        if (state.departAt !== null) {                                   // leaves: speeds up and rolls out
          const u = THREE.MathUtils.clamp((tm - state.departAt) / (t.slide.leaveDuration ?? 3), 0, 1);
          train.position.x = trainX + t.slide.to + (t.slide.exit - t.slide.to) * u * u;
          state.departDone = u >= 1;
        } else {                                                         // arrives: slows down as it stops
          const u = THREE.MathUtils.clamp((tm - res.bornAt - t.slide.start) / t.slide.duration, 0, 1);
          const e = 1 - Math.pow(1 - u, 3);
          train.position.x = trainX + t.slide.from + (t.slide.to - t.slide.from) * e;
          res.trainArrived = u >= 1;
        }
      }
      const dt = state.last === null ? 0 : Math.min(0.1, tm - state.last);
      state.last = tm;
      const step = Math.min(Math.abs(state.target - state.open), dt * 0.9);   // the doors take about a second
      state.open += Math.sign(state.target - state.open) * step;
      for (const d of doors) d.node.position.x = d.x0 + d.side * 0.6 * (1 - state.open);
    });
  }).catch((err) => {
    res.trainArrived = true;                       // without the model the platform still works
    console.warn(`Could not load train ${t.model}:`, err);
  }));
}
"""

# ---- main.js --------------------------------------------------------------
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

# ---- rooms.json -----------------------------------------------------------
CHEESE = {"model": "models/cheesecake_store.glb", "title": "Cheesecake store",
          "x": 60, "z": -7.9, "y": 0, "noPlinth": True, "height": 3.5, "ry": 1.5708}

MALL_TO_STATION = {"x": 64, "z": 0, "to": "station", "label": "Station",
                   "spawn": {"x": 9, "z": 2.2, "y": 0.88, "yaw": 1.5708}}

STATION = {
    "id": "station", "name": "Yogyakarta Station", "height": 7,
    "outline": [[-24, -7], [16, -7], [16, 7], [-24, 7]],
    "theme": {"wall": "#d9d3c4", "ceiling": "#eee9dc", "floor": "#6e6a62", "light": "#ffe6b8",
              "ambient": 0.9, "roomLight": 26, "spot": 16, "objectSpot": 14, "dust": 0,
              "background": "#2b3340"},
    "train": {"model": "models/yogyakarta_station.glb", "x": 0, "z": 0, "doorsOpen": True,
              "slide": {"from": -18, "to": 0, "exit": 18, "start": 1.5, "duration": 5, "leaveDuration": 3},
              "deck": {"x": 0, "z": 0.05, "w": 19.8, "d": 6.5, "y": 0.88}},
    "board": {"x": 1.65, "z": 0.4, "radius": 1.0, "to": "prambanan",
              "spawn": {"x": 1.65, "z": 28.8, "y": 0.88, "yaw": 3.1416}},
    "doors": [{"x": -24, "z": 1.5, "to": "mall", "label": "Mall",
               "spawn": {"x": 60, "z": 0, "yaw": 1.5708}}],
    "spawn": {"x": 9, "z": 2.2, "y": 0.88, "yaw": 1.5708},
    "objects": [],
}

PRAMBANAN = {
    "id": "prambanan", "name": "Prambanan", "height": 15,
    "outline": [[-36, -44], [36, -44], [36, 36], [-36, 36]],
    "theme": {"wall": "#e2d6bd", "ceiling": "#f1e9d6", "floor": "#7a6e5c", "light": "#ffd9a0",
              "ambient": 0.9, "roomLight": 26, "spot": 18, "objectSpot": 24, "dust": 0,
              "background": "#1f1c18"},
    "objects": [
        {"model": "models/prambanan.glb", "title": "Prambanan", "x": 0, "z": -8, "y": 0,
         "noPlinth": True, "length": 62, "ry": 0},
        {"model": "models/mbk_booster.glb", "title": "Motorcycle", "x": -26, "z": 26, "y": 0,
         "noPlinth": True, "length": 2.4, "ry": 1.5708},
    ],
    "train": {"model": "models/yogyakarta_station.glb", "x": 0, "z": 30, "doorsOpen": False,
              "openOnArrival": True,
              "deck": {"x": 0, "z": 30.05, "w": 19.8, "d": 6.5, "y": 0.88}},
    "spawn": {"x": 1.65, "z": 28.8, "y": 0.88, "yaw": 3.1416},
    "doors": [{"x": 25, "z": 36, "to": "station", "label": "Platform",
               "spawn": {"x": 9, "z": 2.2, "y": 0.88, "yaw": 1.5708}}],
    "frames": [
        {"x": -35.6, "y": 2.2, "z": -30, "ry": 1.5708, "w": 1.6},
        {"x": -35.6, "y": 2.2, "z": -12, "ry": 1.5708, "w": 1.6},
        {"x": -35.6, "y": 2.2, "z": 6, "ry": 1.5708, "w": 1.6},
        {"x": 35.6, "y": 2.2, "z": -30, "ry": -1.5708, "w": 1.6},
        {"x": 35.6, "y": 2.2, "z": -12, "ry": -1.5708, "w": 1.6},
        {"x": 35.6, "y": 2.2, "z": 6, "ry": -1.5708, "w": 1.6},
    ],
}


def swap(text, old, new, label):
    found = text.count(old)
    if found != 1:
        sys.exit(f'Stopped: the text for "{label}" was found {found} times. Nothing was changed.')
    return text.replace(old, new)


def main():
    for path in (ROOMS_JS, MAIN_JS, ROOMS_JSON):
        if not os.path.exists(path):
            sys.exit(f'Stopped: {path} not found. Run this from the museum folder.')

    rooms = open(ROOMS_JS, encoding='utf-8').read()
    main_js = open(MAIN_JS, encoding='utf-8').read()
    data = json.load(open(ROOMS_JSON, encoding='utf-8'))
    ids = [r['id'] for r in data['rooms']]
    if 'station' in ids or 'prambanan' in ids:
        sys.exit('Stopped: the station room is already in rooms.json. Nothing was changed.')

    rooms = swap(rooms, "    ...(data.platforms ?? []),\n",
                 "    ...(data.platforms ?? []),\n    ...(data.train?.deck ? [data.train.deck] : []),\n", 'platforms')
    rooms = swap(rooms, "  (data.doors ?? []).forEach((d) => addDoor(d, ctx));\n",
                 "  (data.doors ?? []).forEach((d) => addDoor(d, ctx));\n" + BOARD_JS, 'doors')
    rooms = swap(rooms, "    r.environment?.model,\n",
                 "    r.environment?.model,\n    r.train?.model,\n", 'preload')
    rooms = swap(rooms, "/* A departure-board style plaque hung on a wall. */",
                 ADD_TRAIN + "\n/* A departure-board style plaque hung on a wall. */", 'addTrain')

    main_js = swap(main_js, "async function enterRoom(id, spawn) {",
                   "async function enterRoom(id, spawn, boarding = false) {", 'enterRoom')
    main_js = swap(main_js, "    driving = null;\n    if (current) {\n      await fadeOut();",
                   "    driving = null;\n"
                   "    if (boarding && current) await closeTrainDoors(current.res);   // the train doors shut and the train leaves before the screen goes black\n"
                   "    if (current) {\n      await fadeOut();", 'boarding')
    main_js = swap(main_js, "    (d) => Math.hypot(x - d.trigger.x, z - d.trigger.z) < d.radius",
                   "    (d) => (!d.board || current.res.trainArrived) && Math.hypot(x - d.trigger.x, z - d.trigger.z) < d.radius",
                   'door check')
    main_js = swap(main_js, "    enterRoom(door.to, door.spawn);",
                   "    enterRoom(door.to, door.spawn, !!door.board);", 'door call')
    main_js = swap(main_js, "/* Walking into a doorway starts the transition. */",
                   CLOSE_TRAINS + "\n/* Walking into a doorway starts the transition. */", 'closeTrainDoors')

    mall = next(r for r in data['rooms'] if r['id'] == 'mall')
    mall['objects'] = [o for o in mall['objects'] if o.get('title') != 'Yogyakarta station']
    if not any(o.get('title') == 'Cheesecake store' for o in mall['objects']):
        mall['objects'].append(CHEESE)
    if not any(d.get('to') == 'station' for d in mall['doors']):
        mall['doors'].append(MALL_TO_STATION)
    data['rooms'] += [STATION, PRAMBANAN]

    for path in (ROOMS_JS, MAIN_JS, ROOMS_JSON):
        shutil.copy(path, path + '.bak')
    open(ROOMS_JS, 'w', encoding='utf-8').write(rooms)
    open(MAIN_JS, 'w', encoding='utf-8').write(main_js)
    with open(ROOMS_JSON, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write('\n')
    print('Done. Backups are the .bak files next to each changed file.')


if __name__ == '__main__':
    main()
    