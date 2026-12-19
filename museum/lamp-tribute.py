"""North Gallery becomes the lamp gallery: bigger, darker, 12 frames, grass, and the lamp model (its own floor
and walls are hidden, the frames in the model are replaced by ours). Run from the museum folder:
python3 lamp-tribute.py   (safe to run again, makes .bak copies)"""
import copy, json, os, random, shutil, sys

ROOMS_JS, ROOMS_JSON = 'js/rooms.js', 'data/rooms.json'
LIGHTS_ANCHOR = "  const modelLoad = loadModel(item.model).then((gltf) => {\n    const model = gltf.scene;"
LIGHTS_NEW = LIGHTS_ANCHOR + """
    if (item.noLights) {            // the model's own lights would light the room a second time
      const lights = [];
      model.traverse((o) => { if (o.isLight) lights.push(o); });
      lights.forEach((l) => l.parent?.remove(l));
    }"""


def build_room():
    frames = []
    for z in (-7, 0, 7):
        frames.append({"x": -11.7, "y": 2.0, "z": z, "ry": 1.5708, "w": 2.4})     # west wall, facing east
        frames.append({"x": 11.7, "y": 2.0, "z": z, "ry": -1.5708, "w": 2.4})    # east wall, facing west
    for x in (-7, 7):
        frames.append({"x": x, "y": 2.0, "z": -11.7, "ry": 0, "w": 2.4})           # north wall, beside the painting
    for x in (-8, -4, 4, 8):
        frames.append({"x": x, "y": 2.0, "z": 11.7, "ry": 3.14159, "w": 2.4})     # south wall, beside the door
    rnd = random.Random(11)
    grass = []
    while len(grass) < 26:
        x, z = rnd.uniform(-10, 10), rnd.uniform(-10, 10)
        if all((x - g["x"]) ** 2 + (z - g["z"]) ** 2 > 1.6 ** 2 for g in grass):
            grass.append({"type": "grass", "x": round(x, 2), "z": round(z, 2), "s": 1.2})
    return {
        "id": "north-gallery", "name": "North Gallery", "height": 6,
        "outline": [[-12, -12], [12, -12], [12, 12], [-12, 12]],
        "theme": {"wall": "#101a1c", "ceiling": "#0b1012", "floor": "#1e2b1d", "light": "#ffd29a",
                  "ambient": 0.25, "roomLight": 14, "spot": 14, "objectSpot": 28, "dust": 40,
                  "background": "#050706"},
        "spawn": {"x": 0, "z": 6, "yaw": 0},
        "doors": [{"x": 0, "z": 11.5, "to": "terminal", "label": "Terminal",
                   "spawn": {"x": -4, "z": -17.5, "yaw": 3.1416}}],
        "objects": [{"model": "models/lamp_gallery_room.glb", "title": "Lamp gallery", "x": 0, "z": 0, "y": 0.86,
                     "noPlinth": True, "height": 5.28, "ry": 0, "noLights": True,
                     "hideParts": ["gallery_", "EmptyFrameCanvas"]}],
        "art": [{"type": "image", "src": "art/painting1.jpg", "title": "Painting One",
                 "x": 0, "y": 1.8, "z": -11.7, "ry": 0, "w": 3}],
        "signs": [{"text": "for sayang", "x": 0, "y": 4.4, "z": -11.6, "ry": 0, "w": 3, "h": 0.8, "hang": False}],
        "frames": frames,
        "plants": grass,
    }


def fail(msg):
    sys.exit(f'Stopped: {msg} Nothing was changed.')


def main():
    for path in (ROOMS_JS, ROOMS_JSON):
        if not os.path.exists(path):
            fail(f'{path} not found. Run this from the museum folder.')
    rooms = open(ROOMS_JS, encoding='utf-8').read()
    data = json.load(open(ROOMS_JSON, encoding='utf-8'))
    if 'item.noLights' not in rooms:
        if rooms.count(LIGHTS_ANCHOR) != 1:
            fail(f'the model loading text in rooms.js was found {rooms.count(LIGHTS_ANCHOR)} times.')
        rooms = rooms.replace(LIGHTS_ANCHOR, LIGHTS_NEW)
    data['rooms'] = [r for r in data['rooms'] if r['id'] != 'north-gallery']
    idx = next((i for i, r in enumerate(data['rooms']) if r['id'] == 'terminal'), len(data['rooms']) - 1) + 1
    data['rooms'].insert(idx, build_room())
    for path in (ROOMS_JS, ROOMS_JSON):
        shutil.copy(path, path + '.bak')
    open(ROOMS_JS, 'w', encoding='utf-8').write(rooms)
    with open(ROOMS_JSON, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write('\n')
    print('Done. The .bak files are the copies from before this run.')


if __name__ == '__main__':
    main()
