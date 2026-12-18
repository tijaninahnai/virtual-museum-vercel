#!/usr/bin/env python3
"""Makes the pictures and videos in art/ smaller. The file names stay the same, because the rooms find pictures by name.
- Pictures: at most 1600 px on the long side (2048 px for the window view and murals), re-saved with a little less quality.
- Videos: at most 720 px high, no sound (the museum mutes every video), H.264 for .mp4 and VP9 for .webm.
Originals are copied to ~/museum-media-backup first. A file is replaced only if the new one is smaller.
Each file is handled once; run it again after adding new pictures or videos.
Run from the museum folder:  python3 shrink-media.py"""
import argparse, json, re, shutil, subprocess, sys
from pathlib import Path

IMAGE_EXT = {'.jpg', '.jpeg', '.png', '.webp'}
VIDEO_EXT = {'.mp4', '.webm'}
BIG = re.compile(r'sunset|bromo|mural|window', re.I)   # seen large on the wall: keep more detail
MAX_SIDE, MAX_SIDE_BIG, MAX_HEIGHT, JPEG_QUALITY = 1600, 2048, 720, 82


def human(n):
    return f'{n / 1024 / 1024:.2f} MB' if n >= 1024 * 1024 else f'{n / 1024:.0f} KB'


def shrink_image(src, tmp):
    from PIL import Image, ImageOps
    im = ImageOps.exif_transpose(Image.open(src))
    limit = MAX_SIDE_BIG if BIG.search(src.name) else MAX_SIDE
    scale = min(1.0, limit / max(im.size))
    if scale < 1.0:
        im = im.resize((max(1, round(im.width * scale)), max(1, round(im.height * scale))), Image.LANCZOS)
    extra = {'icc_profile': im.info['icc_profile']} if im.info.get('icc_profile') else {}
    ext = src.suffix.lower()
    if ext in ('.jpg', '.jpeg'):
        if im.mode not in ('RGB', 'L'):
            im = im.convert('RGB')
        im.save(tmp, 'JPEG', quality=JPEG_QUALITY, optimize=True, progressive=True, **extra)
    elif ext == '.png':
        im.save(tmp, 'PNG', optimize=True, **extra)
    elif ext == '.webp':
        im.save(tmp, 'WEBP', quality=JPEG_QUALITY, method=6, **extra)


def shrink_video(src, tmp):
    if src.suffix.lower() == '.mp4':
        codec = ['-c:v', 'libx264', '-crf', '28', '-preset', 'slow', '-pix_fmt', 'yuv420p', '-movflags', '+faststart']
    else:
        codec = ['-c:v', 'libvpx-vp9', '-crf', '38', '-b:v', '0', '-row-mt', '1']
    cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-i', str(src), '-an',
           '-vf', f'scale=-2:min({MAX_HEIGHT}\\,ih)'] + codec + [str(tmp)]
    if subprocess.run(cmd).returncode != 0:
        raise RuntimeError('ffmpeg could not convert this file')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('folder', nargs='?', default='art')
    ap.add_argument('--backup', default=str(Path.home() / 'museum-media-backup'))
    a = ap.parse_args()
    art, backup = Path(a.folder), Path(a.backup)
    if not art.is_dir():
        sys.exit(f'No folder "{art}". Run this from the museum folder.')
    try:
        import PIL  # noqa: F401
    except ImportError:
        sys.exit('Pillow is missing. Install it with:  pip install pillow --break-system-packages')
    has_video = any(p.suffix.lower() in VIDEO_EXT for p in art.iterdir())
    if has_video and shutil.which('ffmpeg') is None:
        sys.exit('ffmpeg is missing. Install it with:  sudo apt-get install -y ffmpeg')

    backup.mkdir(parents=True, exist_ok=True)
    manifest = backup / 'done.json'
    done = set(json.loads(manifest.read_text())) if manifest.exists() else set()
    rows, total_before, total_after = [], 0, 0
    for src in sorted(art.iterdir()):
        ext = src.suffix.lower()
        if not src.is_file() or (ext not in IMAGE_EXT and ext not in VIDEO_EXT):
            continue
        before = src.stat().st_size
        if src.name in done:
            rows.append((src.name, before, before, 'already done'))
            total_before += before; total_after += before
            continue
        if not (backup / src.name).exists():
            shutil.copy2(src, backup / src.name)
        tmp = src.with_name(src.stem + '.part' + ext)
        try:
            if ext in IMAGE_EXT:
                shrink_image(src, tmp)
            else:
                shrink_video(src, tmp)
        except Exception as e:
            if tmp.exists():
                tmp.unlink()
            rows.append((src.name, before, before, f'skipped: {e}'))
            total_before += before; total_after += before
            continue
        after = tmp.stat().st_size
        if after < before:
            tmp.replace(src)
            status = 'smaller'
        else:
            tmp.unlink()
            after, status = before, 'kept (already small)'
        done.add(src.name)
        rows.append((src.name, before, after, status))
        total_before += before; total_after += after
    manifest.write_text(json.dumps(sorted(done)))

    print(f'{"file":32s} {"before":>10s} {"after":>10s}  status')
    for name, b, af, status in rows:
        print(f'{name:32s} {human(b):>10s} {human(af):>10s}  {status}')
    if total_before:
        print(f'\ntotal: {human(total_before)} -> {human(total_after)} '
              f'({100 * (1 - total_after / total_before):.0f}% smaller)')
    print('Originals are in', backup)


if __name__ == '__main__':
    main()
