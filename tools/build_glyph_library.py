#!/usr/bin/env python3
"""Normalize generated MX-Font glyphs into a reusable glyph library."""

import argparse
import json
import sys
import unicodedata
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def is_cjk(char):
    return "\u4e00" <= char <= "\u9fff"


def glyph_filename(char):
    if is_cjk(char):
        return f"{char}.png"
    return f"u{ord(char):04X}.png"


def alpha_bbox(alpha, threshold=8):
    ys, xs = np.where(alpha > threshold)
    if len(xs) == 0:
        return None
    return [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]


def remove_tiny_components(alpha, min_area=16):
    mask = alpha > 0
    labels, count = ndimage.label(mask)
    if count == 0:
        return alpha
    areas = np.bincount(labels.ravel())
    keep = areas >= min_area
    keep[0] = False
    cleaned = np.where(keep[labels], alpha, 0).astype(np.uint8)
    return cleaned


def normalize_glyph(src_path):
    image = Image.open(src_path).convert("L").resize((128, 128), Image.Resampling.LANCZOS)
    lum = np.asarray(image).astype(np.uint8)
    alpha = (255 - lum).clip(0, 255).astype(np.uint8)
    alpha[alpha < 18] = 0
    alpha = remove_tiny_components(alpha)

    rgba = np.zeros((128, 128, 4), dtype=np.uint8)
    rgba[..., 3] = alpha
    out = Image.fromarray(rgba, mode="RGBA")
    bbox = alpha_bbox(alpha)
    return out, bbox


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--generated-dir", required=True, help="Directory containing char-named MX-Font PNGs.")
    parser.add_argument("--output-dir", required=True, help="Output glyph library directory.")
    parser.add_argument("--teacher-id", default=None)
    args = parser.parse_args()

    generated_dir = Path(args.generated_dir)
    output_dir = Path(args.output_dir)
    glyph_dir = output_dir / "glyphs"
    glyph_dir.mkdir(parents=True, exist_ok=True)
    for old_png in glyph_dir.glob("*.png"):
        old_png.unlink()

    entries = {}
    missing_bbox = []

    for src_path in sorted(generated_dir.glob("*.png")):
        char = src_path.stem
        if len(char) != 1:
            continue
        filename = glyph_filename(char)
        glyph, bbox = normalize_glyph(src_path)
        glyph.save(glyph_dir / filename)
        if bbox is None:
            missing_bbox.append(char)
            bbox = [0, 0, 128, 128]
        width = max(1, bbox[2] - bbox[0])
        category = unicodedata.category(char)
        advance = 0.52 if category.startswith("P") else 0.95
        entries[char] = {
            "file": f"glyphs/{filename}",
            "codepoint": f"U+{ord(char):04X}",
            "bbox": bbox,
            "advance": advance,
            "tile_size": [128, 128],
            "ink_width_ratio": round(width / 128, 4),
        }

    manifest = {
        "teacher_id": args.teacher_id or generated_dir.name,
        "format": "rgba-alpha-mask-v1",
        "glyph_count": len(entries),
        "tile_size": [128, 128],
        "glyphs": entries,
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"wrote {len(entries)} glyphs to {glyph_dir}")
    print(f"manifest {output_dir / 'manifest.json'}")
    if missing_bbox:
        print(f"empty glyph warning: {''.join(missing_bbox)}")


if __name__ == "__main__":
    main()
