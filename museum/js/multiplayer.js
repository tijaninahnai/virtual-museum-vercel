/* Multiplayer: the people in the same room see each other, and share karts and pickups.
   Everything goes through Supabase Realtime; no database table is needed. */
import * as THREE from 'three';
import { SUPABASE_URL, SUPABASE_KEY } from './config.js';

const SUPABASE_JS = 'https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.45.4/+esm';
const configured = !!SUPABASE_URL && !!SUPABASE_KEY && !SUPABASE_URL.includes('YOUR') && !SUPABASE_KEY.includes('YOUR');

let supabase = null;
let channel = null;
let roomId = null;
let wanted = null;           // the room to be in, once Supabase is ready
let scene = null;
let avatarRef = null;
let countEl = null;
let myName = localStorage.getItem('museumName') || 'Visitor';
const myId = sessionStorage.getItem('museumId') || (() => {
  const id = Math.random().toString(36).slice(2, 10);
  sessionStorage.setItem('museumId', id);      // per tab, so two tabs in one browser see each other
  return id;
})();
const others = new Map();
const group = new THREE.Group();
const objectStates = new Map();   // id -> the last state of a kart or pickup in this room
let source = null;                // what to send: your position, your look, the kart you drive
let objectHandler = null;         // called when a kart or pickup changes
let sendTimer = null;
let tickCount = 0;

export function identity() { return myId; }
export function setSource(fn) { source = fn; }
export function onObject(fn) { objectHandler = fn; }

/* Your name, also sent to the people in your room. */
export function setName(name) {
  myName = name;
  if (channel) channel.track({ name: myName }).catch(() => {});
}

export async function init(sceneRef, avatar) {
  scene = sceneRef;
  avatarRef = avatar;
  scene.add(group);
  countEl = document.getElementById('people');
  console.log('multiplayer: configured =', configured);
  if (!configured) { show('Multiplayer is off: add your Supabase keys in js/config.js'); return; }
  try {
    const { createClient } = await import(SUPABASE_JS);
    supabase = createClient(SUPABASE_URL, SUPABASE_KEY);
    if (wanted) connect(wanted);
  } catch (err) {
    console.error('multiplayer: could not start', err);
    show('Multiplayer could not start');
  }
}

/* Called when you enter a room: you are now only with the people in that room. */
export function join(room) {
  wanted = room;
  if (supabase && room !== roomId) connect(room);
}

/* Sends the state of a kart or a pickup to the room. */
export function sendObject(state) {
  const full = { ...state, from: myId };
  objectStates.set(full.id, full);
  if (channel) channel.send({ type: 'broadcast', event: 'obj', payload: full });
}

function connect(room) {
  if (channel) { supabase.removeChannel(channel); channel = null; }
  clearOthers();
  objectStates.clear();
  roomId = room;
  channel = supabase.channel(`museum:${room}`, { config: { broadcast: { self: false }, presence: { key: myId } } });
  channel
    .on('broadcast', { event: 'pose' }, ({ payload }) => onPose(payload))
    .on('broadcast', { event: 'obj' }, ({ payload }) => onObjectMessage(payload))
    .on('broadcast', { event: 'hello' }, () => {
      // someone new came in: tell them what we know about the karts and pickups here
      if (channel) channel.send({ type: 'broadcast', event: 'snapshot', payload: [...objectStates.values()] });
    })
    .on('broadcast', { event: 'snapshot' }, ({ payload }) => (payload ?? []).forEach(onObjectMessage))
    .on('presence', { event: 'sync' }, () => updateCount())
    .on('presence', { event: 'leave' }, ({ key }) => leaving(key))
    .subscribe(async (status) => {
      console.log('multiplayer: room', room, status);
      if (status === 'SUBSCRIBED') {
        await channel.track({ name: myName });
        channel.send({ type: 'broadcast', event: 'hello', payload: { from: myId } });
        updateCount();
      }
    });
  if (!sendTimer) sendTimer = setInterval(sendTick, 125);   // a timer, so it also runs in a background tab
  updateCount();
}

/* Every 125 ms: your position and look, and whether you sit in a kart. */
function sendTick() {
  if (!channel || !roomId || !source) return;
  const s = source();
  if (!s || !s.state) return;
  const st = s.state;
  channel.send({
    type: 'broadcast', event: 'pose',
    payload: {
      id: myId, room: roomId, name: myName,
      x: st.x, y: st.y, z: st.z, yaw: st.yaw,
      driving: !!s.kart,
      rider: !!s.kart?.rider,
      look: s.look ? {
        v: 1,
        character: s.look.gender,
        gender: s.look.gender,
        shirt: s.look.shirt,
        hair: s.look.hair,
        worn: Array.isArray(s.look.worn) ? [...s.look.worn] : [],
      } : null,
    },
  });
  if (s.kart) sendObject(s.kart);
  if (++tickCount % 24 === 0) {
    const f = (n) => Number(n).toFixed(1);
    const others_ = [...others.values()].map((o) => `${o.name} at ${f(o.tx)}, ${f(o.ty)}, ${f(o.tz)}`).join(' | ');
    console.log(`multiplayer: me at ${f(st.x)}, ${f(st.y)}, ${f(st.z)}${others_ ? ' | others: ' + others_ : ''}`);
  }
}

