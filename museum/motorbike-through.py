"""The motorcycle drives through Prambanan. The temple's own walls block it (from the model), except the
openings listed in rooms.json. You sit on the bike (you are visible on it), and a passenger sits behind.
Run from the museum folder:  python3 motorbike-through.py   (safe to run again, makes .bak copies)"""
import copy, json, os, shutil, sys

ROOMS_JS, MAIN_JS, ROOMS_JSON = 'js/rooms.js', 'js/main.js', 'data/rooms.json'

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

SOLID_BLOCK = """    if (item.solidMesh) {            // a solid model: its walls and roofs block walking and driving, except the openings
      const open = ctx.data.openings ?? [];
      const cells = meshCells(pivot, 1, item.solidMesh.minY ?? 0.25);
      blockers.push(...cells.filter((c) => !open.some((o) => c.x >= o.x[0] && c.x <= o.x[1] && c.z >= o.z[0] && c.z <= o.z[1])));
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


def swap_range(text, first, last, new_block, label):
    if new_block in text:
        return text
    s_marker, e_marker = f'\nfunction {first}(', f'\nfunction {last}('
    if text.count(s_marker) != 1 or text.count(e_marker) != 1:
        fail(f'functions {first} to {last} were not found once each.')
    s = text.index(s_marker) + 1
    e = text.index('\n}\n', text.index(e_marker)) + 3
    return text[:s] + new_block + text[e:]


def main():
    for path in (ROOMS_JS, MAIN_JS, ROOMS_JSON):
        if not os.path.exists(path):
            fail(f'{path} not found. Run this from the museum folder.')
    rooms = open(ROOMS_JS, encoding='utf-8').read()
    main_js = open(MAIN_JS, encoding='utf-8').read()
    data = json.load(open(ROOMS_JSON, encoding='utf-8'))

    # rooms.js: a solid model blocks from its own walls
    rooms = ensure(rooms, 'minY = 0)', "function meshCells(root, cell = 1) {",
                   "function meshCells(root, cell = 1, minY = 0) {", 'meshCells signature')
    rooms = ensure(rooms, 'a.y >= minY', "      cells.add(`${Math.floor(a.x / cell)},${Math.floor(a.z / cell)}`);",
                   "      if (a.y >= minY) cells.add(`${Math.floor(a.x / cell)},${Math.floor(a.z / cell)}`);", 'mesh vertices')
    rooms = ensure(rooms, 'Math.max(a.y, b.y, c.y) < minY',
                   "      c.fromBufferAttribute(pos, i2).applyMatrix4(o.matrixWorld);",
                   "      c.fromBufferAttribute(pos, i2).applyMatrix4(o.matrixWorld);\n      if (Math.max(a.y, b.y, c.y) < minY) continue;   // ground-level triangles do not block", 'mesh triangles')
    rooms = ensure(rooms, 'item.solidMesh', "    if (item.drive) res.vehicles.push({ item, pivot,",
                   SOLID_BLOCK + "    if (item.drive) res.vehicles.push({ item, pivot,", 'solid model')

    # main.js: you sit on the bike, passenger behind, and the functions are complete
    main_js = swap_range(main_js, 'tryEnterKart', 'rideOff', RIDE_BLOCK, 'riding functions')
    main_js = ensure(main_js, 'const seat = v.item.rider', "  Object.assign(player.state, { x: v.x, z: v.z, yaw: v.yaw, y: v.y });",
                     "  const seat = v.item.rider ? 0.55 : 0;   // a rider sits higher on the bike\n"
                     "  Object.assign(player.state, { x: v.x, z: v.z, yaw: v.yaw, y: v.y + seat });", 'seat height')

    # rooms.json: the temples are solid from the model; the openings are the paths through them
    p = next((r for r in data['rooms'] if r['id'] == 'prambanan'), None)
    if p is None:
        fail('no prambanan room in rooms.json. Run station-ride.py first.')
    p['rocks'] = [r for r in p.get('rocks', []) if r.get('z') != -18]
    for o in p['objects']:
        if o.get('title') == 'Prambanan':
            o['solidMesh'] = {'minY': 0.25}
        if o.get('drive'):
            o['rider'] = True
    p['openings'] = [{'x': [-4, 4], 'z': [-48, 12]}]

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
