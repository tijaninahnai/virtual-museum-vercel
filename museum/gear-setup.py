"""Gear-up for the museum, Tijani and Aulia: the attributes are placed per character, the helmet and the gas mask
only work in Kawah Ijen, what you wear is shared with the other visitors, and clicking the Photobooth opens the
customize screen. Writes js/attributes.js and hooks it into js/main.js; sets customize on the Photobooth in rooms.json.
Run from the museum folder:  python3 gear-setup.py   (safe to run again, makes .bak copies)"""
import json, os, shutil, sys

MAIN_JS, ATTR_JS, ROOMS_JSON = 'js/main.js', 'js/attributes.js', 'data/rooms.json'

ATTRIBUTES_JS = """import * as THREE from 'three';
import { gltfLoader } from './loader.js';

/* Gear-up attributes for the museum: hats, glasses and things in the hands, placed for Tijani and for Aulia.
   Each one moves with its character. Hair and the helmet change with the hats, and the poses (hold_r, hold_l,
   selfie) come from the character model. The phone in the right hand gives a selfie, and "Phone camera" looks
   through the phone. The miner hat and the gas mask only work in Kawah Ijen. What you wear is shared with the
   other visitors through avatar.look.worn. */
const ITEMS = {
  brown_hat: { file: 'attribute_brown-cowboy-hat.glb', slot: 'head', label: 'Brown cowboy hat', pos: [0.0, 1.732, -0.008], scale: [0.12, 0.12, 0.12], rot: [0, 0, 0], pose: null },
  pink_hat: { file: 'attribute_pink_cowboyhat.glb', slot: 'head', label: 'Pink cowboy hat', pos: [0.0, 1.732, -0.008], scale: [0.12, 0.12, 0.12], rot: [0, 0, 0], pose: null },
  diadem: { file: 'attribute_sesame-plush-diadem.glb', slot: 'head', label: 'Plush diadem', pos: [-0.004, 1.682, -0.008], scale: [0.077, 0.077, 0.077], rot: [0, 0, 0], pose: null },
  glasses: { file: 'attribute_glasses.glb', slot: 'face', label: 'Sunglasses', pos: [0.0, 1.652, 0.103], scale: [0.051, 0.051, 0.051], rot: [0, 0, 0], pose: null },
  heart_glasses: { file: 'attributess_heart-devil-glasses.glb', slot: 'face', label: 'Heart glasses', pos: [0.0, 1.614, 0.108], scale: [0.047, 0.047, 0.047], rot: [0, 0, 0], pose: null },
  polaroid: { file: 'attribute_polaroid-onestep.glb', slot: 'right', label: 'Polaroid', pos: [-0.2045, 1.1391, 0.3096], scale: [0.055, 0.055, 0.055], rot: [0, 0, 0], pose: 'hold_r' },
  minion: { file: 'attribute_minion.glb', slot: 'left', label: 'Minion', pos: [0.2045, 1.1331, 0.3146], scale: [0.1, 0.1, 0.1], rot: [0, 0, 0], pose: 'hold_l' },
  phone: { file: 'phone.glb', slot: 'right', label: 'Phone', pos: [-0.2527, 1.6423, 0.4093], scale: [0.051, 0.051, 0.051], rot: [-0.0066, -0.6261, -0.0039], pose: 'selfie' },
  helmet: { node: 'gear_helmet', slot: 'head', label: 'Miner hat' },
  mask: { node: 'gear_mask', slot: 'mouth', label: 'Gas mask' },
};

/* Placement for Aulia (the Gear-up page has the same numbers). Only the placement changes, not the file. */
const FIT_HER = {
  brown_hat: { pos: [0.0, 1.628, 0.0], scale: [0.136, 0.136, 0.136], rot: [0, 0, 0] },
  pink_hat: { pos: [0.0, 1.628, 0.0], scale: [0.136, 0.136, 0.136], rot: [0, 0, 0] },
  diadem: { pos: [-0.005, 1.522, 0.005], scale: [0.094, 0.094, 0.094], rot: [0, 0, 0] },
  glasses: { pos: [0.0, 1.549, 0.108], scale: [0.046, 0.046, 0.046], rot: [0, 0, 0] },
  heart_glasses: { pos: [0.0, 1.513, 0.112], scale: [0.043, 0.043, 0.043], rot: [0, 0, 0] },
  polaroid: { pos: [-0.1906, 1.0785, 0.3218], scale: [0.05, 0.05, 0.05], rot: [0, 0, 0] },
  minion: { pos: [0.1906, 1.0725, 0.3268], scale: [0.09, 0.09, 0.09], rot: [0, 0, 0] },
  phone: { pos: [-0.2172, 1.556, 0.3662], scale: [0.049, 0.049, 0.049], rot: [-0.054, -0.6319, -0.0319] },
};

const MENU = {
  'On the head': ['brown_hat', 'pink_hat', 'diadem', 'helmet'],
  'On the face': ['glasses', 'heart_glasses', 'mask'],
  'In the hands': ['polaroid', 'minion', 'phone'],
};

const ROOM_ONLY = { helmet: 'ijen', mask: 'ijen' };   // the rooms where an item can be worn

const fileCache = new Map();
function loadFile(file) {
  if (!fileCache.has(file)) {
    fileCache.set(file, gltfLoader.loadAsync(`models/attributes/${file}`).catch((err) => {
      fileCache.delete(file);
      throw err;
    }));
  }
  return fileCache.get(file);
}

function fitFor(gender, id) {
  const it = ITEMS[id];
  return gender === 'female' && FIT_HER[id] ? { ...it, ...FIT_HER[id] } : it;
}

/* The head of the character: Tijani has a "head" node, Aulia only has the hair and the mesh. */
function headOf(root) {
  return root.getObjectByName('head') ?? root.getObjectByName('Head') ?? root.getObjectByName('hair');
}

/* Adds one attribute to a character model. The holder is a child of the model, so it follows its scale and place. */
function attachTo(root, id, gender) {
  const pending = (root.userData.pending ??= {});
  if (!pending[id]) {
    pending[id] = (async () => {
      const existing = root.children.find((c) => c.userData.attrId === id);
      if (existing) return existing;
      const f = fitFor(gender, id);
      const gltf = await loadFile(f.file);
      const holder = new THREE.Group();
      holder.add(gltf.scene.clone(true));
      holder.position.fromArray(f.pos);
      holder.scale.fromArray(f.scale);
      holder.rotation.set(...f.rot);
      holder.visible = false;
      holder.userData.attrId = id;
      root.add(holder);
      return holder;
    })().finally(() => { delete pending[id]; });
  }
  return pending[id];
}

/* Shows the items in the set on a character, and sets the hair and the poses to match. */
async function applyVisual(root, set, gender) {
  for (const id of set) if (ITEMS[id].file) await attachTo(root, id, gender);
  for (const [id, it] of Object.entries(ITEMS)) {
    if (it.node) {
      const node = root.getObjectByName(it.node);
      if (node) node.visible = set.has(id);
    } else {
      const holder = root.children.find((c) => c.userData.attrId === id);
      if (holder) holder.visible = set.has(id);
    }
  }
  const hat = ['helmet', 'brown_hat', 'pink_hat'].some((id) => set.has(id));
  const hair = root.getObjectByName('hair');
  if (hair) hair.visible = !hat;
  const under = root.getObjectByName('hair_under_helmet');
  if (under) under.visible = hat;
  const poses = new Set([...set].map((id) => ITEMS[id].pose));
  root.traverse((o) => {
    if (!o.morphTargetDictionary) return;
    for (const [name, i] of Object.entries(o.morphTargetDictionary)) {
      o.morphTargetInfluences[i] = poses.has(name) ? 1 : 0;
    }
  });
}

export function installAttributes(avatar, { roomId = () => undefined } = {}) {
  const worn = new Set();
  let phoneView = false;
  let lastModel = null;
  let lastRoom;
  let busy = false;
  const allowed = (id) => !ROOM_ONLY[id] || roomId() === ROOM_ONLY[id];
  const gender = () => avatar.look.gender ?? 'male';

  async function apply() {
    const model = avatar.model;
    if (!model) return;
    const set = new Set([...worn].filter(allowed));
    avatar.look.worn = [...set];          // the other visitors see what you wear
    busy = true;
    try {
      await applyVisual(model, set, gender());
    } finally {
      busy = false;
      refreshUi();
    }
  }

  function note(text) {
    status.textContent = text;
    clearTimeout(note.timer);
    note.timer = setTimeout(() => { status.textContent = ''; }, 2500);
  }

  async function toggle(id) {
    if (!allowed(id)) { note('The miner hat and the gas mask only work in Kawah Ijen'); return; }
    if (worn.has(id)) {
      worn.delete(id);
    } else {
      for (const other of [...worn]) if (ITEMS[other].slot === ITEMS[id].slot) worn.delete(other);
      worn.add(id);
    }
    if (!worn.has('phone')) phoneView = false;
    await apply();
  }

  /* The phone camera: the view comes from the phone in the hand, looking at the head. */
  function applyCamera(cam) {
    const room = roomId();
    if (room !== lastRoom) {
      lastRoom = room;
      for (const id of [...worn]) if (!allowed(id)) worn.delete(id);
      apply();
    }
    const model = avatar.model;
    if (model !== lastModel) {
      lastModel = model;
      if (model) apply();
    }
    if (!phoneView || !model || !model.visible) return;
    const phone = model.children.find((c) => c.userData.attrId === 'phone');
    const head = headOf(model);
    if (!phone || !phone.visible || !head) return;
    const from = new THREE.Vector3(), to = new THREE.Vector3();
    phone.getWorldPosition(from);
    head.getWorldPosition(to);
    cam.position.copy(from).lerp(to, 0.08);
    cam.lookAt(to);
    if (cam.fov !== 50) { cam.fov = 50; cam.updateProjectionMatrix(); }
  }

  /* Remote visitors: the copy of the character gets the items they wear (look.worn), when it is painted. */
  const originalPaint = avatar.paint;
  avatar.paint = (root, colours) => {
    const found = originalPaint(root, colours);
    if (root !== avatar.model && Array.isArray(colours?.worn)) {
      const copyModel = root.children[0] ?? root;
      applyVisual(copyModel, new Set(colours.worn), colours.gender ?? 'male').catch(() => {});
    }
    return found;
  };

  /* The panel: a button in the corner, opening the list of attributes. */
  const style = document.createElement('style');
  style.textContent = `
    #attr-box { position: fixed; right: 12px; bottom: 12px; z-index: 40; text-align: right;
      font: 600 15px/1.3 system-ui, sans-serif; color: #f2f1ec; }
    #attr-box button { font: inherit; border: 2px solid #f6b90d; background: #23282b; color: #f2f1ec;
      padding: 9px 12px; border-radius: 6px; cursor: pointer; margin: 3px; }
    #attr-box button[aria-pressed="true"] { background: #f6b90d; color: #1b1b1b; }
    #attr-box button:disabled { opacity: .4; cursor: default; }
    #attr-panel { margin-bottom: 8px; max-height: 46vh; overflow: auto; background: rgba(35, 40, 43, .94);
      padding: 8px; border-radius: 8px; max-width: min(92vw, 360px); }
    #attr-panel h2 { font-size: 13px; margin: 8px 0 2px; text-align: left; }
    #attr-panel .row { display: flex; flex-wrap: wrap; gap: 4px; }
    #attr-status { font-size: 13px; min-height: 1em; }
  `;
  document.head.append(style);
  const box = document.createElement('div');
  box.id = 'attr-box';
  const panel = document.createElement('div');
  panel.id = 'attr-panel';
  panel.hidden = true;
  const openBtn = document.createElement('button');
  openBtn.textContent = 'Items';
  openBtn.setAttribute('aria-expanded', 'false');
  const status = document.createElement('div');
  status.id = 'attr-status';
  box.append(panel, openBtn, status);
  document.body.append(box);
  const itemButtons = new Map();
  const extra = {};

  for (const [title, ids] of Object.entries(MENU)) {
    const h = document.createElement('h2');
    h.textContent = title;
    const row = document.createElement('div');
    row.className = 'row';
    for (const id of ids) {
      const b = document.createElement('button');
      b.textContent = ITEMS[id].label;
      b.setAttribute('aria-pressed', 'false');
      b.onclick = () => toggle(id);
      itemButtons.set(id, b);
      row.append(b);
    }
    panel.append(h, row);
  }
  const row = document.createElement('div');
  row.className = 'row';
  extra.selfie = document.createElement('button');
  extra.selfie.textContent = 'Selfie';
  extra.selfie.setAttribute('aria-pressed', 'false');
  extra.selfie.onclick = () => toggle('phone');
  extra.phoneCam = document.createElement('button');
  extra.phoneCam.textContent = 'Phone camera';
  extra.phoneCam.setAttribute('aria-pressed', 'false');
  extra.phoneCam.hidden = true;
  extra.phoneCam.onclick = () => { phoneView = !phoneView; refreshUi(); };
  extra.clear = document.createElement('button');
  extra.clear.textContent = 'Remove all';
  extra.clear.onclick = () => { worn.clear(); phoneView = false; apply(); };
  row.append(extra.selfie, extra.phoneCam, extra.clear);
  panel.append(row);

  openBtn.onclick = () => {
    panel.hidden = !panel.hidden;
    openBtn.setAttribute('aria-expanded', String(!panel.hidden));
  };

  function refreshUi() {
    for (const [id, b] of itemButtons) {
      b.setAttribute('aria-pressed', String(worn.has(id)));
      b.disabled = !allowed(id);
      b.title = allowed(id) ? '' : 'Only in Kawah Ijen';
    }
    extra.selfie.setAttribute('aria-pressed', String(worn.has('phone')));
    extra.phoneCam.hidden = !worn.has('phone');
    extra.phoneCam.setAttribute('aria-pressed', String(phoneView));
    status.textContent = busy ? 'Loading...' : '';
  }
  refreshUi();

  /* Opens the customize screen: the attributes list, and the creator with the gender and colours. */
  function open() {
    panel.hidden = false;
    openBtn.setAttribute('aria-expanded', 'true');
    document.getElementById('edit')?.click();
  }

  return { applyCamera, toggle, apply, open };
}
"""

