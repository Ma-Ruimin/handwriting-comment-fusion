#!/usr/bin/env python3
"""Interactive paper comment composer."""

import base64
import io
import json
import unicodedata
from pathlib import Path

import numpy as np
from flask import Flask, jsonify, render_template, request
from PIL import Image, ImageFilter

from tools.render_comment_layout import load_library, parse_color, render_comment


ROOT = Path(__file__).resolve().parent
DEFAULT_LIBRARY = ROOT / "glyph_library" / "teacher_001"
OUTPUT_DIR = ROOT / "result" / "web_outputs"

app = Flask(
    __name__,
    template_folder=str(ROOT / "web" / "templates"),
    static_folder=str(ROOT / "web" / "static"),
)


def parse_bool(value, default=False):
    if value is None:
        return default
    return str(value).lower() in {"1", "true", "yes", "on"}


def parse_int(value, default, minimum=None, maximum=None):
    try:
        parsed = int(float(value))
    except (TypeError, ValueError):
        parsed = default
    if minimum is not None:
        parsed = max(minimum, parsed)
    if maximum is not None:
        parsed = min(maximum, parsed)
    return parsed


def parse_float(value, default, minimum=None, maximum=None):
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        parsed = default
    if minimum is not None:
        parsed = max(minimum, parsed)
    if maximum is not None:
        parsed = min(maximum, parsed)
    return parsed


def clamp_region(region, width, height):
    x = parse_int(region.get("x"), 0, 0, width - 1)
    y = parse_int(region.get("y"), 0, 0, height - 1)
    w = parse_int(region.get("w"), width - x, 1, width - x)
    h = parse_int(region.get("h"), height - y, 1, height - y)
    return x, y, w, h


def quad_from_region(region):
    x, y, w, h = region
    return [
        {"x": x, "y": y},
        {"x": x + w, "y": y},
        {"x": x + w, "y": y + h},
        {"x": x, "y": y + h},
    ]


def parse_quad(value, fallback_region, width, height):
    if not value:
        return quad_from_region(fallback_region)
    try:
        raw_points = json.loads(value)
    except json.JSONDecodeError:
        return quad_from_region(fallback_region)
    if not isinstance(raw_points, list) or len(raw_points) != 4:
        return quad_from_region(fallback_region)

    points = []
    for point in raw_points:
        if not isinstance(point, dict):
            return quad_from_region(fallback_region)
        points.append({
            "x": parse_float(point.get("x"), 0, 0, width - 1),
            "y": parse_float(point.get("y"), 0, 0, height - 1),
        })
    return points


def quad_bbox(quad):
    xs = [point["x"] for point in quad]
    ys = [point["y"] for point in quad]
    x0 = int(np.floor(min(xs)))
    y0 = int(np.floor(min(ys)))
    x1 = int(np.ceil(max(xs)))
    y1 = int(np.ceil(max(ys)))
    return x0, y0, max(1, x1 - x0), max(1, y1 - y0)


def quad_dimensions(quad):
    pts = np.array([[point["x"], point["y"]] for point in quad], dtype=np.float32)
    top = np.linalg.norm(pts[1] - pts[0])
    right = np.linalg.norm(pts[2] - pts[1])
    bottom = np.linalg.norm(pts[2] - pts[3])
    left = np.linalg.norm(pts[3] - pts[0])
    return max(1.0, float((top + bottom) / 2.0)), max(1.0, float((left + right) / 2.0))


def inset_quad(quad, padding):
    if padding <= 0:
        return quad
    pts = np.array([[point["x"], point["y"]] for point in quad], dtype=np.float32)
    center = pts.mean(axis=0)
    inset = []
    for point in pts:
        vector = center - point
        distance = float(np.linalg.norm(vector))
        if distance <= 1:
            inset.append(point)
            continue
        move = min(float(padding), distance * 0.45)
        inset.append(point + vector / distance * move)
    return [{"x": float(point[0]), "y": float(point[1])} for point in inset]


