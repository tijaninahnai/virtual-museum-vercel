"""Prambanan ride, final version. The motorcycle drives through the temple complex, you sit on it,
and a passenger can ride behind. Replaces the older ride code cleanly, so nothing is duplicated.
Checks everything before writing: if a check fails, nothing is changed.
Run from the museum folder:  python3 prambanan-ride.py   (safe to run again, makes .bak copies)"""
import copy, json, os, shutil, subprocess, sys, tempfile

ROOMS_JS, MAIN_JS, ROOMS_JSON = 'js/rooms.js', 'js/main.js', 'data/rooms.json'
ANCHOR = "/* The 1 m squares a model really covers, worked out from its triangles. Used for solid props. */"

SOLID_CELLS = """/* The 1 m cells a model blocks, worked out from its steep faces: walls, stair risers and slopes too steep to drive.
   Flat ground is open. Parts named causeway, plaza, medallion or puddle are walkways and never block.
   Cells inside the room's openings are cleared, so a path can run through the model. */
function solidCells(root, cell = 1, openings = []) {
  root.updateMatrixWorld(true);
  const cells = new Set();
  const skip = /causeway|plaza|medallion|puddle/i;
  const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
  const u = new THREE.Vector3(), v = new THREE.Vector3(), nrm = new THREE.Vector3();
  root.traverse((o) => {
    if (!o.isMesh || (o.name && skip.test(o.name))) return;
    const pos = o.geometry.attributes.position;
    const index = o.geometry.index;
    const count = index ? index.count : pos.count;
    for (let k = 0; k + 2 < count; k += 3) {
      const i0 = index ? index.getX(k) : k;
      const i1 = index ? index.getX(k + 1) : k + 1;
      const i2 = index ? index.getX(k + 2) : k + 2;
      a.fromBufferAttribute(pos, i0).applyMatrix4(o.matrixWorld);
      b.fromBufferAttribute(pos, i1).applyMatrix4(o.matrixWorld);
      c.fromBufferAttribute(pos, i2).applyMatrix4(o.matrixWorld);
      u.subVectors(b, a); v.subVectors(c, a); nrm.crossVectors(u, v);
      const len = nrm.length();
      if (len < 1e-9 || Math.abs(nrm.y) / len >= 0.7) continue;   // flat ground is open
      const x0 = Math.floor(Math.min(a.x, b.x, c.x) / cell), x1 = Math.floor(Math.max(a.x, b.x, c.x) / cell);
      const z0 = Math.floor(Math.min(a.z, b.z, c.z) / cell), z1 = Math.floor(Math.max(a.z, b.z, c.z) / cell);
      for (let i = x0; i <= x1; i++) {
        for (let j = z0; j <= z1; j++) {
          if (insideTriangle((i + 0.5) * cell, (j + 0.5) * cell, a, b, c)) cells.add(`${i},${j}`);
        }
      }
      for (const p of [a, b, c]) cells.add(`${Math.floor(p.x / cell)},${Math.floor(p.z / cell)}`);
    }
  });
  return [...cells].map((key) => {
    const [i, j] = key.split(',').map(Number);
    return { x: (i + 0.5) * cell, z: (j + 0.5) * cell, w: cell, d: cell };
  }).filter((c) => !openings.some((o) => c.x >= o.x[0] && c.x <= o.x[1] && c.z >= o.z[0] && c.z <= o.z[1]));
}

"""

SOLID_OLD_MOTORBIKE = """    if (item.solidMesh) {            // a solid model: its walls and roofs block walking and driving, except the openings
      const open = ctx.data.openings ?? [];
      const cells = meshCells(pivot, 1, item.solidMesh.minY ?? 0.25);
      blockers.push(...cells.filter((c) => !open.some((o) => c.x >= o.x[0] && c.x <= o.x[1] && c.z >= o.z[0] && c.z <= o.z[1])));
    }
"""
SOLID_NEW = """    if (item.solidMesh) {            // steep faces block; the walkways and the openings stay open
      blockers.push(...solidCells(pivot, 1, ctx.data.openings ?? []));
    }
"""
VEHICLE_LINE = "    if (item.drive) res.vehicles.push({ item, pivot,"
FILTER_OLD = "    ...(data.objects ?? []).map((o) => ({ x: o.x, z: o.z, w: o.base?.w ?? 1.4, d: o.base?.d ?? 1.4 })),"
FILTER_NEW = "    ...(data.objects ?? []).filter((o) => !o.drive).map((o) => ({ x: o.x, z: o.z, w: o.base?.w ?? 1.4, d: o.base?.d ?? 1.4 })),"

