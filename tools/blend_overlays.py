"""Rebuild HD overlay crops on top of a regenerated HD background.

Usage: blend_overlays.py MANIFEST BG_ORIG_DIR OVL_ORIG_DIR OVL_HD_DIR NEW_BG_DIR OUT_DIR

Pixels the animation leaves untouched come from the new background, so the crop matches it;
changed pixels come from the upscaled overlay, with a soft mask between them.
"""
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

THRESHOLD = 12


def main():
    manifest, bg_orig, ovl_orig, ovl_hd, new_bg, out_dir = sys.argv[1:7]
    os.makedirs(out_dir, exist_ok=True)
    backgrounds = {}
    done = 0
    for line in open(manifest):
        name, bg, x, y, w, h = line.split()
        x, y, w, h = int(x), int(y), int(w), int(h)
        bg_path = os.path.join(new_bg, bg + '.png')
        if not os.path.exists(bg_path):
            continue
        if bg not in backgrounds:
            backgrounds[bg] = (np.array(Image.open(os.path.join(bg_orig, bg + '.png')).convert('RGB'), np.int32),
                               Image.open(bg_path).convert('RGB'))
        lo_bg, hd_bg = backgrounds[bg]
        scale = hd_bg.width // lo_bg.shape[1]
        lo_ovl = np.array(Image.open(os.path.join(ovl_orig, name + '.png')).convert('RGB'), np.int32)
        changed = np.abs(lo_ovl - lo_bg[y:y + h, x:x + w]).max(-1) > THRESHOLD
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