def estimate_single_line_width(text, manifest, font_size, letter_spacing):
    max_width = 0.0
    width = 0.0
    for char in text:
        if char == "\n":
            max_width = max(max_width, width)
            width = 0.0
            continue
        if char.isspace():
            advance = font_size * 0.42
        else:
            meta = manifest["glyphs"].get(char)
            fallback = 0.52 if unicodedata.category(char).startswith("P") else 0.95
            advance = font_size * (meta["advance"] if meta else fallback)
        width += advance + letter_spacing
    return max(max_width, width)


def image_to_data_url(image):
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def fit_overlay(overlay, max_width, max_height, fit_to_box):
    overflow = overlay.width > max_width or overlay.height > max_height
    if max_width <= 0 or max_height <= 0:
        return overlay, overflow, False
    if fit_to_box and overflow:
        overlay = overlay.crop((0, 0, min(overlay.width, max_width), min(overlay.height, max_height)))
        return overlay, overflow, True
    return overlay, overflow, False


def place_overlay(base_size, overlay, region, padding, horizontal_align, vertical_align):
    x, y, w, h = region
    inner_w = max(1, w - padding * 2)
    inner_h = max(1, h - padding * 2)

    if horizontal_align == "center":
        px = x + padding + max(0, (inner_w - overlay.width) // 2)
    elif horizontal_align == "right":
        px = x + padding + max(0, inner_w - overlay.width)
    else:
        px = x + padding

    if vertical_align == "center":
        py = y + padding + max(0, (inner_h - overlay.height) // 2)
    elif vertical_align == "bottom":
        py = y + padding + max(0, inner_h - overlay.height)
    else:
        py = y + padding

    max_x, max_y = base_size
    px = max(0, min(px, max_x - 1))
    py = max(0, min(py, max_y - 1))
    return px, py


def oriented_box_angle(quad):
    pts = np.array([[point["x"], point["y"]] for point in quad], dtype=np.float32)
    top = pts[1] - pts[0]
    bottom = pts[2] - pts[3]
    direction = top + bottom
    if float(np.linalg.norm(direction)) < 1:
        direction = top
    return float(np.degrees(np.arctan2(direction[1], direction[0])))


def fit_overlay_to_oriented_box(overlay, quad, base_size, global_angle):
    base_width, base_height = base_size
    target_width, target_height = quad_dimensions(quad)
    scale = min(target_width / overlay.width, target_height / overlay.height)
    scale = max(0.01, float(scale))
    resized = overlay.resize(
        (max(1, int(round(overlay.width * scale))), max(1, int(round(overlay.height * scale)))),
        Image.Resampling.LANCZOS,
    )
    screen_angle = oriented_box_angle(quad) + global_angle
    image_angle = -screen_angle
    if abs(image_angle) >= 0.01:
        resized = resized.rotate(image_angle, expand=True, resample=Image.Resampling.BICUBIC)

    pts = np.array([[point["x"], point["y"]] for point in quad], dtype=np.float32)
    center = pts.mean(axis=0)
    x = int(round(float(center[0]) - resized.width / 2))
    y = int(round(float(center[1]) - resized.height / 2))
    x = max(-resized.width + 1, min(x, base_width - 1))
    y = max(-resized.height + 1, min(y, base_height - 1))
    return resized, (x, y), scale, screen_angle


def crop_overlay_to_base(base, overlay, position):
    x, y = position
    right = min(base.width, x + overlay.width)
    bottom = min(base.height, y + overlay.height)
    if right <= x or bottom <= y:
        return None, None, None
    return overlay.crop((0, 0, right - x, bottom - y)).convert("RGBA"), (x, y, right, bottom), (x, y)


def blend_normal(base, overlay, position, strength):
    if strength < 1:
        alpha = overlay.getchannel("A").point(lambda value: int(value * strength))
        overlay = overlay.copy()
        overlay.putalpha(alpha)
    out = base.copy()
    out.alpha_composite(overlay, position)
    return out


def blend_multiply(base, overlay, position, strength):
    out = base.copy().convert("RGBA")
    cropped, box, paste_position = crop_overlay_to_base(out, overlay, position)
    if cropped is None:
        return out

    x, y, right, bottom = box
    bg = np.asarray(out.crop((x, y, right, bottom))).astype(np.float32)
    fg = np.asarray(cropped).astype(np.float32)
    alpha = (fg[..., 3:4] / 255.0) * strength
    multiplied = bg[..., :3] * (fg[..., :3] / 255.0)
    bg[..., :3] = bg[..., :3] * (1 - alpha) + multiplied * alpha
    patch = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8), "RGBA")
    out.paste(patch, paste_position)
    return out


