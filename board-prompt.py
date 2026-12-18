"""Boarding becomes a deliberate action. When the train has stopped and you stand at its door, a
'Board the train (E)' button appears. Press E or tap the button. Other doors still open when you walk through.
Run from the museum folder:  python3 board-prompt.py   (safe to run again, makes a .bak copy)"""
import os, shutil, sys

MAIN_JS = 'js/main.js'
START_FN = 'function checkDoors() {'
STALE_COMMENT = '/* Walking into a doorway starts the transition. */'
END = '/* A moving walkway carries the visitor'

NEW_BLOCK = """const boardPrompt = document.createElement('button');
boardPrompt.textContent = 'Board the train (E)';
Object.assign(boardPrompt.style, {
  position: 'fixed', left: '50%', bottom: '18%', transform: 'translateX(-50%)', zIndex: '20',
  padding: '12px 22px', borderRadius: '999px', border: '0', background: '#ffc857', color: '#111',
  font: '600 16px system-ui, sans-serif', cursor: 'pointer', display: 'none',
  boxShadow: '0 4px 18px rgba(0,0,0,.35)',
});
document.body.appendChild(boardPrompt);
boardPrompt.addEventListener('click', () => boardTrain());
addEventListener('keydown', (e) => {
  if (e.key.toLowerCase() === 'e' && boardPrompt.style.display !== 'none') boardTrain();
});

/* Doors you open by walking through them. The train door is different: a prompt shows, and E or the button boards. */
function checkDoors() {
  const { x, z } = player.state;
  const near = (d, r) => Math.hypot(x - d.trigger.x, z - d.trigger.z) < r;
  const free = !viewer.isOpen() && !(startScreen && startScreen.isOpen());
  const board = current.res.doors.find((d) => d.board);
  const canBoard = !!board && free && !driving && current.res.trainArrived && near(board, 2.2);
  boardPrompt.style.display = canBoard ? 'block' : 'none';

  const door = current.res.doors.find((d) => !d.board && near(d, d.radius));
  if (!door) {
    armed = true;
    return;
  }
  if (armed) {
    armed = false;
    enterRoom(door.to, door.spawn);
  }
}

/* Gets on the train: the doors shut, the train leaves, and the room changes. */
function boardTrain() {
  if (busy || !current || driving) return;
  const board = current.res.doors.find((d) => d.board);
  if (!board || !current.res.trainArrived) return;
  boardPrompt.style.display = 'none';
  enterRoom(board.to, board.spawn, true);
}

"""


def fail(msg):
    sys.exit(f'Stopped: {msg} Nothing was changed.')


def main():
    if not os.path.exists(MAIN_JS):
        fail(f'{MAIN_JS} not found. Run this from the museum folder.')
    text = open(MAIN_JS, encoding='utf-8').read()
    if 'function boardTrain()' in text:
        print('The board prompt is already in main.js. Nothing to do.')
        return
    if text.count(START_FN) != 1:
        fail(f'"{START_FN}" was found {text.count(START_FN)} times.')
    if text.count(END) != 1:
        fail(f'"{END}" was found {text.count(END)} times.')
    a, b = text.index(START_FN), text.index(END)
    if b < a:
        fail('the blocks in main.js are in an unexpected order.')
    c = text.rfind(STALE_COMMENT, 0, a)            # the old comment directly above checkDoors goes too
    if c != -1 and text[c + len(STALE_COMMENT):a].strip() == '':
        a = c
    new_text = text[:a] + NEW_BLOCK + text[b:]
    shutil.copy(MAIN_JS, MAIN_JS + '.bak')
    open(MAIN_JS, 'w', encoding='utf-8').write(new_text)
    print('Done. The board prompt is in place. The .bak file is the copy from before this run.')


if __name__ == '__main__':
    main()
