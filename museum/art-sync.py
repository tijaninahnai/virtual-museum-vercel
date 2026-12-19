"""Put pictures and videos in the folder of their room, then run this script.
  art/terminal/  art/bromo/  art/barelang/  art/north-gallery/  art/ijen/  art/tumpak/  art/mall/  art/prambanan/
The script gives each file a free number for its room (e.g. bromo_4_my-photo.jpg), converts HEIC to JPEG,
resizes big pictures, moves everything into art/, rebuilds art/index.json and adds frames where a room needs them.
Originals are copied to ~/museum-art-backup first. Safe to run again. Run from the museum folder:
python3 art-sync.py"""
import json, re, shutil, sys
from pathlib import Path

ART, ROOMS_JSON = Path('art'), Path('data/rooms.json')
BACKUP = Path.home() / 'museum-art-backup'
IMAGE_EXT = {'.jpg', '.jpeg', '.png', '.webp'}
VIDEO_EXT = {'.mp4', '.webm'}
HEIC_EXT = {'.heic', '.heif'}
# folder -> (prefix used in file names, room id)
FOLDERS = {
    'terminal': ('airport', 'terminal'), 'bromo': ('bromo', 'bromo'), 'barelang': ('barelang', 'barelang'),
    'north-gallery': ('north', 'north-gallery'), 'ijen': ('ijen', 'ijen'), 'tumpak': ('tumpak', 'tumpak'),
    'mall': ('mall', 'mall'), 'prambanan': ('prambanan', 'prambanan'),
}
# the words the rooms use for their pictures, so a root file gets the right room
ROOM_WORDS = {
    'terminal': ['airport', 'terminal'], 'barelang': ['barelang', 'bridge'], 'bromo': ['bromo'],
    'ijen': ['ijen', 'kawah'], 'tumpak': ['tumpak', 'sewu'], 'north-gallery': ['north', 'gallery'],
    'mall': ['mall', 'shopping', 'cinema', 'bowling', 'ice', 'rink', 'piste'], 'prambanan': ['prambanan', 'temple'],
}
NEW_FRAMES = {   # frames added where a room has fewer frames than pictures (same positions as before)
    'terminal': [{"x": 5.6, "y": 1.8, "z": 12.5, "ry": -1.5708, "w": 3},
                 {"x": 5.6, "y": 1.8, "z": -13, "ry": -1.5708, "w": 2.2}],
    'barelang': [{"x": -24, "y": 1.5, "z": -1.15, "ry": 0, "w": 1.1}, {"x": -8, "y": 1.5, "z": -1.15, "ry": 0, "w": 1.1},
                 {"x": 12, "y": 1.5, "z": -1.15, "ry": 0, "w": 1.1}, {"x": -18, "y": 1.5, "z": 1.15, "ry": 3.14159, "w": 1.1},
                 {"x": 0, "y": 1.5, "z": 1.15, "ry": 3.14159, "w": 1.1}, {"x": 16, "y": 1.5, "z": 1.15, "ry": 3.14159, "w": 1.1}],
}
MAX_SIDE = 1600


def fail(msg):
    sys.exit(f'Stopped: {msg}')


def room_of(name):
    first = re.split(r'[_.\-]', name.lower())[0]
    for room, words in ROOM_WORDS.items():
        if first in words:
            return room
    return None


def number_of(name):
    m = re.match(r'[^_]+_(\d+)', name)
    return int(m.group(1)) if m else None


def clean(stem):
    s = re.sub(r'[^a-z0-9]+', '-', stem.lower()).strip('-')
    return s or 'photo'


def next_number(prefix):
    nums = [number_of(p.name) for p in ART.iterdir() if p.is_file() and p.name.lower().startswith(prefix + '_')]
    nums = [n for n in nums if n is not None]
    return (max(nums) if nums else 0) + 1


def convert_image(src, out):
    from PIL import Image, ImageOps
    try:
        from pillow_heif import register_heif_opener
        register_heif_opener()             # lets PIL open HEIC photos
    except ImportError:
        pass
    im = ImageOps.exif_transpose(Image.open(src)).convert('RGB')
    scale = min(1.0, MAX_SIDE / max(im.size))
    if scale < 1.0:
        im = im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)
    im.save(out, 'JPEG', quality=82, optimize=True, progressive=True)