RIDE_BLOCK = """function tryEnterKart(item) {
  const rec = current?.res.vehicles.find((v) => v.item === item);
  if (!rec || driving || ridingAlong) return;
  if (rec.remote?.gone) { flashRoomName('This one is gone', 1500); return; }
  const s = player.state;
  if (Math.hypot(s.x - rec.x, s.z - rec.z) > 3.5) { flashRoomName('Walk closer to get in', 1500); return; }
  if (rec.occupiedBy && rec.occupiedBy !== multi.identity()) { rideAlong(rec); return; }   // someone drives: sit behind if there is a seat
  driving = rec;
  multi.sendObject(kartState(rec, multi.identity()));
  avatar.setShown(!!item.rider);   // a motorcycle rider is seen on the bike, a kart driver is not
  kartHud.hidden = false;
}

/* Sits on the back of a vehicle someone else drives. Your position follows the vehicle until you get off. */
function rideAlong(rec) {
  if ((rec.item.seats ?? 1) < 2) { flashRoomName('Someone is driving this one', 1500); return; }
  if (rec.passenger && rec.passenger !== multi.identity()) { flashRoomName('Both seats are taken', 1500); return; }
  ridingAlong = rec;
  multi.sendObject({ ...kartState(rec, rec.occupiedBy), passenger: multi.identity() });
  avatar.setShown(true);
  kartHud.hidden = false;
  flashRoomName('Riding along. E to get off', 2000);
}

/* While you ride along, you sit just behind the driver. If the driver gets off, you get off too. */
function followRide() {
  const v = ridingAlong;
  if (!v.occupiedBy) { rideOff(); return; }
  const behind = 0.5;   // the driver faces along -sin(yaw), -cos(yaw), so behind is the opposite way
  Object.assign(player.state, {
    x: v.x + Math.sin(v.yaw) * behind,
    z: v.z + Math.cos(v.yaw) * behind,
    y: v.y + 0.55,
    yaw: v.yaw,
  });
}

/* Gets off the back of the vehicle, next to it. */
function rideOff() {
  const v = ridingAlong;
  if (!v) return;
  ridingAlong = null;
  if (v.passenger === multi.identity()) multi.sendObject({ ...kartState(v, v.occupiedBy), passenger: null });
  player.place(v.x + Math.cos(v.yaw) * 1.1, v.z - Math.sin(v.yaw) * 1.1, v.yaw, current.res.groundY(v.x, v.z, v.y));
  kartHud.hidden = true;
  avatar.setShown(thirdPerson);
}

"""
RIDE_NAMES = ['tryEnterKart', 'rideAlong', 'followRide', 'rideOff']

EXIT_KART = """function exitKart() {
  if (ridingAlong) { rideOff(); return; }
  const v = driving;
  if (!v) return;
  const rx = Math.cos(v.yaw);      // the right-hand side of the vehicle
  const rz = -Math.sin(v.yaw);
  const side = Math.abs(v.z + rz * 1.1) <= 1.2 ? 1 : -1;
  const ex = v.x + side * rx * 1.1;
  const ez = v.z + side * rz * 1.1;
  v.passenger = null;
  multi.sendObject(kartState(v, null));
  player.place(ex, ez, v.yaw, current.res.groundY(ex, ez, v.y));
  driving = null;
  kartHud.hidden = true;
  avatar.setShown(thirdPerson);
}
"""
KART_STATE = """function kartState(v, driver) {
  return {
    kind: 'kart', id: v.item.id, model: v.item.model, title: v.item.title, length: v.item.length,
    x: v.x, y: v.y, z: v.z, yaw: v.yaw, driver, passenger: v.passenger ?? null,
  };
}
"""

