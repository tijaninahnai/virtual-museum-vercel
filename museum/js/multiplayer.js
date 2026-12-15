/* Multiplayer: the people in the same room see each other.
   Positions go through Supabase Realtime; no database table is needed. */
import * as THREE from 'three';
import { SUPABASE_URL, SUPABASE_KEY } from './config.js';

const SUPABASE_JS = 'https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.45.4/+esm';
const configured = !!SUPABASE_URL && !!SUPABASE_KEY && !SUPABASE_URL.includes('YOUR') && !SUPABASE_KEY.includes('YOUR');

let supabase = null;
let channel = null;
let roomId = null;
let wanted = null;          // the room to be in, once Supabase is ready
let scene = null;
let avatarRef = null;
let countEl = null;
let lastSend = 0;
let myName = 'Visitor';
const myId = sessionStorage.getItem('museumId') || (() => {
  const id = Math.random().toString(36).slice(2, 10);
  sessionStorage.setItem('museumId', id);
  return id;
})();
const others = new Map();
const group = new THREE.Group();     // everyone else, in the scene

export async function init(sceneRef, avatar) {
  scene = sceneRef;
  avatarRef = avatar;
  scene.add(group);
  countEl = document.getElementById('people');
  if (countEl) countEl.hidden = false;
  myName = localStorage.getItem('museumName') || '';
  if (!myName) {
    myName = (prompt('Your name in the museum?', 'Visitor') || 'Visitor').trim().slice(0, 20) || 'Visitor';
    localStorage.setItem('museumName', myName);
  }
  console.log('multiplayer: configured =', configured);
  if (!configured) { show('Multiplayer is off: add your Supabase keys in js/config.js'); return; }
  try {
    const { createClient } = await import(SUPABASE_JS);
    supabase = createClient(SUPABASE_URL, SUPABASE_KEY);
    if (wanted) connect(wanted);
  } catch (err) {
    console.error('multiplayer: could not start', err);
    show('Multiplayer could not start');
    console.warn('Supabase did not load', err);
  }
}

/* Called when you enter a room: you are now only with the people in that room. */
export function join(room) {
  wanted = room;
  if (supabase && room !== roomId) connect(room);
}

function connect(room) {
  if (channel) { supabase.removeChannel(channel); channel = null; }
  clearOthers();
  roomId = room;
  channel = supabase.channel(`museum:${room}`, { config: { broadcast: { self: false }, presence: { key: myId } } });
  channel
    .on('broadcast', { event: 'pose' }, ({ payload }) => onPose(payload))
    .on('presence', { event: 'sync' }, () => updateCount())
    .on('presence', { event: 'leave' }, ({ key }) => removeOther(key))
    .subscribe(async (status) => {
      console.log('multiplayer: room', room, status);
      if (status === 'SUBSCRIBED') {
        await channel.track({ name: myName });
        updateCount();
      }
    });
  updateCount();
}

/* Called every frame while you are in a room: sends your position, moves the others. */
export function frame(dt, me) {
  if (!channel || !roomId) return;
  const now = performance.now();
  if (now - lastSend > 125) {                                  // eight times a second
    lastSend = now;
    channel.send({
      type: 'broadcast', event: 'pose',
      payload: { id: myId, room: roomId, name: myName, x: me.x, y: me.y, z: me.z, yaw: me.yaw },
    });
  }
  const k = 1 - Math.exp(-dt * 12);                            // smooth movement between messages
  for (const [id, o] of others) {
    if (now - o.seen > 5000) { removeOther(id); continue; }    // gone quiet: they left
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
    o = makeOther(p);
    others.set(p.id, o);
    updateCount();
  }
  o.tx = p.x; o.ty = p.y; o.tz = p.z; o.tyaw = p.yaw;
  o.seen = performance.now();
  if (o.name !== p.name) setLabel(o, p.name);
}

function makeOther(p) {
  const obj = new THREE.Group();
  const body = (avatarRef && avatarRef.copy && avatarRef.copy()) || placeholder();
  obj.add(body);
  const label = makeLabel(p.name);
  label.position.y = 2.2;
  obj.add(label);
  group.add(obj);
  return {
    obj, name: p.name, label,
    x: p.x, y: p.y, z: p.z, yaw: p.yaw,
    tx: p.x, ty: p.y, tz: p.z, tyaw: p.yaw,
    seen: performance.now(),
  };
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
  g.fillText(name.slice(0, 18), 128, 34);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, transparent: true, depthTest: false }));
  sprite.scale.set(1.2, 0.3, 1);
  return sprite;
}

function setLabel(o, name) {
  o.name = name;
  o.obj.remove(o.label);
  o.label = makeLabel(name);
  o.label.position.y = 2.2;
  o.obj.add(o.label);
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

function updateCount() {
  if (!countEl || !configured) return;
  const n = channel ? Object.keys(channel.presenceState()).length : 0;
  if (!channel) show('');
  else if (n <= 1) show('Only you here');
  else show(`${n} people here`);
}

function show(text) {
  if (!countEl) return;
  countEl.textContent = text;
  countEl.hidden = !text;
}
