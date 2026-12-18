"""Station and ride update.
- The station stands with its doors facing the mall entrance. The trains come from the north.
- The platform is only the raised slab (0.88 m high). The track stays at ground level.
- Prambanan: the motorcycle drives over the grounds (solid temples and station), and a second visitor can ride along.
Run from the museum folder:  python3 station-ride.py   (safe to run again, makes .bak copies)"""
import copy, json, os, shutil, sys

ROOMS_JS, MAIN_JS, ROOMS_JSON = 'js/rooms.js', 'js/main.js', 'data/rooms.json'

MALL_TRAIN = {"model": "models/yogyakarta_station.glb", "x": 68.5, "z": 0, "ry": -1.5708, "doorsOpen": True,
              "slide": {"from": -40, "to": 0, "exit": 40, "start": 1.5, "duration": 5,
                        "leaveDuration": 3, "waitForX": 56},
              "deck": {"x": 66.85, "z": 0, "w": 3.8, "d": 14.2, "y": 0.88}}
MALL_BOARD = {"x": 68.1, "z": 1.65, "radius": 1.0, "to": "prambanan",
              "spawn": {"x": 1.65, "z": 32.5, "y": 0.88, "yaw": 0}}
MALL_RAMP = {"axis": "x", "x0": 61.9, "x1": 64.95, "z": 0, "w": 14.2, "from": 0, "to": 0.88, "color": "#8c8478"}

PRAMBANAN = {
    "id": "prambanan", "name": "Prambanan", "height": 15,
    "outline": [[-36, -52], [36, -52], [36, 36], [-36, 36]],
    "theme": {"wall": "#e2d6bd", "ceiling": "#f1e9d6", "floor": "#7a6e5c", "light": "#ffd9a0",
              "ambient": 0.9, "roomLight": 26, "spot": 18, "objectSpot": 24, "dust": 0, "background": "#1f1c18"},
    "drive": {"x": [-34, 34], "z": [-50, 25], "solid": True},
    "rocks": [
        {"x": 0, "z": -18, "w": 60, "d": 60, "top": 14},        # the temples: solid, you drive round them on the grounds
        {"x": 0, "z": 28.3, "w": 19.8, "d": 2.9, "top": 4.5},   # the train on its track
    ],
    "objects": [
        {"model": "models/prambanan.glb", "title": "Prambanan", "x": 0, "z": -18, "y": 0,
         "noPlinth": True, "length": 62, "ry": 0},
        {"model": "models/mbk_booster.glb", "title": "Motorcycle", "x": -14, "z": 20, "y": 0,
         "noPlinth": True, "length": 2.4, "ry": 3.14159, "drive": True, "id": "prambanan-bike", "seats": 2},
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

TRY_ENTER = """function tryEnterKart(item) {
  const rec = current?.res.vehicles.find((v) => v.item === item);
  if (!rec || driving || ridingAlong) return;
  if (rec.remote?.gone) { flashRoomName('This one is gone', 1500); return; }
  const s = player.state;
  if (Math.hypot(s.x - rec.x, s.z - rec.z) > 3.5) { flashRoomName('Walk closer to get in', 1500); return; }
  if (rec.occupiedBy && rec.occupiedBy !== multi.identity()) { rideAlong(rec); return; }   // someone drives: sit behind if there is a seat
  driving = rec;
  multi.sendObject(kartState(rec, multi.identity()));
  avatar.setShown(false);
  kartHud.hidden = false;
}

/* Sits on the back of a vehicle someone else drives. Your position follows the vehicle until you get off. */
function rideAlong(rec) {
  if ((rec.item.seats ?? 1) < 2) { flashRoomName('Someone is driving this one', 1500); return; }
  if (rec.passenger && rec.passenger !== multi.identity()) { flashRoomName('Both seats are taken', 1500); return; }
  ridingAlong = rec;
  multi.sendObject({ ...kartState(rec, rec.occupiedBy), passenger: multi.identity() });
  kartHud.hidden = false;
  flashRoomName('Riding along. E to get off', 2000);
}

/* While you ride along, you sit where the vehicle is. If the driver gets off, you get off too. */
function followRide() {
  const v = ridingAlong;
  if (!v.occupiedBy) { rideOff(); return; }
  Object.assign(player.state, { x: v.x, z: v.z, y: v.y, yaw: v.yaw });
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


def fail(msg):
    sys.exit(f'Stopped: {msg} Nothing was changed.')


def ensure(text, present, old, new, label):
    if present in text:
        return text
    found = text.count(old)
    if found != 1:
        fail(f'the text for "{label}" was found {found} times.')
    return text.replace(old, new)


def swap_function(text, name, new_block, label):
    if new_block in text:
        return text
    marker = f'\nfunction {name}('
    if text.count(marker) != 1:
        fail(f'function {name} was found {text.count(marker)} times.')
    start = text.index(marker) + 1
    end = text.index('\n}\n', start) + 3
    return text[:start] + new_block + text[end:]


def fix_mall(mall):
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

    # rooms.js: objects that drive do not block their own start
    rooms = ensure(rooms, 'filter((o) => !o.drive)',
                   "    ...(data.objects ?? []).map((o) => ({ x: o.x, z: o.z, w: o.base?.w ?? 1.4, d: o.base?.d ?? 1.4 })),",
                   "    ...(data.objects ?? []).filter((o) => !o.drive).map((o) => ({ x: o.x, z: o.z, w: o.base?.w ?? 1.4, d: o.base?.d ?? 1.4 })),",
                   'object blockers')

    # main.js
    main_js = ensure(main_js, 'let ridingAlong', "let driving = null;",
                     "let driving = null;\nlet ridingAlong = null;   // the vehicle you ride along on as a passenger", 'declare ridingAlong')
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
    main_js = ensure(main_js, 'area.solid && !res.footprint.walkable',
                     "  if (!inRect && !inRing) { v.x = px; v.z = pz; v.speed = 0; }   // the kart stops at the edge of the track",
                     "  if (!inRect && !inRing || (area.solid && !res.footprint.walkable(v.x, v.z, 0.6, v.y))) { v.x = px; v.z = pz; v.speed = 0; }   // the kart stops at the edge of the track, or at a solid object",
                     'drive edge')
    main_js = ensure(main_js, 'if (v === driving && o.driver === multi.identity()) v.passenger',
                     "    if (v) { v.remote = o; return; }",
                     "    if (v) {\n      v.remote = o;\n      if (v === driving && o.driver === multi.identity()) v.passenger = o.passenger ?? null;\n      return;\n    }",
                     'passenger from driver')
    main_js = ensure(main_js, 'v.occupiedBy = o.driver ?? null;\n    v.passenger',
                     "    v.occupiedBy = o.driver ?? null;",
                     "    v.occupiedBy = o.driver ?? null;\n    v.passenger = o.passenger ?? null;", 'passenger in world sync')
    main_js = swap_function(main_js, 'tryEnterKart', TRY_ENTER, 'tryEnterKart')
    main_js = swap_function(main_js, 'exitKart', EXIT_KART, 'exitKart')
    main_js = swap_function(main_js, 'kartState', KART_STATE, 'kartState')

    # rooms.json
    mall = next((r for r in data['rooms'] if r['id'] == 'mall'), None)
    if mall is None:
        fail('no mall room in rooms.json.')
    fix_mall(mall)
    data['rooms'] = [r for r in data['rooms'] if r['id'] != 'prambanan'] + [copy.deepcopy(PRAMBANAN)]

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
