#!/usr/bin/env python3
"""Render a teacher comment as a transparent RGBA image from a glyph library."""

import argparse
import json
import random
import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter


def parse_color(value):
    value = value.strip()
    if value.startswith("#"):
        hex_value = value[1:]
        if len(hex_value) == 3:
            hex_value = "".join(part * 2 for part in hex_value)
        if len(hex_value) != 6:
            raise ValueError("--ink-color must be R,G,B or #RRGGBB")
        return tuple(int(hex_value[index:index + 2], 16) for index in range(0, 6, 2))

    parts = [int(part) for part in value.split(",")]
    if len(parts) != 3:
        raise ValueError("--ink-color must be R,G,B or #RRGGBB")
    return tuple(max(0, min(255, part)) for part in parts)


def is_punctuation(char):
    return unicodedata.category(char).startswith("P")


def adjust_stroke_alpha(alpha, stroke_width):
    if abs(stroke_width) < 0.01:
        return alpha

    filter_class = ImageFilter.MaxFilter if stroke_width > 0 else ImageFilter.MinFilter
    amount = abs(stroke_width)
    steps = int(amount)
    fraction = amount - steps

    adjusted = alpha
    for _ in range(steps):
        adjusted = adjusted.filter(filter_class(3))
    if fraction:
        next_alpha = adjusted.filter(filter_class(3))
        adjusted = Image.blend(adjusted, next_alpha, fraction)
    return adjusted


def tint_glyph(glyph, color, opacity, stroke_width):
    alpha = glyph.getchannel("A")
    alpha = adjust_stroke_alpha(alpha, stroke_width)
    if opacity < 1:
        alpha = alpha.point(lambda value: int(value * opacity))
    out = Image.new("RGBA", glyph.size, color + (0,))
    out.putalpha(alpha)
    return out


