#!/bin/bash
# Run from the museum folder:  bash start.sh
# Applies the updates in order (each is safe to run again), checks the syntax, starts the server.
cd "$(dirname "$0")" || exit 1
for s in update-station.py board-prompt.py station-ride.py motorbike-through.py prambanan-paths.py; do
  python3 "$s" || { echo "The update $s stopped. Nothing was changed. Send this message."; exit 1; }
done
for f in js/rooms.js js/main.js js/avatar.js; do
  [ -f "$f" ] || continue
  cp "$f" /tmp/check.mjs && node --check /tmp/check.mjs && echo "syntax ok: $f" || { echo "syntax error in $f"; exit 1; }
done
echo "Open port 8000 in the Codespaces Ports tab. Press Ctrl+C here to stop."
exec python3 -m http.server 8000