/* Frame by frame: moves the others, and swaps a stand-in for the real character once it has loaded. */
export function frame(dt) {
  if (!channel || !roomId) return;
  const now = performance.now();
  const k = 1 - Math.exp(-dt * 12);
  for (const o of others.values()) {
    if (o.isPlaceholder && now - o.retry > 1000) {
      o.retry = now;
      const r = makeBody(o.look);
      if (r.real) setBody(o, r);
    }
    o.x += (o.tx - o.x) * k;
    o.y += (o.ty - o.y) * k;
    o.z += (o.tz - o.z) * k;
    o.yaw += Math.atan2(Math.sin(o.tyaw - o.yaw), Math.cos(o.tyaw - o.yaw)) * k;
    o.obj.position.set(o.x, o.y, o.z);
    o.obj.rotation.y = o.yaw + Math.PI;
  }
}

function onPose(p) {
  if (p.id === myId || p.room !== roomId) return;
  let o = others.get(p.id);
  if (!o) {
    console.log('multiplayer: seeing', p.name, 'in', p.room);
    o = makeOther(p);
    others.set(p.id, o);
    updateCount();
  }
  o.tx = p.x; o.ty = p.y; o.tz = p.z; o.tyaw = p.yaw;
  const seatChanged = !!p.driving !== !!o.driving || !!p.rider !== !!o.rider;
  o.driving = !!p.driving;
  o.rider = !!p.rider;
  if (seatChanged) applySeat(o);
  const key = JSON.stringify(p.look ?? {});
  if (o.lookKey !== key) {                                     // they changed their clothes or hair
    o.lookKey = key;
    o.look = p.look;
    o.retry = performance.now();
    setBody(o, makeBody(p.look));
  }
  if (o.name !== p.name) setLabel(o, p.name);
}

function onObjectMessage(p) {
  if (!p || p.from === myId) return;
  objectStates.set(p.id, p);
  if (objectHandler) objectHandler(p);
}

/* Someone left the room: they no longer drive a kart. */
function leaving(key) {
  removeOther(key);
  for (const st of objectStates.values()) {
    if (st.kind === 'kart' && st.driver === key) {
      st.driver = null;
      if (objectHandler) objectHandler(st);
    }
  }
}

function makeOther(p) {
  const obj = new THREE.Group();
  obj.position.set(p.x, p.y, p.z);
  obj.rotation.y = p.yaw + Math.PI;
  group.add(obj);
  const label = makeLabel(p.name);
  obj.add(label);
  const o = {
    obj, body: null, baseY: 1, isPlaceholder: true, retry: performance.now(),
    look: p.look, lookKey: JSON.stringify(p.look ?? {}), driving: !!p.driving, rider: !!p.rider,
    name: p.name, label,
    x: p.x, y: p.y, z: p.z, yaw: p.yaw,
    tx: p.x, ty: p.y, tz: p.z, tyaw: p.yaw,
  };
  setBody(o, makeBody(p.look));
  applySeat(o);
  return o;
}

/* The visitor's model, in the look they chose. A blue stand-in until that model is loaded. */
function makeBody(look) {
  const gender = look?.gender ?? 'male';
  const copy = avatarRef && avatarRef.copy ? avatarRef.copy(gender) : null;
  if (copy) {
    avatarRef.paint(copy, look ?? {});
    return { body: copy, real: true, baseY: copy.scale.y };
  }
  if (avatarRef?.ensure) avatarRef.ensure(gender);
  return { body: placeholder(), real: false, baseY: 1 };
}

function setBody(o, r) {
  if (o.body) o.obj.remove(o.body);
  o.body = r.body;
  o.baseY = r.baseY;
  o.isPlaceholder = !r.real;
  o.obj.add(o.body);
  applySeat(o);
}

/* Sitting in a kart: the body is lowered and made shorter, and the name is raised. */
function applySeat(o) {
  if (!o.body) return;
  o.body.visible = !(o.driving && o.rider);
  o.body.position.y = o.driving ? -0.35 : 0;
  o.body.scale.y = o.baseY * (o.driving ? 0.65 : 1);
  if (o.label) o.label.position.y = o.driving ? 1.5 : 2.2;
}

function placeholder() {
  const m = new THREE.Mesh(
    new THREE.CylinderGeometry(0.25, 0.25, 1.75, 12),
    new THREE.MeshStandardMaterial({ color: 0x6aa0c8 })
  );
  m.position.y = 0.875;
  return m;
}

function makeLabel(name) {
  const c = document.createElement('canvas');
  c.width = 256; c.height = 64;
  const g = c.getContext('2d');
  g.fillStyle = 'rgba(20, 24, 22, 0.8)';
  g.fillRect(0, 0, 256, 64);
  g.fillStyle = '#ece6d8';
  g.font = 'bold 30px sans-serif';
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  g.fillText(String(name).slice(0, 18), 128, 34);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, transparent: true, depthTest: false }));
  sprite.scale.set(1.2, 0.3, 1);
  sprite.position.y = 2.2;
  return sprite;
}

function setLabel(o, name) {
  o.name = name;
  o.obj.remove(o.label);
  o.label = makeLabel(name);
  o.obj.add(o.label);
  applySeat(o);
}

function removeOther(id) {
  const o = others.get(id);
  if (!o) return;
  group.remove(o.obj);
  others.delete(id);
  updateCount();
}

function clearOthers() {
  for (const id of [...others.keys()]) removeOther(id);
}

/* The counter lists the names of everyone in this room. */
function updateCount() {
  if (!countEl || !configured) return;
  if (!channel) { show(''); return; }
  const names = Object.values(channel.presenceState()).flat().map((m) => m.name).filter(Boolean);
  show(names.length <= 1 ? 'Only you here' : `${names.length} people here: ${names.join(', ')}`);
}

function show(text) {
  if (!countEl) return;
  countEl.textContent = text;
  countEl.hidden = !text;
}
