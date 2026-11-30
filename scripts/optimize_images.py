"""
Generate web-optimized WebP copies of every PNG/JPEG under img/ into img_web/.

    img/dash_gallery/photo.jpg  ->  img_web/dash_gallery/photo.jpg.webp

(the original extension is kept so photo.jpg and photo.png never collide)

The originals in img/ are never modified. The site displays the img_web/ copy
(via webImg() in js/common.js) and falls back to the original if a copy is
missing; "click to enlarge" still opens the full-resolution original.

Run from the repo root after adding new images:

    python scripts/optimize_images.py

Only new or changed images are processed (based on modification time).
Requires Pillow (pip install pillow).
"""
import os
import sys
from concurrent.futures import ProcessPoolExecutor

from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = None  # some lab posters are >90 MP

SRC_DIR = 'img'
OUT_DIR = 'img_web'
EXTS = ('.png', '.jpg', '.jpeg')

MAX_EDGE = 2000          # long edge for photos/figures (sharp on 2x displays at site sizes)
MAX_EDGE_LARGE = 2400    # posters and the wide hero banner
QUALITY_PHOTO = 86       # JPEG sources
QUALITY_GRAPHIC = 90     # PNG sources (often diagrams with text)


def out_path_for(src):
    rel = os.path.relpath(src, SRC_DIR)
    return os.path.join(OUT_DIR, rel + '.webp')


def convert(src):
    dst = out_path_for(src)
    # A file copied in on Windows keeps its old modified time but gets a new
    # creation time (ctime), so compare against whichever is newer.
    src_time = max(os.path.getmtime(src), os.path.getctime(src))
    if os.path.exists(dst) and os.path.getmtime(dst) >= src_time:
        return None
    try:
        im = Image.open(src)
        im = ImageOps.exif_transpose(im)
        rel = os.path.relpath(src, SRC_DIR).replace('\\', '/')
        cap = MAX_EDGE_LARGE if rel.startswith('posters/') or rel.startswith('main_skku') else MAX_EDGE
        if max(im.size) > cap:
            im.thumbnail((cap, cap), Image.LANCZOS)

        has_alpha = im.mode in ('RGBA', 'LA') or (im.mode == 'P' and 'transparency' in im.info)
        im = im.convert('RGBA' if has_alpha else 'RGB')
        quality = QUALITY_GRAPHIC if src.lower().endswith('.png') else QUALITY_PHOTO

        os.makedirs(os.path.dirname(dst), exist_ok=True)
        im.save(dst, 'WEBP', quality=quality, method=6)
        return (src, os.path.getsize(src), os.path.getsize(dst))
    except Exception as e:  # keep going; the site falls back to the original
        return (src, -1, str(e))


def main():
    sources = []
    for root, _, files in os.walk(SRC_DIR):
        for f in files:
            if f.lower().endswith(EXTS):
                sources.append(os.path.join(root, f))

    done = before = after = 0
    with ProcessPoolExecutor() as pool:
        for res in pool.map(convert, sources, chunksize=4):
            if res is None:
                continue
            src, a, b = res
            if a < 0:
                print(f'FAILED {src}: {b}', file=sys.stderr)
                continue
            done += 1
            before += a
            after += b

    print(f'{len(sources)} images found, {done} converted')
    if done:
        print(f'{before / 1e6:.1f} MB -> {after / 1e6:.1f} MB')


if __name__ == '__main__':
    main()
