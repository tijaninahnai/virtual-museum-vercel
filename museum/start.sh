#!/bin/bash
# Run from the museum folder:  bash start.sh
# 1. updates the Prambanan ride (safe to run again; if it fails, nothing is changed)
# 2. checks the syntax (a warning only, the server still starts)
# 3. starts the server on port 8000
cd "$(dirname "$0")" || exit 1
python3 prambanan-ride.py || echo "The ride update did not run. Nothing was changed. Send this message."
for f in js/rooms.js js/main.js js/avatar.js; do
  [ -f "$f" ] || continue
  cp "$f" /tmp/check.mjs && node --check /tmp/check.mjs && echo "syntax ok: $f" || echo "WARNING: syntax error in $f, send this message"
done
echo "Open port 8000 in the Codespaces Ports tab. Press Ctrl+C here to stop."
exec python3 -m http.server 8000
