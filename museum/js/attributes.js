import * as THREE from 'three';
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
  miner_hat: { node: 'gear_helmet', slot: 'head', label: 'Miner hat' },
  gas_mask: { node: 'gear_mask', slot: 'mouth', label: 'Gas mask' },
};

const MENU = {
  'On the head': ['brown_hat', 'pink_hat', 'diadem', 'miner_hat'],
  'On the face': ['glasses', 'heart_glasses', 'gas_mask'],
  'In the hands': ['polaroid', 'minion', 'phone'],
};

const ROOM_ONLY = { miner_hat: 'ijen', gas_mask: 'ijen' };   // the rooms where an item can be worn
const AVATARS_DATA = fetch('data/avatars.json').then((r) => {
  if (!r.ok) throw new Error(`data/avatars.json returned ${r.status}`);
  return r.json();
});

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

async function fitFor(gender, id) {
  const it = ITEMS[id];
  const data = await AVATARS_DATA;
  const character = gender === 'female' ? 'Aulia' : 'Tijani';
  const fitted = data.fit?.[character]?.[id];
  if (!fitted) throw new Error(`No ${character} fit is defined for accessory "${id}"`);
  return { ...it, ...fitted };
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
      const f = await fitFor(gender, id);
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
  const hat = ['miner_hat', 'brown_hat', 'pink_hat'].some((id) => set.has(id));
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

export function installAttributes(avatar, { roomId = () => undefined, capturePhoto } = {}) {
  const worn = new Set();
  let phoneView = false;
  let phoneHeight = 0;
  let previousFov = null;
  let shownBeforePhoneView = true;
  let lastModel = null;
  let lastRoom;
  let busy = false;
  let selfieCameraOpen = false;
  let shownBeforeSelfie = true;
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
    } catch (err) {
      console.error('Could not apply visitor accessories:', err);
      status.textContent = 'An accessory could not be loaded.';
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
      if (selfieCameraOpen) closeSelfieCamera();
      for (const id of [...worn]) if (!allowed(id)) worn.delete(id);
      apply();
    }
    const model = avatar.model;
    if (model !== lastModel) {
      lastModel = model;
      if (model) apply();
    }
    if (!phoneView) {
      if (previousFov !== null) {
        if (model) {
          const phone = model.children.find((c) => c.userData.attrId === 'phone');
          if (phone) phone.visible = worn.has('phone');
          model.visible = shownBeforePhoneView;
        }
        cam.fov = previousFov;
        cam.updateProjectionMatrix();
        previousFov = null;
      }
      return;
    }
    if (!model) return;
    model.visible = true;
    const phone = model.children.find((c) => c.userData.attrId === 'phone');
    if (!phone || !phone.visible) return;
    if (previousFov === null) previousFov = cam.fov;
    const faceY = gender() === 'female' ? 1.55 : 1.65;
    const from = model.localToWorld(new THREE.Vector3(-0.04, faceY + 0.03 + phoneHeight, 0.78));
    const to = model.localToWorld(new THREE.Vector3(0, faceY - 0.05, 0.06));
    phone.visible = false;
    cam.position.copy(from);
    cam.lookAt(to);
    if (cam.fov !== 45) { cam.fov = 45; cam.updateProjectionMatrix(); }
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
  const box = document.getElementById('bottomActions');
  box.hidden = false;
  const panel = document.createElement('div');
  panel.id = 'attr-panel';
  panel.hidden = true;
  const openBtn = document.getElementById('itemsButton');
  openBtn.setAttribute('aria-expanded', 'false');
  const status = document.createElement('div');
  status.id = 'attr-status';
  panel.append(status);
  document.body.append(panel);
  const cameraPanel = document.createElement('section');
  cameraPanel.className = 'selfie-camera';
  cameraPanel.hidden = true;
  cameraPanel.setAttribute('aria-label', 'Selfie camera');
  const cameraControls = document.createElement('div');
  cameraControls.className = 'selfie-controls';
  const perspectiveButton = document.createElement('button');
  perspectiveButton.type = 'button';
  perspectiveButton.textContent = 'Use phone perspective';
  const captureButton = document.createElement('button');
  captureButton.type = 'button';
  captureButton.textContent = 'Take photo';
  const closeCameraButton = document.createElement('button');
  closeCameraButton.type = 'button';
  closeCameraButton.textContent = 'Close camera';
  cameraControls.append(perspectiveButton, captureButton, closeCameraButton);
  const cameraStatus = document.createElement('p');
  cameraStatus.className = 'selfie-status';
  cameraStatus.setAttribute('role', 'status');
  const photoGallery = document.createElement('div');
  photoGallery.className = 'photo-gallery';
  photoGallery.setAttribute('aria-label', 'Saved photos');
  cameraPanel.append(cameraControls, cameraStatus, photoGallery);
  document.body.append(cameraPanel);
  const closePanel = document.createElement('button');
  closePanel.type = 'button';
  closePanel.textContent = 'Close';
  closePanel.className = 'attr-close';
  closePanel.onclick = () => {
    panel.hidden = true;
    openBtn.setAttribute('aria-expanded', 'false');
    document.body.classList.remove('panel-open');
  };
  panel.prepend(closePanel);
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
  extra.selfie.textContent = 'Open selfie camera';
  extra.selfie.setAttribute('aria-pressed', 'false');
  extra.selfie.onclick = () => openSelfieCamera();
  extra.phoneCam = document.createElement('button');
  extra.phoneCam.textContent = 'Phone camera';
  extra.phoneCam.setAttribute('aria-pressed', 'false');
  extra.phoneCam.hidden = true;
  extra.phoneCam.onclick = () => {
    if (!phoneView) shownBeforePhoneView = avatar.model?.visible ?? true;
    phoneView = !phoneView;
    refreshUi();
  };
  extra.height = document.createElement('input');
  extra.height.type = 'range';
  extra.height.min = '-0.4';
  extra.height.max = '0.4';
  extra.height.step = '0.01';
  extra.height.value = '0';
  extra.height.setAttribute('aria-label', 'Phone camera height');
  extra.height.hidden = true;
  extra.height.oninput = () => { phoneHeight = Number(extra.height.value); };
  extra.clear = document.createElement('button');
  extra.clear.textContent = 'Remove all';
  extra.clear.onclick = () => { worn.clear(); phoneView = false; apply(); };
  row.append(extra.selfie, extra.phoneCam, extra.height, extra.clear);
  panel.append(row);

  openBtn.onclick = () => {
    panel.hidden = !panel.hidden;
    openBtn.setAttribute('aria-expanded', String(!panel.hidden));
    document.body.classList.toggle('panel-open', !panel.hidden);
  };
  addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && selfieCameraOpen) {
      closeSelfieCamera();
    } else if (e.key === 'Escape' && !panel.hidden) {
      panel.hidden = true;
      openBtn.setAttribute('aria-expanded', 'false');
      document.body.classList.remove('panel-open');
    }
  });

  function refreshUi() {
    for (const [id, b] of itemButtons) {
      b.setAttribute('aria-pressed', String(worn.has(id)));
      b.disabled = !allowed(id);
      b.title = allowed(id) ? '' : 'Only in Kawah Ijen';
    }
    extra.selfie.setAttribute('aria-pressed', String(selfieCameraOpen));
    extra.phoneCam.hidden = !worn.has('phone');
    extra.height.hidden = !worn.has('phone');
    extra.phoneCam.setAttribute('aria-pressed', String(phoneView));
    status.textContent = busy ? 'Loading...' : '';
  }
  refreshUi();

  async function openSelfieCamera() {
    if (selfieCameraOpen) return;
    if (!worn.has('phone')) await toggle('phone');
    if (!worn.has('phone')) return;
    shownBeforeSelfie = avatar.model?.visible ?? true;
    phoneView = false;
    shownBeforePhoneView = true;
    selfieCameraOpen = true;
    panel.hidden = true;
    openBtn.setAttribute('aria-expanded', 'false');
    cameraPanel.hidden = false;
    document.body.classList.add('panel-open');
    avatar.setShown(true);
    refreshUi();
  }

  function closeSelfieCamera() {
    if (!selfieCameraOpen) return;
    selfieCameraOpen = false;
    phoneView = false;
    shownBeforePhoneView = shownBeforeSelfie;
    cameraPanel.hidden = true;
    document.body.classList.remove('panel-open');
    avatar.setShown(shownBeforeSelfie);
    refreshUi();
  }

  perspectiveButton.onclick = () => {
    if (!phoneView) shownBeforePhoneView = avatar.model?.visible ?? true;
    phoneView = !phoneView;
    perspectiveButton.textContent = phoneView ? 'Use visitor perspective' : 'Use phone perspective';
  };
  captureButton.onclick = async () => {
    captureButton.disabled = true;
    cameraStatus.textContent = 'Saving photo...';
    try {
      if (!capturePhoto) throw new Error('Photo capture is unavailable.');
      const blob = await capturePhoto();
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      const image = document.createElement('img');
      const timestamp = new Date().toLocaleTimeString();
      link.href = url;
      link.download = `museum-selfie-${Date.now()}.jpg`;
      link.className = 'photo-download';
      link.setAttribute('aria-label', `Download selfie captured at ${timestamp}`);
      image.src = url;
      image.alt = `Selfie captured at ${timestamp}`;
      link.append(image);
      photoGallery.prepend(link);
      while (photoGallery.children.length > 12) {
        const oldest = photoGallery.lastElementChild;
        URL.revokeObjectURL(oldest.href);
        oldest.remove();
      }
      cameraStatus.textContent = 'Photo saved. Select its thumbnail to download.';
    } catch (err) {
      console.error('Could not save selfie:', err);
      cameraStatus.textContent = 'Could not save the photo.';
    } finally {
      captureButton.disabled = false;
    }
  };
  closeCameraButton.onclick = closeSelfieCamera;

  /* Opens the customize screen: the attributes list, and the creator with the gender and colours. */
  function open() {
    if (selfieCameraOpen) closeSelfieCamera();
    panel.hidden = false;
    openBtn.setAttribute('aria-expanded', 'true');
    document.body.classList.add('panel-open');
    document.getElementById('edit')?.click();
  }

  return { applyCamera, toggle, apply, open };
}
