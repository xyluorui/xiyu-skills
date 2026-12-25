"""
Standalone Pure-Python Contact Sheet / Turnaround Sheet Assembler (Zero bpy dependency).
Run directly with system Python (with Pillow installed) after Blender finishes rendering individual views.

Usage:
    python assemble_sheet.py --out renders/turnaround_sheet.png \
        --pad 16 --tile-w 480 --tile-h 560 \
        "renders/turnaround_01_front.png:FRONT" \
        "renders/turnaround_02_three_quarter.png:3/4 HERO" \
        "renders/turnaround_03_side.png:SIDE" \
        "renders/turnaround_04_back.png:BACK" \
        "renders/turnaround_05_head_closeup.png:HEAD CLOSE-UP"
"""

import os
import sys
import argparse
from PIL import Image, ImageDraw, ImageFont


def load_font(size=20):
    for fp in (
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ):
        if os.path.exists(fp):
            return ImageFont.truetype(fp, size)
    return ImageFont.load_default()


def assemble_sheet(entries, out_path, tile_w=480, tile_h=560, pad=16, lbl_h=38):
    loaded = []
    for spec in entries:
        if ":" in spec:
            path, label = spec.rsplit(":", 1)
        else:
            path, label = spec, os.path.splitext(os.path.basename(spec))[0]
        if os.path.exists(path):
            loaded.append((Image.open(path).convert("RGB"), label))
    if not loaded:
        raise SystemExit("No valid input images found.")

    n = len(loaded)
    canvas_w = pad + n * (tile_w + pad)
    canvas_h = pad + (tile_h + lbl_h) + pad
    sheet = Image.new("RGB", (canvas_w, canvas_h), (14, 20, 30))
    draw = ImageDraw.Draw(sheet)
    font = load_font(20)

    for i, (im, label) in enumerate(loaded):
        im_r = im.resize((tile_w, tile_h), Image.Resampling.LANCZOS)
        x0 = pad + i * (tile_w + pad)
        y0 = pad
        sheet.paste(im_r, (x0, y0))
        draw.rectangle([x0, y0 + tile_h, x0 + tile_w, y0 + tile_h + lbl_h], fill=(20, 29, 44))
        draw.text((x0 + 12, y0 + tile_h + 8), label, fill=(232, 240, 250), font=font)

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    sheet.save(out_path)
    print(f"[assemble_sheet] Saved {out_path} ({canvas_w}x{canvas_h}, {n} tiles)")


def main():
    p = argparse.ArgumentParser(description="Assemble labeled multi-view contact sheet PNG")
    p.add_argument("--out", required=True, help="Output PNG path")
    p.add_argument("--tile-w", type=int, default=480)
    p.add_argument("--tile-h", type=int, default=560)
    p.add_argument("--pad", type=int, default=16)
    p.add_argument("--lbl-h", type=int, default=38)
    p.add_argument("items", nargs="+", help="Image specs formatted as path/to/img.png:LABEL")
    args = p.parse_args()
    assemble_sheet(args.items, args.out, args.tile_w, args.tile_h, args.pad, args.lbl_h)


if __name__ == "__main__":
    main()
