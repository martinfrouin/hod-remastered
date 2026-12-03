"""Turn AI-upscaled sprites into HD palette maps that hode recolors with the current palette.

Each HD pixel is stored as a blend of two palette indices (R, G = indices, B = blend weight of G,
A = coverage). Both indices come from the opaque pixels of the 3x3 low-res neighbourhood and the
pair is the one whose color segment passes closest to the upscaled color, which keeps the
upscaler's gradients while staying valid for any palette.
"""
import itertools
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

SCALE = int(sys.argv[5]) if len(sys.argv) > 5 else 4
FAR = np.float32(1e12)


def snap(orig_path, idx_path, hd_path, out_path):
    orig = np.array(Image.open(orig_path).convert('RGBA'))
    la = np.array(Image.open(idx_path).convert('LA'))
    hd = np.array(Image.open(hd_path).convert('RGBA')).astype(np.float32)
    h, w = la.shape[:2]
    if hd.shape[0] != h * SCALE or hd.shape[1] != w * SCALE:
        return False
    idx = np.pad(la[..., 0], 1)
    opaque = np.pad(la[..., 1] > 0, 1)
    rgb = np.pad(orig[..., :3], ((1, 1), (1, 1), (0, 0))).astype(np.float32)
    colors, valid, indices = [], [], []
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            sl = (slice(1 + dy, 1 + dy + h), slice(1 + dx, 1 + dx + w))
            up = lambda a: np.repeat(np.repeat(a[sl], SCALE, 0), SCALE, 1)
            colors.append(up(rgb))
            valid.append(up(opaque))
            indices.append(up(idx))
    p = hd[..., :3]
    best_d = np.full(p.shape[:2], FAR, np.float32)
    best_a = np.zeros(p.shape[:2], np.uint8)
    best_b = np.zeros(p.shape[:2], np.uint8)
    best_t = np.zeros(p.shape[:2], np.float32)
    for a, b in itertools.combinations_with_replacement(range(9), 2):
        ca, seg = colors[a], colors[b] - colors[a]
        denom = (seg * seg).sum(-1)
        t = np.where(denom > 0, ((p - ca) * seg).sum(-1) / np.maximum(denom, 1), 0)
        t = np.clip(t, 0, 1)
        d = ((ca + t[..., None] * seg - p) ** 2).sum(-1)
        d = np.where(valid[a] & valid[b], d, FAR)
        better = d < best_d
        best_d[better] = d[better]
        best_a[better] = indices[a][better]
        best_b[better] = indices[b][better]
        best_t[better] = t[better]
    # upscalers keep the pixel staircase of small silhouettes: rebuild a smooth one from the mask
    mask = Image.fromarray((la[..., 1] > 0).astype(np.uint8) * 255)
    smooth = mask.resize((w * SCALE, h * SCALE), Image.BICUBIC).filter(ImageFilter.GaussianBlur(1.5))
    smooth = np.clip((np.array(smooth, np.float32) / 255 - 0.5) * 4 + 0.5, 0, 1)
    alpha = np.where(best_d < FAR, smooth * 255, 0).astype(np.uint8)
    out = np.dstack([best_a, best_b, (best_t * 255 + 0.5).astype(np.uint8), alpha])
    Image.fromarray(out, 'RGBA').save(out_path)
    return True


def main():
    orig_dir, idx_dir, hd_dir, out_dir = sys.argv[1:5]
    os.makedirs(out_dir, exist_ok=True)
    done = skipped = 0
    for name in sorted(os.listdir(hd_dir)):
        if not name.startswith('spr_') or not name.endswith('.png'):
            continue
        out = os.path.join(out_dir, 'sprhd_' + name[4:])
        if os.path.exists(out):
            continue
        ok = snap(os.path.join(orig_dir, name), os.path.join(idx_dir, name[:-4] + '_i.png'), os.path.join(hd_dir, name), out)
        done += ok
        skipped += not ok
    print(done, 'sprites snapped,', skipped, 'skipped')


main()
