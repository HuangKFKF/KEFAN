from __future__ import annotations

import argparse
import re
from pathlib import Path

from PIL import Image


def epoch_sort_key(path: Path) -> tuple[int, str]:
    match = re.search(r"(\d+)", path.stem)
    if match:
        return int(match.group(1)), path.name
    return 10**9, path.name


def build_gif(image_dir: Path, pattern: str, output_name: str, duration: int) -> Path:
    image_paths = sorted(image_dir.glob(pattern), key=epoch_sort_key)
    if not image_paths:
        raise FileNotFoundError(f"No files matched pattern '{pattern}' in {image_dir}")

    frames = []
    for image_path in image_paths:
        with Image.open(image_path) as img:
            frames.append(img.convert("RGB"))

    output_path = image_dir / output_name
    frames[0].save(
        output_path,
        save_all=True,
        append_images=frames[1:],
        duration=duration,
        loop=0,
        optimize=False,
    )
    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Create an animated GIF from epoch images.")
    parser.add_argument("--image-dir", required=True, help="Directory containing epoch images.")
    parser.add_argument("--pattern", default="epoch_*.png", help="Glob pattern for frames.")
    parser.add_argument("--output", default="timevis_epochs.gif", help="Output GIF filename.")
    parser.add_argument("--duration", type=int, default=350, help="Frame duration in ms.")
    args = parser.parse_args()

    image_dir = Path(args.image_dir)
    output_path = build_gif(image_dir, args.pattern, args.output, args.duration)
    try:
        print(output_path)
    except UnicodeEncodeError:
        print(output_path.name)


if __name__ == "__main__":
    main()
