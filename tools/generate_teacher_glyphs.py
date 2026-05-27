#!/usr/bin/env python3
"""Generate many glyphs for one teacher style efficiently.

Unlike the original eval.py, this caches the teacher reference style once and
then decodes target characters in batches.
"""

import argparse
import json
import sys
from pathlib import Path

import torch
from PIL import Image
from sconf import Config

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from datasets import get_filtered_chars, read_font, render
from models import Generator
from train import setup_transforms
from utils import refine, save_tensor_to_image


def load_model(weight_path, cfg):
    gen = Generator(1, cfg.C, 1, **cfg.get("g_args", {})).cuda().eval()
    weight = torch.load(weight_path)
    if "generator_ema" in weight:
        weight = weight["generator_ema"]
    gen.load_state_dict(weight)
    return gen


def load_reference_images(ref_dir, transform, extension):
    paths = sorted(Path(ref_dir).glob(f"*.{extension}"))
    if not paths:
        raise FileNotFoundError(f"No reference images found in {ref_dir}")
    refs = [transform(Image.open(path).convert("L")) for path in paths]
    return torch.stack(refs).cuda(), paths


def cached_style_facts(gen, ref_imgs):
    facts = gen.factorize(gen.encode(ref_imgs), 0)
    return {key: value.mean(0, keepdim=True) for key, value in facts.items()}


def batched(iterable, batch_size):
    for idx in range(0, len(iterable), batch_size):
        yield iterable[idx:idx + batch_size]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="cfgs/eval_teacher.yaml")
    parser.add_argument("--weight", default="generator.pth")
    parser.add_argument("--teacher-dir", required=True)
    parser.add_argument("--teacher-id", default=None)
    parser.add_argument("--chars", default="data/glyph_targets/comment_2000.json")
    parser.add_argument("--source-font", default=None)
    parser.add_argument("--result-dir", default="result/teacher_001_2000")
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--extension", default="png")
    args = parser.parse_args()

    cfg = Config(args.config, default="cfgs/defaults.yaml")
    _, transform = setup_transforms(cfg)
    source_font_path = args.source_font or cfg.dset.test.source_font
    source_font = read_font(source_font_path)
    available_chars = set(get_filtered_chars(source_font_path))

    targets = json.load(open(args.chars, encoding="utf-8"))
    targets = [char for char in targets if char in available_chars]
    if not targets:
        raise ValueError("No target characters are available in the source font.")

    teacher_dir = Path(args.teacher_dir)
    teacher_id = args.teacher_id or teacher_dir.name
    output_dir = Path(args.result_dir) / teacher_id
    output_dir.mkdir(parents=True, exist_ok=True)

    gen = load_model(args.weight, cfg)
    ref_imgs, ref_paths = load_reference_images(teacher_dir, transform, args.extension)

    print(f"teacher={teacher_id}")
    print(f"references={len(ref_paths)} targets={len(targets)} batch_size={args.batch_size}")

    with torch.no_grad():
        style_facts = cached_style_facts(gen, ref_imgs)

        done = 0
        for chars in batched(targets, args.batch_size):
            source_imgs = torch.stack([transform(render(source_font, char)) for char in chars]).cuda()
            char_facts = gen.factorize(gen.encode(source_imgs), 1)
            batch_size = len(chars)
            style_batch = {
                key: value.expand(batch_size, *value.shape[1:])
                for key, value in style_facts.items()
            }
            gen_feats = gen.defactorize([style_batch, char_facts])
            out = gen.decode(gen_feats)

            for image, char in zip(refine(out), chars):
                save_tensor_to_image(image.detach().cpu(), output_dir / f"{char}.png")
            done += len(chars)
            print(f"{done}/{len(targets)}", flush=True)

    print(f"wrote {len(targets)} glyphs to {output_dir}")


if __name__ == "__main__":
    main()