def blend_paper_ink(base, overlay, position, strength, seed):
    out = base.copy().convert("RGBA")
    cropped, box, paste_position = crop_overlay_to_base(out, overlay, position)
    if cropped is None:
        return out

    x, y, right, bottom = box
    patch_image = out.crop((x, y, right, bottom)).convert("RGBA")
    bg = np.asarray(patch_image).astype(np.float32)

    alpha_image = cropped.getchannel("A").filter(ImageFilter.GaussianBlur(radius=0.45))
    alpha = np.asarray(alpha_image).astype(np.float32) / 255.0
    rng = np.random.default_rng(seed + 104729)
    alpha_noise = rng.normal(0.0, 0.035, alpha.shape).astype(np.float32)
    alpha = np.clip(alpha + alpha_noise * np.clip(alpha * 2.0, 0.0, 1.0), 0.0, 1.0)
    alpha = (alpha * strength)[..., None]

    fg = np.asarray(cropped).astype(np.float32)
    bg_rgb = bg[..., :3]
    fg_rgb = fg[..., :3]
    ink_pixels = fg[..., 3] > 8
    if np.any(ink_pixels):
        ink_base = np.median(fg_rgb[ink_pixels], axis=0).astype(np.float32)
    else:
        ink_base = np.array([190, 24, 24], dtype=np.float32)
    fg_rgb = np.where(ink_pixels[..., None], fg_rgb, ink_base)

    light_radius = max(6, min(patch_image.width, patch_image.height) // 14)
    local_light = np.asarray(
        patch_image.convert("L").filter(ImageFilter.GaussianBlur(radius=light_radius))
    ).astype(np.float32) / 255.0
    luminance = (
        bg_rgb[..., 0] * 0.2126 + bg_rgb[..., 1] * 0.7152 + bg_rgb[..., 2] * 0.0722
    ) / 255.0

    light_factor = np.clip(0.62 + local_light * 0.52, 0.58, 1.08)
    ink_rgb = fg_rgb * light_factor[..., None]
    shadow_desat = np.clip((1.0 - local_light) * 0.26, 0.0, 0.22)[..., None]
    ink_gray = ink_rgb.mean(axis=2, keepdims=True)
    ink_rgb = ink_rgb * (1.0 - shadow_desat) + ink_gray * shadow_desat

    paper_texture = np.clip((luminance - local_light) * 0.72, -0.10, 0.10)
    ink_rgb = ink_rgb * (1.0 + paper_texture[..., None])

    line_mask = np.clip((0.76 - luminance) / 0.44, 0.0, 1.0)[..., None]
    alpha = alpha * (1.0 - line_mask * 0.30)

    multiplied_ink = bg_rgb * (np.clip(ink_rgb, 0, 255) / 255.0)
    ink_on_paper = ink_rgb * 0.72 + multiplied_ink * 0.28
    blended = bg_rgb * (1.0 - alpha) + ink_on_paper * alpha

    sensor_noise = rng.normal(0.0, 1.4, bg_rgb.shape).astype(np.float32)
    blended = blended + sensor_noise * np.clip(alpha * 1.8, 0.0, 1.0)
    bg[..., :3] = np.clip(blended, 0, 255)
    patch = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8), "RGBA")
    out.paste(patch, paste_position)
    return out


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/api/render")
def render_api():
    if "paper" not in request.files:
        return jsonify({"error": "missing paper image"}), 400

    text = request.form.get("text", "").strip()
    if not text:
        return jsonify({"error": "missing comment text"}), 400

    try:
        region = json.loads(request.form.get("region", "{}"))
    except json.JSONDecodeError:
        return jsonify({"error": "invalid region"}), 400

    paper = Image.open(request.files["paper"].stream).convert("RGBA")
    region_tuple = clamp_region(region, paper.width, paper.height)
    quad = parse_quad(request.form.get("quad"), region_tuple, paper.width, paper.height)

    library_dir, manifest = load_library(DEFAULT_LIBRARY)

    padding = parse_int(request.form.get("padding"), 12, 0, 200)
    font_size = parse_int(request.form.get("font_size"), 72, 12, 320)
    target_quad = inset_quad(quad, padding)
    target_width, target_height = quad_dimensions(target_quad)
    line_height = parse_float(request.form.get("line_height"), 1.18, 0.8, 2.5)
    letter_spacing = parse_float(request.form.get("letter_spacing"), 2.0, -10, 40)
    max_width = max(1, int(target_width))
    if target_width / max(target_height, 1) >= 4 or target_height < font_size * line_height * 1.15:
        single_line_width = estimate_single_line_width(text, manifest, font_size, letter_spacing)
        max_width = max(max_width, int(single_line_width * 1.08 + font_size * 0.25))
    opacity = parse_float(request.form.get("opacity"), 0.92, 0.05, 1.0)
    punctuation_opacity_scale = parse_float(request.form.get("punctuation_opacity_scale"), 0.7, 0.05, 1.2)
    stroke_width = parse_float(request.form.get("stroke_width"), 1.0, -1.0, 5.0)
    jitter = parse_int(request.form.get("jitter"), 2, 0, 12)
    rotate = parse_float(request.form.get("rotate"), 1.5, 0, 12)
    global_angle = parse_float(request.form.get("global_angle"), 0.0, -10, 10)
    seed = parse_int(request.form.get("seed"), 7, 0, 999999)
    blend_strength = parse_float(request.form.get("blend_strength"), 1.0, 0.05, 1.0)
    blend_mode = request.form.get("blend_mode", "normal")

    try:
        ink_color = parse_color(request.form.get("ink_color", "190,24,24"))
    except ValueError:
        return jsonify({"error": "invalid ink color"}), 400

    overlay, missing = render_comment(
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

    raw_overlay_size = overlay.size
    overlay, position, fit_scale, fitted_angle = fit_overlay_to_oriented_box(
        overlay,
        target_quad,
        paper.size,
        global_angle,
    )

    if blend_mode == "paper_ink":
        composed = blend_paper_ink(paper, overlay, position, blend_strength, seed)
    elif blend_mode == "multiply":
        composed = blend_multiply(paper, overlay, position, blend_strength)
    else:
        composed = blend_normal(paper, overlay, position, blend_strength)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_path = OUTPUT_DIR / "latest_composed.png"
    overlay_path = OUTPUT_DIR / "latest_comment_overlay.png"
    composed.convert("RGB").save(output_path)
    overlay.save(overlay_path)

    return jsonify({
        "image": image_to_data_url(composed.convert("RGB")),
        "overlay": image_to_data_url(overlay),
        "missing": missing,
        "region": {"x": region_tuple[0], "y": region_tuple[1], "w": region_tuple[2], "h": region_tuple[3]},
        "quad": quad,
        "raw_overlay_size": {"w": raw_overlay_size[0], "h": raw_overlay_size[1]},
        "overlay_size": {"w": overlay.width, "h": overlay.height},
        "target_size": {"w": int(target_width), "h": int(target_height)},
        "fit_scale": fit_scale,
        "angle": fitted_angle,
        "overflow": False,
        "cropped": False,
        "warped": False,
        "similarity_transform": True,
        "output_path": str(output_path),
        "overlay_path": str(overlay_path),
    })


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=7860, debug=False)
