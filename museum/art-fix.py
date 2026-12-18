"""Shows every picture in art/. Converts HEIC photos to JPEG, rebuilds art/index.json from the folder, and adds
picture frames where a room has fewer frames than pictures (the terminal and the bridge).
Run from the museum folder, after git pull:  python3 art-fix.py   (safe to run again, makes .bak copies)"""
import json, re, shutil, sys
from pathlib import Path

ART, ROOMS_JSON = Path('art'), Path('data/rooms.json')
BACKUP = Path.home() / 'museum-art-backup'
IMAGE_EXT = {'.jpg', '.jpeg', '.png', '.webp', '.gif'}
VIDEO_EXT = {'.mp4', '.webm'}
ROOM_WORDS = {   # the first word of a file name decides the room
    'terminal': ['airport', 'terminal'], 'barelang': ['barelang', 'bridge'], 'bromo': ['bromo'],
    'ijen': ['ijen', 'kawah'], 'tumpak': ['tumpak', 'sewu'], 'north-gallery': ['north', 'gallery'],
    'mall': ['mall', 'shopping', 'cinema', 'bowling', 'ice', 'rink', 'piste'],
    'prambanan': ['prambanan', 'temple'],
}
# Frames added where a room needs more. They are on the walls, away from the other things.
NEW_FRAMES = {
    'terminal': [
        {"x": 5.6, "y": 1.8, "z": 12.5, "ry": -1.5708, "w": 3},
        {"x": 5.6, "y": 1.8, "z": -13, "ry": -1.5708, "w": 2.2},
    ],
    'barelang': [   # the bridge: three frames on the north wall, three on the south wall
        {"x": -24, "y": 1.5, "z": -1.15, "ry": 0, "w": 1.1},
        {"x": -8, "y": 1.5, "z": -1.15, "ry": 0, "w": 1.1},
        {"x": 12, "y": 1.5, "z": -1.15, "ry": 0, "w": 1.1},
        {"x": -18, "y": 1.5, "z": 1.15, "ry": 3.14159, "w": 1.1},
        {"x": 0, "y": 1.5, "z": 1.15, "ry": 3.14159, "w": 1.1},
        {"x": 16, "y": 1.5, "z": 1.15, "ry": 3.14159, "w": 1.1},
    ],
}


def fail(msg):
    sys.exit(f'Stopped: {msg} Nothing was changed.')


def room_of(name):
    first = re.split(r'[_.\-]', name.lower())[0]
    for room, words in ROOM_WORDS.items():
        if first in words:
            return room
    return None


def number_of(name):
    m = re.match(r'[^_]+_(\d+)', name)
    return int(m.group(1)) if m else 10**6


def convert_heic(src):
    from pillow_heif import register_heif_opener
    from PIL import Image, ImageOps
    register_heif_opener()
    im = ImageOps.exif_transpose(Image.open(src)).convert('RGB')
    scale = min(1.0, 1600 / max(im.size))
    if scale < 1.0:
        im = im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)
    out = src.with_suffix('.jpg')
    im.save(out, 'JPEG', quality=82, optimize=True, progressive=True)
    return out


def main():
    if not ART.is_dir() or not ROOMS_JSON.exists():
        fail('art/ or data/rooms.json not found. Run this from the museum folder.')
    BACKUP.mkdir(parents=True, exist_ok=True)

    # 1. HEIC to JPEG
    for src in sorted(ART.iterdir()):
        if src.suffix.lower() == '.heic':
            try:
                out = convert_heic(src)
            except Exception as e:
                fail(f'could not convert {src.name}: {e}. Install with: pip install pillow-heif --break-system-packages')
            shutil.copy2(src, BACKUP / src.name)
            src.unlink()
            print(f'converted {src.name} -> {out.name}')

    # 2. index.json from the folder
    names = sorted(p.name for p in ART.iterdir()
                   if p.is_file() and p.suffix.lower() in IMAGE_EXT | VIDEO_EXT)
    index = ART / 'index.json'
    old = json.loads(index.read_text()) if index.exists() else []
    if sorted(old) != names:
        shutil.copy2(index, BACKUP / 'index.json') if index.exists() else None
        index.write_text(json.dumps(names, indent=1) + '\n')
        print(f'index.json now lists {len(names)} files (was {len(old)})')
    else:
        print(f'index.json already lists all {len(names)} files')

    # 3. frames: one per picture, in the order of their numbers
    data = json.loads(ROOMS_JSON.read_text(encoding='utf-8'))
    need = {}
    for n in names:
        room = room_of(n)
        if room:
            need.setdefault(room, []).append(n)
    changed = False
    for room, files in need.items():
        r = next((x for x in data['rooms'] if x['id'] == room), None)
        if r is None:
            print(f'warning: {len(files)} pictures for room "{room}", but the room is not in rooms.json')
            continue
        frames = r.setdefault('frames', [])
        extra = [f for f in NEW_FRAMES.get(room, []) if not any(
            abs(g['x'] - f['x']) < 0.01 and abs(g['z'] - f['z']) < 0.01 for g in frames)]
        while len(frames) < len(files) and extra:
            frames.append(extra.pop(0))
            changed = True
        status = 'ok' if len(frames) >= len(files) else f'{len(files) - len(frames)} picture(s) still have no frame'
        print(f'{room:14s} {len(files)} pictures, {len(frames)} frames: {status}')
    if changed:
        shutil.copy2(ROOMS_JSON, BACKUP / 'rooms.json')
        ROOMS_JSON.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
        print('rooms.json: frames added')
    print('Originals are in', BACKUP)


if __name__ == '__main__':
    main()
