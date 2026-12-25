import * as THREE from 'three';
import { gltfLoader } from './loader.js';

const loader = gltfLoader;

/* The file names in models/ for each character. */
const MODEL_FILES = { male: 'Tijani.glb', female: 'aulia.glb' };

/* Which meshes are clothes and which are hair. The names come from the models. */
const AVATAR_DATA = fetch('data/avatars.json').then((r) => {
  if (!r.ok) throw new Error(`data/avatars.json returned ${r.status}`);
  return r.json();
});
const paintMaterials = new WeakMap();
let avatarDefinitions = null;

/* Gives clothes and hair their colours. A new material is made per mesh, so no other visitor changes too. */
function paint(root, colours) {
  const found = { clothes: 0, hair: 0 };
  const character = colours.character ?? (colours.gender === 'female' ? 'Aulia' : 'Tijani');
  const definition = avatarDefinitions?.characters?.[character];
  const clothes = new Set((definition?.shirtMeshes ?? []).map((name) => name.toLowerCase()));
  const hairMeshes = new Set((definition?.hairMeshes ?? []).map((name) => name.toLowerCase()));
  root.traverse((o) => {
    if (!o.isMesh) return;
    const isClothes = clothes.has(o.name.toLowerCase());
    const isHair = hairMeshes.has(o.name.toLowerCase());
    if (!isClothes && !isHair) return;
    if (!paintMaterials.has(o)) {
      const base = Array.isArray(o.material) ? o.material : [o.material];
      paintMaterials.set(o, base.map((m) => m.clone()));
    }
    const painted = paintMaterials.get(o);
    const colour = isClothes ? colours.shirt : colours.hair;
    if (colour) painted.forEach((m) => { if (m.color) m.color.set(colour); });
    o.material = Array.isArray(o.material) ? painted : painted[0];
    if (isClothes) found.clothes++; else found.hair++;
  });
  return found;
}

/* The visitor character. Lives in the scene, not in a room, so it stays put when you change rooms. */
export function createAvatar(scene, statusEl) {
  const look = { gender: 'male', shirt: null, hair: null };
  const cache = {};
  const loading = {};
  let model = null;
  let shown = true;
  let scale = 1;

  function applyLook() {
    if (!model) return;
    const found = paint(model, look);
    if (!found.clothes && !found.hair) {
      statusEl.textContent = 'This model has no separate clothes or hair, so its colours cannot change.';
    } else {
      statusEl.textContent = '';
    }
  }

  /* Loads a character into the cache, without showing it. */
  async function ensure(gender) {
    if (cache[gender]) return true;
    if (loading[gender]) return loading[gender];
    loading[gender] = (async () => {
      try {
        const gltf = await loader.loadAsync(`models/${MODEL_FILES[gender]}`);
        const data = await AVATAR_DATA;
        avatarDefinitions = data;
        const character = gender === 'female' ? 'Aulia' : 'Tijani';
        gltf.scene.traverse((o) => {
          if (o.isMesh && !Array.isArray(o.material)) o.material = o.material.clone();
        });
        // Scale each model to a real height of 1.75 m, with its feet on the floor and centred on the spot
        gltf.scene.updateMatrixWorld(true);
        const raw = new THREE.Box3().setFromObject(gltf.scene);
        const measuredScale = 1.75 / raw.getSize(new THREE.Vector3()).y;
        gltf.scene.scale.setScalar(data.characters[character]?.scale ?? measuredScale);
        const holder = new THREE.Group();
        holder.add(gltf.scene);
        holder.updateMatrixWorld(true);
        const box = new THREE.Box3().setFromObject(holder);
        const centre = box.getCenter(new THREE.Vector3());
        gltf.scene.position.set(-centre.x, -box.min.y, -centre.z);
        holder.visible = false;
        scene.add(holder);
        cache[gender] = holder;
        return true;
      } catch (err) {
        console.warn(`Could not load character model ${MODEL_FILES[gender]}:`, err);
        return false;
      } finally {
        delete loading[gender];
      }
    })();
    return loading[gender];
  }

  async function setGender(gender) {
    look.gender = gender;
    const ok = await ensure(gender);
    if (!ok) {
      statusEl.textContent = `Add models/${MODEL_FILES[gender]} to show this character.`;
      return;
    }
    if (look.gender !== gender) return;      // the user switched again while loading
    if (model) model.visible = false;
    model = cache[gender];
    model.scale.setScalar(scale);
    model.visible = shown;
    applyLook();
  }

  /* Follows the player's position and facing. The model faces +z by default, hence + PI. */
  function follow(state) {
    if (!model) return;
    const reduced = document.body.classList.contains('reduced-motion');
    const movement = reduced ? 0 : (state.moving ?? 0);
    const step = Math.max(0, Math.sin((state.stride ?? 0) * 2)) * 0.045 * (state.scale ?? 1) * movement;
    model.position.set(state.x, (state.y ?? 0) + step, state.z);
    model.rotation.y = state.yaw + Math.PI;
    model.rotation.x = reduced ? 0 : movement * 0.025;
    model.rotation.z = reduced ? 0 : Math.sin(state.stride ?? 0) * movement * 0.035;
  }

  return {
    setShown: (v) => { shown = v; if (model) model.visible = v; },
    setScale: (k) => { scale = k; if (model) model.scale.setScalar(k); },
    /* A copy of a character, for another visitor. Null while that character is not loaded yet. */
    copy: (gender) => {
      // a copy is a new group with the character's mesh; it takes no position or rotation from your own model
      const holder = cache[gender ?? look.gender];
      if (!holder || !holder.children[0]) return null;
      const wrap = new THREE.Group();
      wrap.add(holder.children[0].clone(true));
      wrap.scale.setScalar(scale);
      wrap.visible = true;
      return wrap;
    },
    paint,
    ensure,
    setGender,
    applyLook,
    follow,
    look,
    get model() { return model; },
  };
}

/* Connects the customizer panel to the avatar: gender, shirt colour and hair colour. */
export function bindPanel(avatar) {
  const panel = document.getElementById('creator');
  const editBtn = document.getElementById('edit');

  panel.querySelectorAll('.row[data-group] button').forEach((btn) => {
    btn.addEventListener('click', () => {
      const row = btn.parentElement;
      row.querySelectorAll('button').forEach((b) => b.classList.toggle('active', b === btn));
      avatar.setGender(btn.dataset.value);
    });
  });

  document.getElementById('color').addEventListener('input', (e) => {
    avatar.look.shirt = e.target.value;
    avatar.applyLook();
  });
  document.getElementById('hair-color').addEventListener('input', (e) => {
    avatar.look.hair = e.target.value;
    avatar.applyLook();
  });

  document.getElementById('done').onclick = () => {
    panel.hidden = true;
    document.body.classList.remove('panel-open');
    editBtn.hidden = false;
  };
  editBtn.onclick = () => {
    panel.hidden = false;
    document.body.classList.add('panel-open');
    editBtn.hidden = true;
  };
  addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !panel.hidden) {
      panel.hidden = true;
      document.body.classList.remove('panel-open');
      editBtn.hidden = false;
    }
  });
}