PRAMBANAN = {
    "id": "prambanan", "name": "Prambanan", "height": 15,
    "outline": [[-36, -52], [36, -52], [36, 36], [-36, 36]],
    "theme": {"wall": "#e2d6bd", "ceiling": "#f1e9d6", "floor": "#7a6e5c", "light": "#ffd9a0",
              "ambient": 0.9, "roomLight": 26, "spot": 18, "objectSpot": 24, "dust": 0, "background": "#1f1c18"},
    "drive": {"x": [-34, 34], "z": [-50, 25], "solid": True},
    "rocks": [{"x": 0, "z": 28.3, "w": 19.8, "d": 2.9, "top": 4.5}],   # the train on its track
    "openings": [
        {"x": [-2.2, 2.2], "z": [-25.5, -17.5]},     # the jungle causeway, north of the medallion
        {"x": [-11.3, -2.9], "z": [-15.2, -9.5]},    # the cemetery causeway, west
        {"x": [2.9, 11.3], "z": [-15.2, -9.5]},      # the tourist causeway, east
        {"x": [-4.8, 4.8], "z": [-18.8, -8.8]},      # the medallion, the centre plaza
    ],
    "objects": [
        {"model": "models/prambanan.glb", "title": "Prambanan", "x": 0, "z": -18, "y": 0,
         "noPlinth": True, "length": 62, "ry": 0, "solidMesh": True},
        {"model": "models/mbk_booster.glb", "title": "Motorcycle", "x": -14, "z": 20, "y": 0,
         "noPlinth": True, "length": 2.4, "ry": 3.14159, "drive": True, "id": "prambanan-bike",
         "seats": 2, "rider": True},
    ],
    "train": {"model": "models/prambanan_station.glb", "x": 0, "z": 30, "ry": 0, "doorsOpen": False,
              "openOnArrival": True, "deck": {"x": 0, "z": 31.65, "w": 14.2, "d": 3.8, "y": 0.88}},
    "ramps": [{"axis": "x", "x0": -10.1, "x1": -7.1, "z": 31.65, "w": 3.8, "from": 0, "to": 0.88, "color": "#7a6e5c"}],
    "spawn": {"x": 1.65, "z": 32.5, "y": 0.88, "yaw": 0},
    "doors": [{"x": 25, "z": 36, "to": "mall", "label": "Mall", "open": True,
               "spawn": {"x": 66.85, "z": 3, "y": 0.88, "yaw": 1.5708}}],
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
    if present in text:
        return text
    found = text.count(old)
    if found != 1:
        fail(f'the text for "{label}" was found {found} times.')
    return text.replace(old, new)


def remove_functions(text, names):
    for name in names:
        marker = f'\nfunction {name}('
        while marker in text:
            s = text.index(marker) + 1
            e = text.index('\n}\n', s) + 3
            text = text[:s] + text[e:]
    return text


def keep_first_line(text, prefix):
    out, seen = [], False
    for line in text.split('\n'):
        if line.startswith(prefix):
            if seen:
                continue
            seen = True
        out.append(line)
    return '\n'.join(out)


def replace_function(text, name, new_block):
    if new_block in text:
        return text
    marker = f'\nfunction {name}('
    if text.count(marker) != 1:
        fail(f'function {name} was found {text.count(marker)} times.')
    s = text.index(marker) + 1
    e = text.index('\n}\n', s) + 3
    return text[:s] + new_block + text[e:]


def js_ok(text, label):
    """Syntax check of JavaScript text, when node is available. Returns True when it passes."""
    if shutil.which('node') is None:
        return True
    with tempfile.NamedTemporaryFile('w', suffix='.mjs', delete=False, encoding='utf-8') as f:
        f.write(text)
        path = f.name
    try:
        result = subprocess.run(['node', '--check', path], capture_output=True, text=True)
    finally:
        os.unlink(path)
    if result.returncode != 0:
        print(result.stderr.strip().splitlines()[-1] if result.stderr else '')
        fail(f'the new {label} has a syntax error.')
    return True


def main():
    for path in (ROOMS_JS, MAIN_JS, ROOMS_JSON):
        if not os.path.exists(path):
            fail(f'{path} not found. Run this from the museum folder.')
    rooms = open(ROOMS_JS, encoding='utf-8').read()
    main_js = open(MAIN_JS, encoding='utf-8').read()
    data = json.load(open(ROOMS_JSON, encoding='utf-8'))

    # rooms.js: solid models from their steep faces, and driving objects do not block their own start
    if 'function solidCells(' not in rooms:
        rooms = ensure(rooms, 'function solidCells(', ANCHOR, SOLID_CELLS + ANCHOR, 'solid cells')
    if 'solidCells(pivot' not in rooms:
        if rooms.count(SOLID_OLD_MOTORBIKE) == 1:
            rooms = rooms.replace(SOLID_OLD_MOTORBIKE, SOLID_NEW)
        else:
            rooms = ensure(rooms, 'solidCells(pivot', VEHICLE_LINE, SOLID_NEW + VEHICLE_LINE, 'solid model')
    rooms = ensure(rooms, 'filter((o) => !o.drive)', FILTER_OLD, FILTER_NEW, 'object blockers')

    # main.js: one copy of each ride function, then the small hooks
    if 'let ridingAlong' not in main_js:
        main_js = ensure(main_js, 'let ridingAlong', 'let driving = null;',
                         'let driving = null;\nlet ridingAlong = null;   // the vehicle you ride along on as a passenger', 'declare')
    ride_ok = RIDE_BLOCK in main_js and all(main_js.count(f'\nfunction {n}(') == 1 for n in RIDE_NAMES)
    if not ride_ok:                              # remove every copy (old or doubled), then put exactly one back
        main_js = remove_functions(main_js, RIDE_NAMES)
        if main_js.count('\nfunction drive(') != 1:
            fail('function drive was found a different number of times in main.js.')
        main_js = main_js.replace('\nfunction drive(', '\n' + RIDE_BLOCK + 'function drive(', 1)
    main_js = keep_first_line(main_js, 'let ridingAlong')   # the declaration may only be there once
    main_js = replace_function(main_js, 'exitKart', EXIT_KART)
    main_js = replace_function(main_js, 'kartState', KART_STATE)
    main_js = ensure(main_js, '!driving && !ridingAlong',
                     "    const free = !busy && !viewer.isOpen() && !driving && !scopeOn && !(startScreen && startScreen.isOpen());",
                     "    const free = !busy && !viewer.isOpen() && !driving && !ridingAlong && !scopeOn && !(startScreen && startScreen.isOpen());",
                     'free')
    main_js = ensure(main_js, 'followRide();', "    if (driving) drive(dt);",
                     "    if (ridingAlong) followRide();\n    if (driving) drive(dt);", 'follow')
    main_js = ensure(main_js, '(driving || ridingAlong)',
                     "addEventListener('keydown', (e) => { if (driving && e.key.toLowerCase() === 'e') exitKart(); });",
                     "addEventListener('keydown', (e) => { if ((driving || ridingAlong) && e.key.toLowerCase() === 'e') exitKart(); });",
                     'E key')
    main_js = ensure(main_js, 'area.solid && !res.footprint',
                     "  if (!inRect && !inRing) { v.x = px; v.z = pz; v.speed = 0; }   // the kart stops at the edge of the track",
                     "  if (!inRect && !inRing || (area.solid && !res.footprint.walkable(v.x, v.z, 0.6, v.y))) { v.x = px; v.z = pz; v.speed = 0; }   // the kart stops at the edge of the track, or at a solid object",
                     'drive edge')
    main_js = ensure(main_js, 'v.passenger = o.passenger', "    if (v) { v.remote = o; return; }",
                     "    if (v) {\n      v.remote = o;\n      if (v === driving && o.driver === multi.identity()) v.passenger = o.passenger ?? null;\n      return;\n    }",
                     'passenger from driver')
    main_js = ensure(main_js, 'v.occupiedBy = o.driver ?? null;\n    v.passenger', "    v.occupiedBy = o.driver ?? null;",
                     "    v.occupiedBy = o.driver ?? null;\n    v.passenger = o.passenger ?? null;", 'passenger in world sync')
    main_js = ensure(main_js, 'const seat = v.item.rider', "  Object.assign(player.state, { x: v.x, z: v.z, yaw: v.yaw, y: v.y });",
                     "  const seat = v.item.rider ? 0.55 : 0;   // a rider sits higher on the bike\n"
                     "  Object.assign(player.state, { x: v.x, z: v.z, yaw: v.yaw, y: v.y + seat });", 'seat height')

    # rooms.json: the Prambanan room in its final form (the mall and the rest stay as they are)
    data['rooms'] = [r for r in data['rooms'] if r['id'] != 'prambanan'] + [copy.deepcopy(PRAMBANAN)]

    js_ok(rooms, 'rooms.js')
    js_ok(main_js, 'main.js')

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