def main():
    if not ART.is_dir() or not ROOMS_JSON.exists():
        fail('art/ or data/rooms.json not found. Run this from the museum folder.')
    BACKUP.mkdir(parents=True, exist_ok=True)
    for folder in FOLDERS:                       # the folders exist and git keeps them (empty folders are not kept otherwise)
        d = ART / folder
        d.mkdir(parents=True, exist_ok=True)
        (d / '.gitkeep').touch()

    report = []
    for folder, (prefix, room) in FOLDERS.items():
        for src in sorted((ART / folder).iterdir()):
            if src.name.startswith('.') or not src.is_file():
                continue
            ext = src.suffix.lower()
            if ext not in IMAGE_EXT | VIDEO_EXT | HEIC_EXT:
                report.append(f'skipped {folder}/{src.name} (not a picture or video)')
                continue
            n = next_number(prefix)
            stem = clean(src.stem)
            (BACKUP / folder).mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, BACKUP / folder / src.name)
            if ext in HEIC_EXT or ext in {'.jpg', '.jpeg'}:          # every JPEG is resized and re-saved
                out_ext = '.jpg'
                dest = ART / f'{prefix}_{n}_{stem}{out_ext}'
                try:
                    convert_image(src, dest)
                except Exception as e:
                    fail(f'could not convert {folder}/{src.name}: {e}. Install with: pip install pillow-heif --break-system-packages')
            else:
                dest = ART / f'{prefix}_{n}_{stem}{ext}'
                shutil.move(str(src), dest)
            if dest.exists() and src.exists() and src != dest:
                src.unlink()
            report.append(f'{folder}/{src.name} -> art/{dest.name}')

    # root-level HEIC files (dropped straight into art/)
    for src in sorted(ART.iterdir()):
        if src.is_file() and src.suffix.lower() in HEIC_EXT:
            room = room_of(src.name)
            prefix = (room and next(p for p, r in FOLDERS.values() if r == room)) or src.stem.split('_')[0]
            dest = ART / f'{prefix}_{next_number(prefix)}_{clean(src.stem)}.jpg'
            convert_image(src, dest)
            src.unlink()
            report.append(f'converted art/{src.name} -> art/{dest.name}')

    # index.json: every picture and video in art/
    names = sorted(p.name for p in ART.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXT | VIDEO_EXT)
    index = ART / 'index.json'
    old = json.loads(index.read_text()) if index.exists() else []
    if sorted(old) != names:
        index.write_text(json.dumps(names, indent=1) + '\n')
        report.append(f'index.json now lists {len(names)} files')

    # frames: one per picture in each room
    data = json.loads(ROOMS_JSON.read_text(encoding='utf-8'))
    count = {}
    for n in names:
        r = room_of(n)
        if r:
            count[r] = count.get(r, 0) + 1
    changed = False
    for room, n in sorted(count.items()):
        r = next((x for x in data['rooms'] if x['id'] == room), None)
        if r is None:
            report.append(f'warning: {n} pictures for "{room}", but that room is not in rooms.json')
            continue
        frames = r.setdefault('frames', [])
        extra = [f for f in NEW_FRAMES.get(room, []) if not any(abs(g['x'] - f['x']) < 0.01 and abs(g['z'] - f['z']) < 0.01 for g in frames)]
        while len(frames) < n and extra:
            frames.append(extra.pop(0))
            changed = True
        status = 'ok' if len(frames) >= n else f'{n - len(frames)} picture(s) without a frame'
        report.append(f'{room}: {n} pictures, {len(frames)} frames: {status}')
    if changed:
        shutil.copy2(ROOMS_JSON, BACKUP / 'rooms.json')
        ROOMS_JSON.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
        report.append('rooms.json: frames added')

    print('\n'.join(report) if report else 'nothing new to do')
    print('Originals are in', BACKUP)


if __name__ == '__main__':
    main()
