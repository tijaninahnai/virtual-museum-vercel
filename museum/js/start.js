/* The start screen: your name and your visitor, then Start.
   The first room loads behind it, and the screen closes when you press Start and the room is ready. */
import { setName } from './multiplayer.js';
import { bindPanel } from './avatar.js';

export function setupStart(avatar, roomReady) {
  const screen = document.getElementById('start');
  const nameEl = document.getElementById('startName');
  const go = document.getElementById('startGo');
  const status = document.getElementById('startStatus');
  const creator = document.getElementById('creator');
  const slot = document.getElementById('startSlot');
  let pressed = false;

  nameEl.value = localStorage.getItem('museumName') || '';
  slot.appendChild(creator);
  creator.hidden = false;
  bindPanel(avatar);
  avatar.ensure('female');                       // load the other visitor too, so others can see her

  go.onclick = () => {
    const name = nameEl.value.trim().slice(0, 20) || 'Visitor';
    localStorage.setItem('museumName', name);
    setName(name);
    pressed = true;
    go.disabled = true;
    status.textContent = 'Loading the airport…';
  };

  const timer = setInterval(() => {
    if (pressed && roomReady()) {
      clearInterval(timer);
      document.body.appendChild(creator);       // the Customize button can reopen it later
      creator.hidden = true;
      screen.hidden = true;
    }
  }, 200);

  return { isOpen: () => !screen.hidden };
}