MAIN_IMPORT = "import { createAvatar, bindPanel } from './avatar.js';"
MAIN_AVATAR = "const avatar = createAvatar(scene, document.getElementById('status'));"
OLD_INSTALL = "const attributes = installAttributes(avatar);   // hats, glasses, the phone and the selfie"
NEW_INSTALL = "const attributes = installAttributes(avatar, { roomId: () => current?.data?.id });   // hats, glasses, the phone, the selfie, the Ijen gear"
MAIN_RENDER = "  renderer.render(scene, camera);\n}\n"
PHOTOBOOTH_TAP = "    if (art.pickup) { grab(art);"


def fail(msg):
    sys.exit(f'Stopped: {msg} Nothing was changed.')


def main():
    for path in (MAIN_JS, ROOMS_JSON):
        if not os.path.exists(path):
            fail(f'{path} not found. Run this from the museum folder.')
    for need in ('models/Tijani.glb', 'models/aulia.glb', 'models/attributes/phone.glb'):
        if not os.path.exists(need):
            fail(f'{need} is missing. Unzip gear-2.zip in the museum folder first.')
    main_js = open(MAIN_JS, encoding='utf-8').read()
    data = json.load(open(ROOMS_JSON, encoding='utf-8'))

    if "from './attributes.js'" not in main_js:
        if main_js.count(MAIN_IMPORT) != 1:
            fail('the avatar import in main.js was found a different number of times.')
        main_js = main_js.replace(MAIN_IMPORT, MAIN_IMPORT + "\nimport { installAttributes } from './attributes.js';")
    if 'installAttributes(avatar, {' not in main_js:
        if OLD_INSTALL in main_js:
            main_js = main_js.replace(OLD_INSTALL, NEW_INSTALL)
        else:
            if main_js.count(MAIN_AVATAR) != 1:
                fail('the avatar line in main.js was found a different number of times.')
            main_js = main_js.replace(MAIN_AVATAR, MAIN_AVATAR + "\n" + NEW_INSTALL)
    if 'attributes.applyCamera(camera)' not in main_js:
        if main_js.count(MAIN_RENDER) != 1:
            fail('the end of tick() in main.js was found a different number of times.')
        main_js = main_js.replace(MAIN_RENDER, "  attributes.applyCamera(camera);   // the phone camera, when it is on\n" + MAIN_RENDER)
    if 'art.customize' not in main_js:
        if main_js.count(PHOTOBOOTH_TAP) != 1:
            fail('the pickup tap in main.js was found a different number of times.')
        main_js = main_js.replace(PHOTOBOOTH_TAP, "    if (art.customize) { attributes.open(); return; }   // the photobooth opens the customize screen\n" + PHOTOBOOTH_TAP)

    mall = next((r for r in data['rooms'] if r['id'] == 'mall'), None)
    booths = [o for o in (mall or {}).get('objects', []) if o.get('title') == 'Photobooth']
    if not booths:
        fail('no Photobooth in the mall in rooms.json.')
    for o in booths:
        o['customize'] = True

    for path in (MAIN_JS, ATTR_JS, ROOMS_JSON):
        if os.path.exists(path):
            shutil.copy(path, path + '.bak')
    open(ATTR_JS, 'w', encoding='utf-8').write(ATTRIBUTES_JS)
    open(MAIN_JS, 'w', encoding='utf-8').write(main_js)
    with open(ROOMS_JSON, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write('\n')
    print('Done. The .bak files are the copies from before this run.')


if __name__ == '__main__':
    main()
