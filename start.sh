#!/bin/bash
# Run from the museum folder:  bash start.sh
# 1. station, train, Prambanan (safe to run again)
# 2. board prompt for the train (safe to run again)
# 3. syntax check, then the server on port 8000
cd "$(dirname "$0")" || exit 1
python3 update-station.py || { echo "The station update stopped. Nothing was changed. Send this message."; exit 1; }
python3 board-prompt.py || { echo "The board prompt update stopped. Nothing was changed. Send this message."; exit 1; }
for f in js/rooms.js js/main.js js/avatar.js; do
  [ -f "$f" ] || continue
  cp "$f" /tmp/check.mjs && node --check /tmp/check.mjs && echo "syntax ok: $f" || { echo "syntax error in $f"; exit 1; }
done
echo "Open port 8000 in the Codespaces Ports tab. Press Ctrl+C here to stop."
exec python3 -m http.server 8000
