import * as THREE from 'three';
import { gltfLoader } from './loader.js';

const loader = gltfLoader;

/* The file names in models/ for each character. */
const MODEL_FILES = { male: 'Tijani.glb', female: 'aulia.glb' };

/* Which meshes are clothes and which are hair. The names come from the models. */
const CLOTHES = /shirt|outfit|cloth|torso|jacket|polo|pants|shorts|suit/i;
const HAIR = /hair/i;

/* The original material of each mesh of the visitor, so a colour can be changed again and again. */
const baseMaterial = new WeakMap();

/* Gives clothes and hair their colours. A new material is made per mesh, so no other visitor changes too. */
function paint(root, colours) {
  const found = { clothes: 0, hair: 0 };
  root.traverse((o) => {
    if (!o.isMesh) return;
    const isClothes = CLOTHES.test(o.name);
    const isHair = !isClothes && HAIR.test(o.name);
    if (!isClothes && !isHair) return;
    if (!baseMaterial.has(o)) baseMaterial.set(o, o.material);
    const base = baseMaterial.get(o);
    const list = Array.isArray(base) ? base : [base];
    const colour = isClothes ? colours.shirt : colours.hair;
    const painted = list.map((m) => {
      const c = m.clone();
      if (c.color && colour) c.color.set(colour);
      return c;
    });
    o.material = Array.isArray(base) ? painted : painted[0];
    if (isClothes) found.clothes++; else found.hair++;
  });
  return found;
}

/* The visitor character. Lives in the scene, not in a room, so it stays put when you change rooms. */
export function createAvatar(scene, statusEl) {
  const look = { gender: 'male', shirt: '#3b6ea8', hair: '#2b1d14' };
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
        gltf.scene.traverse((o) => {
          if (o.isMesh && !Array.isArray(o.material)) o.material = o.material.clone();
        });
        // Scale each model to a real height of 1.75 m, with its feet on the floor and centred on the spot
        gltf.scene.updateMatrixWorld(true);
        const raw = new THREE.Box3().setFromObject(gltf.scene);
        gltf.scene.scale.setScalar(1.75 / raw.getSize(new THREE.Vector3()).y);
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
    model.position.set(state.x, state.y ?? 0, state.z);
    model.rotation.y = state.yaw + Math.PI;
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
    editBtn.hidden = false;
  };
  editBtn.onclick = () => {
    panel.hidden = false;
    editBtn.hidden = true;
  };
}