def manual_punctuation(char, size, color, opacity, opacity_scale=0.52, stroke_width=0.0):
    alpha = int(255 * opacity * opacity_scale)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    stroke = max(1, int(round(size // 42 + stroke_width)))
    fill = color + (alpha,)

    if char == "，":
        x = int(size * 0.52)
        y = int(size * 0.74)
        r = max(2, size // 42)
        draw.ellipse((x - r, y - r, x + r, y + r), fill=fill)
        draw.line((x + r, y + r, x - r, y + int(size * 0.16)), fill=fill, width=stroke)
    elif char == "。":
        x = int(size * 0.52)
        y = int(size * 0.78)
        r = max(3, size // 22)
        draw.ellipse((x - r, y - r, x + r, y + r), outline=fill, width=stroke)
    elif char == "、":
        x = int(size * 0.48)
        y = int(size * 0.62)
        draw.line((x, y, x + int(size * 0.13), y + int(size * 0.22)), fill=fill, width=stroke)
    elif char == "！":
        x = int(size * 0.50)
        draw.line((x, int(size * 0.18), x - int(size * 0.04), int(size * 0.62)), fill=fill, width=stroke)
        r = max(2, size // 42)
        y = int(size * 0.78)
        draw.ellipse((x - r, y - r, x + r, y + r), fill=fill)
    elif char == "？":
        box = (int(size * 0.30), int(size * 0.15), int(size * 0.72), int(size * 0.58))
        draw.arc(box, start=205, end=35, fill=fill, width=stroke)
        draw.line((int(size * 0.52), int(size * 0.58), int(size * 0.48), int(size * 0.68)), fill=fill, width=stroke)
        r = max(2, size // 42)
        y = int(size * 0.80)
        x = int(size * 0.47)
        draw.ellipse((x - r, y - r, x + r, y + r), fill=fill)
    elif char == "：":
        x = int(size * 0.50)
        r = max(2, size // 42)
        for y in (int(size * 0.40), int(size * 0.72)):
            draw.ellipse((x - r, y - r, x + r, y + r), fill=fill)
    elif char == "；":
        x = int(size * 0.50)
        r = max(2, size // 42)
        y1 = int(size * 0.42)
        y2 = int(size * 0.72)
        draw.ellipse((x - r, y1 - r, x + r, y1 + r), fill=fill)
        draw.ellipse((x - r, y2 - r, x + r, y2 + r), fill=fill)
        draw.line((x + r, y2 + r, x - r, y2 + int(size * 0.16)), fill=fill, width=stroke)
    else:
        return None

    return canvas


def load_library(library_dir):
    library_dir = Path(library_dir)
    manifest = json.load(open(library_dir / "manifest.json", encoding="utf-8"))
    return library_dir, manifest


def tokenize(text):
    return list(text)


def layout_tokens(tokens, manifest, font_size, max_width, letter_spacing):
    lines = []
    line = []
    x = 0.0
    for char in tokens:
        if char == "\n":
            lines.append(line)
            line = []
            x = 0.0
            continue
        if char.isspace():
            advance = font_size * 0.42
        else:
            meta = manifest["glyphs"].get(char)
            advance = font_size * (meta["advance"] if meta else (0.52 if is_punctuation(char) else 0.95))
        advance += letter_spacing
        if line and x + advance > max_width:
            lines.append(line)
            line = []
            x = 0.0
        line.append((char, x))
        x += advance
    if line:
        lines.append(line)
    return lines


def render_comment(
    text,
    library_dir,
    manifest,
    font_size,
    max_width,
    line_height,
    letter_spacing,
    ink_color,
    opacity,
    punctuation_opacity_scale,
    stroke_width,
    jitter,
    rotate,
    seed,
):
    rng = random.Random(seed)
    tokens = tokenize(text)
    lines = layout_tokens(tokens, manifest, font_size, max_width, letter_spacing)
    canvas_width = int(max_width)
    canvas_height = int(max(1, len(lines)) * font_size * line_height)
    canvas = Image.new("RGBA", (canvas_width, canvas_height), (0, 0, 0, 0))

    missing = []
    baseline_pad = int(font_size * 0.08)

    for row, line in enumerate(lines):
        y = int(row * font_size * line_height)
        for char, x in line:
            if char.isspace():
                continue
            glyph = manual_punctuation(
                char,
                font_size,
                ink_color,
                opacity,
                punctuation_opacity_scale,
                stroke_width,
            )
            if glyph is None:
                meta = manifest["glyphs"].get(char)
                if not meta:
                    missing.append(char)
                    continue
                glyph = Image.open(library_dir / meta["file"]).convert("RGBA")
                glyph = glyph.resize((font_size, font_size), Image.Resampling.LANCZOS)
                glyph = tint_glyph(glyph, ink_color, opacity, stroke_width)
            if rotate:
                angle = rng.uniform(-rotate, rotate)
                glyph = glyph.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC)
            dx = rng.randint(-jitter, jitter) if jitter else 0
            dy = rng.randint(-jitter, jitter) if jitter else 0
            px = int(x) + dx
            py = y + baseline_pad + dy
            canvas.alpha_composite(glyph, (px, py))

    bbox = canvas.getbbox()
    if bbox:
        canvas = canvas.crop(bbox)
    return canvas, sorted(set(missing))


def save_comment(
    text,
    library_dir,
    manifest,
    output,
    font_size,
    max_width,
    line_height,
    letter_spacing,
    ink_color,
    opacity,
    punctuation_opacity_scale,
    stroke_width,
    jitter,
    rotate,
    seed,
):
    canvas, missing = render_comment(
        text=text,
        library_dir=library_dir,
        manifest=manifest,
        font_size=font_size,
        max_width=max_width,
        line_height=line_height,
        letter_spacing=letter_spacing,
        ink_color=ink_color,
        opacity=opacity,
        punctuation_opacity_scale=punctuation_opacity_scale,
        stroke_width=stroke_width,
        jitter=jitter,
        rotate=rotate,
        seed=seed,
    )
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output)
    return missing


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--library-dir", required=True)
    parser.add_argument("--text", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--font-size", type=int, default=96)
    parser.add_argument("--max-width", type=int, default=900)
    parser.add_argument("--line-height", type=float, default=1.18)
    parser.add_argument("--letter-spacing", type=float, default=2.0)
    parser.add_argument("--ink-color", default="190,24,24")
    parser.add_argument("--opacity", type=float, default=0.92)
    parser.add_argument("--punctuation-opacity-scale", type=float, default=0.7)
    parser.add_argument("--stroke-width", type=float, default=0.0)
    parser.add_argument("--jitter", type=int, default=2)
    parser.add_argument("--rotate", type=float, default=1.5)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()

    library_dir, manifest = load_library(args.library_dir)
    missing = save_comment(
        text=args.text,
        library_dir=library_dir,
        manifest=manifest,
        output=args.output,
        font_size=args.font_size,
        max_width=args.max_width,
        line_height=args.line_height,
        letter_spacing=args.letter_spacing,
        ink_color=parse_color(args.ink_color),
        opacity=args.opacity,
        punctuation_opacity_scale=args.punctuation_opacity_scale,
        stroke_width=args.stroke_width,
        jitter=args.jitter,
        rotate=args.rotate,
        seed=args.seed,
    )
    print(f"wrote {args.output}")
    if missing:
        print("missing glyphs:", "".join(missing))


if __name__ == "__main__":
    main()
