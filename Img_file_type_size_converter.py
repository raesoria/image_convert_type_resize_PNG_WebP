#!/usr/bin/env python3
"""
Batch resize and convert images in a folder.

Examples:
  python batch_image_convert_resize.py \
      --input "C:\\Users\\User\\Picture_Folder\\source" \
      --output "C:\\Users\\User\\Picture_Folder\\webp" \
      --format webp --max-width 1600 --max-height 1600 --quality 92

  python batch_image_convert_resize.py \
      --input "C:\\Users\\Thebo\\Pictures\\source" \
      --format jpg --max-width 1200 --quality 95 --overwrite

Requires:
  pip install pillow
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Iterable

from PIL import Image, ImageOps

SUPPORTED_INPUTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}
FORMAT_MAP = {
    "webp": "WEBP",
    "jpg": "JPEG",
    "jpeg": "JPEG",
    "png": "PNG",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Batch resize and convert images in a folder.")
    parser.add_argument("--input", required=True, help="Input folder containing images.")
    parser.add_argument("--output", help="Output folder. Defaults to a sibling folder named converted.")
    parser.add_argument("--format", default="webp", choices=["webp", "jpg", "jpeg", "png"], help="Output image format.")
    parser.add_argument("--max-width", type=int, default=None, help="Maximum output width in pixels.")
    parser.add_argument("--max-height", type=int, default=None, help="Maximum output height in pixels.")
    parser.add_argument("--quality", type=int, default=92, help="Quality for WEBP/JPEG. Typical range: 85-100.")
    parser.add_argument("--lossless", action="store_true", help="Use lossless WEBP or PNG save path where applicable.")
    parser.add_argument("--recursive", action="store_true", help="Include images in subfolders.")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing output files.")
    parser.add_argument("--keep-metadata", action="store_true", help="Preserve EXIF metadata where possible.")
    parser.add_argument(
        "--fit",
        default="inside",
        choices=["inside", "fill"],
        help="inside = keep whole image within bounds. fill = crop to fill bounds."
    )
    return parser.parse_args()


def iter_images(folder: Path, recursive: bool) -> Iterable[Path]:
    pattern = "**/*" if recursive else "*"
    for path in folder.glob(pattern):
        if path.is_file() and path.suffix.lower() in SUPPORTED_INPUTS:
            yield path


def ensure_rgb_for_format(img: Image.Image, out_format: str) -> Image.Image:
    if out_format == "JPEG":
        if img.mode in ("RGBA", "LA"):
            background = Image.new("RGB", img.size, (255, 255, 255))
            alpha = img.getchannel("A") if "A" in img.getbands() else None
            background.paste(img.convert("RGBA"), mask=alpha)
            return background
        if img.mode != "RGB":
            return img.convert("RGB")
    return img


def resize_image(img: Image.Image, max_width: int | None, max_height: int | None, fit: str) -> Image.Image:
    if not max_width and not max_height:
        return img

    width, height = img.size
    target_w = max_width or width
    target_h = max_height or height

    if fit == "inside":
        resized = img.copy()
        resized.thumbnail((target_w, target_h), Image.Resampling.LANCZOS)
        return resized

    # fill: crop to fill exact box
    return ImageOps.fit(img, (target_w, target_h), method=Image.Resampling.LANCZOS)


def save_image(img: Image.Image, output_path: Path, out_format: str, quality: int, lossless: bool, exif: bytes | None) -> None:
    save_kwargs = {}

    if out_format == "WEBP":
        save_kwargs.update({
            "format": "WEBP",
            "quality": quality,
            "method": 6,
        })
        if lossless:
            save_kwargs["lossless"] = True
    elif out_format == "JPEG":
        save_kwargs.update({
            "format": "JPEG",
            "quality": quality,
            "optimize": True,
            "progressive": True,
            "subsampling": 0,  # better text/edge quality
        })
    elif out_format == "PNG":
        save_kwargs.update({
            "format": "PNG",
            "optimize": True,
        })
        if lossless:
            save_kwargs["compress_level"] = 9

    if exif:
        save_kwargs["exif"] = exif

    img.save(output_path, **save_kwargs)


def main() -> int:
    args = parse_args()

    input_dir = Path(args.input).expanduser().resolve()
    if not input_dir.exists() or not input_dir.is_dir():
        print(f"Input folder not found: {input_dir}")
        return 1

    output_dir = Path(args.output).expanduser().resolve() if args.output else input_dir.parent / f"{input_dir.name}_converted"
    output_dir.mkdir(parents=True, exist_ok=True)

    out_ext = ".jpg" if args.format in {"jpg", "jpeg"} else f".{args.format}"
    out_format = FORMAT_MAP[args.format]

    files = list(iter_images(input_dir, args.recursive))
    if not files:
        print("No supported image files found.")
        return 1

    converted = 0
    skipped = 0
    failed = 0

    for src in files:
        relative_parent = src.parent.relative_to(input_dir)
        dest_folder = output_dir / relative_parent
        dest_folder.mkdir(parents=True, exist_ok=True)
        dest = dest_folder / f"{src.stem}{out_ext}"

        if dest.exists() and not args.overwrite:
            print(f"SKIP exists: {dest.name}")
            skipped += 1
            continue

        try:
            with Image.open(src) as img:
                exif = img.info.get("exif") if args.keep_metadata else None
                img = ImageOps.exif_transpose(img)
                img = resize_image(img, args.max_width, args.max_height, args.fit)
                img = ensure_rgb_for_format(img, out_format)
                save_image(img, dest, out_format, args.quality, args.lossless, exif)
            print(f"OK   {src.name} -> {dest.name}")
            converted += 1
        except Exception as exc:
            print(f"FAIL {src.name}: {exc}")
            failed += 1

    print("\nDone.")
    print(f"Converted: {converted}")
    print(f"Skipped:   {skipped}")
    print(f"Failed:    {failed}")
    print(f"Output:    {output_dir}")
    return 0 if failed == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
