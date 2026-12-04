"""Rebuild HD overlay crops on top of a regenerated HD background.

Usage: blend_overlays.py MANIFEST BG_ORIG_DIR OVL_ORIG_DIR OVL_HD_DIR NEW_BG_DIR OUT_DIR [--stable]

--stable ignores compression noise and uses one mask per animation (same background and rectangle).

Pixels the animation leaves untouched come from the new background, so the crop matches it;
changed pixels come from the upscaled overlay, with a soft mask between them.
"""
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

THRESHOLD = 12
STABLE_THRESHOLD = 24


def changed_mask(lo_ovl, lo_bg, stable):
    if not stable:
        return np.abs(lo_ovl - lo_bg).max(-1) > THRESHOLD
    m = Image.fromarray((np.abs(lo_ovl - lo_bg).max(-1) > STABLE_THRESHOLD).astype(np.uint8) * 255)
    return np.array(m.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))) > 0


def main():
    manifest, bg_orig, ovl_orig, ovl_hd, new_bg, out_dir = sys.argv[1:7]
    stable = '--stable' in sys.argv[7:]
    os.makedirs(out_dir, exist_ok=True)
    backgrounds = {}
    entries = []
    for line in open(manifest):
        name, bg, x, y, w, h = line.split()
        x, y, w, h = int(x), int(y), int(w), int(h)
        bg_path = os.path.join(new_bg, bg + '.png')
        if not os.path.exists(bg_path):
            continue
        lo_ovl = np.array(Image.open(os.path.join(ovl_orig, name + '.png')).convert('RGB'), np.int32)
        # an animation frame can look like another state of the same screen: build it on the closest one
        screen = bg.rsplit('_', 1)[0]
        best = None
        for f in sorted(os.listdir(new_bg)):
            v = f[:-4]
            if not f.endswith('.png') or v.rsplit('_', 1)[0] != screen or not os.path.exists(os.path.join(bg_orig, f)):
                continue
            if v not in backgrounds:
                backgrounds[v] = (np.array(Image.open(os.path.join(bg_orig, f)).convert('RGB'), np.int32),
                                  Image.open(os.path.join(new_bg, f)).convert('RGB'))
            d = np.abs(lo_ovl - backgrounds[v][0][y:y + h, x:x + w]).mean()
            if best is None or d < best[0]:
                best = (d, v)
        bg = best[1]
        entries.append((name, bg, x, y, w, h, changed_mask(lo_ovl, backgrounds[bg][0][y:y + h, x:x + w], stable)))
    union = {}
    if stable:
        for name, bg, x, y, w, h, changed in entries:
            key = (bg, x, y, w, h)
            union[key] = union[key] | changed if key in union else changed
    done = 0
    for name, bg, x, y, w, h, changed in entries:
        lo_bg, hd_bg = backgrounds[bg]
        scale = hd_bg.width // lo_bg.shape[1]
        if stable:
            changed = union[(bg, x, y, w, h)]
        mask = Image.fromarray(changed.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(3))
        mask = mask.resize((w * scale, h * scale), Image.BICUBIC).filter(ImageFilter.GaussianBlur(scale / 2))
        m = np.array(mask, np.float32)[..., None] / 255
        base = np.array(hd_bg.crop((x * scale, y * scale, (x + w) * scale, (y + h) * scale)), np.float32)
        anim = np.array(Image.open(os.path.join(ovl_hd, name + '.png')).convert('RGB').resize((w * scale, h * scale), Image.LANCZOS), np.float32)
        out = base * (1 - m) + anim * m
        Image.fromarray(np.clip(out + 0.5, 0, 255).astype(np.uint8)).save(os.path.join(out_dir, name + '.png'))
        done += 1
    print(done, 'overlays rebuilt')


main()
