"""Prambanan paths. The model's steep faces (walls, stair risers, steep slopes) block. Flat ground and the walkways
(causeways, the medallion) are open. The motorcycle drives over the open ground, along the walkways to the foot of the
stairs, and through the middle of the complex.
Run from the museum folder:  python3 prambanan-paths.py   (safe to run again, makes .bak copies)"""
import copy, json, os, shutil, sys

ROOMS_JS, ROOMS_JSON = 'js/rooms.js', 'data/rooms.json'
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

OLD_SOLID = """    if (item.solidMesh) {            // a solid model: its walls and roofs block walking and driving, except the openings
      const open = ctx.data.openings ?? [];
      const cells = meshCells(pivot, 1, item.solidMesh.minY ?? 0.25);
      blockers.push(...cells.filter((c) => !open.some((o) => c.x >= o.x[0] && c.x <= o.x[1] && c.z >= o.z[0] && c.z <= o.z[1])));
    }
"""
NEW_SOLID = """    if (item.solidMesh) {            // steep faces block; the walkways and the openings stay open
      blockers.push(...solidCells(pivot, 1, ctx.data.openings ?? []));
    }
"""

# Walkways in room coordinates (the temple sits at z -18). Each is a bit wider than the causeway, so the bike fits.
OPENINGS = [
    {"x": [-2.2, 2.2], "z": [-25.5, -17.5]},     # the jungle causeway, north of the medallion
    {"x": [-11.3, -2.9], "z": [-15.2, -9.5]},    # the cemetery causeway, west
    {"x": [2.9, 11.3], "z": [-15.2, -9.5]},      # the tourist causeway, east
    {"x": [-4.8, 4.8], "z": [-18.8, -8.8]},      # the medallion, the centre plaza
]


def fail(msg):
    sys.exit(f'Stopped: {msg} Nothing was changed.')


def main():
    for path in (ROOMS_JS, ROOMS_JSON):
        if not os.path.exists(path):
            fail(f'{path} not found. Run this from the museum folder.')
    rooms = open(ROOMS_JS, encoding='utf-8').read()
    data = json.load(open(ROOMS_JSON, encoding='utf-8'))

    if 'function solidCells(' not in rooms:
        if rooms.count(ANCHOR) != 1:
            fail(f'the anchor for solidCells was found {rooms.count(ANCHOR)} times.')
        rooms = rooms.replace(ANCHOR, SOLID_CELLS + ANCHOR)
    if 'solidCells(pivot' not in rooms:
        if rooms.count(OLD_SOLID) != 1:
            fail(f'the solid model block in rooms.js was found {rooms.count(OLD_SOLID)} times.')
        rooms = rooms.replace(OLD_SOLID, NEW_SOLID)

    p = next((r for r in data['rooms'] if r['id'] == 'prambanan'), None)
    if p is None:
        fail('no prambanan room in rooms.json.')
    p['openings'] = copy.deepcopy(OPENINGS)
    for o in p['objects']:
        if o.get('title') == 'Prambanan':
            o['solidMesh'] = True

    for path in (ROOMS_JS, ROOMS_JSON):
        shutil.copy(path, path + '.bak')
    open(ROOMS_JS, 'w', encoding='utf-8').write(rooms)
    with open(ROOMS_JSON, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write('\n')
    print('Done. The .bak files are the copies from before this run.')


if __name__ == '__main__':
    main()
