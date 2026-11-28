#!/usr/bin/env python3
"""大富翁 3 素材解码器：CARD.BLK 4-plane -> 16 色 PNG。依赖 Pillow + numpy。
"""
import argparse
import os
import struct
from pathlib import Path

import numpy as np
from PIL import Image

SRC_DEFAULT = "/home/ted/Games/rich3"


def load_palette(path):
    raw = Path(path).read_bytes()
    if len(raw) == 48:
        return [tuple(c * 255 // 63 for c in raw[i * 3:i * 3 + 3]) for i in range(16)]
    raise ValueError(f"unexpected palette size: {len(raw)}")


def index_to_rgb(idx, palette):
    a = np.asarray(idx, dtype=np.uint8)
    lut = np.asarray(palette, dtype=np.uint8)
    return lut[a]


def decode_blk(path, palette=None, count=None, out_dir=None, prefix="card"):
    """BLK: 每块 4 B 头 (width_bytes, height) + 4 plane 位图。"""
    data = Path(path).read_bytes()
    w_b, h = struct.unpack_from("<HH", data, 0)
    w = w_b * 8
    block = 4 + 4 * w_b * h
    if len(data) % block:
        raise ValueError(f"{path}: size {len(data)} not divisible by {block}")
    n = len(data) // block if count is None else min(count, len(data) // block)
    images = []
    for k in range(n):
        b = data[k * block:(k + 1) * block]
        planes = [b[4 + p * w_b * h:4 + (p + 1) * w_b * h] for p in range(4)]
        idx = np.zeros((h, w), dtype=np.uint8)
        for p in range(4):
            bits = np.unpackbits(np.frombuffer(planes[p], dtype=np.uint8).reshape(h, w_b), axis=1)
            idx |= bits.astype(np.uint8) << p
        images.append(idx)
    if out_dir:
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        for k, idx in enumerate(images):
            im = Image.fromarray(idx, mode="P")
            im.putpalette([c for rgb in (palette or load_palette(SRC_DEFAULT + "/16.PAT")) for c in rgb])
            im.save(out_dir / f"{prefix}_{k:02d}.png")
    return images


def decode_pcx4(path, palette=None):
    """4-plane PCX，RLE 解码后按 plane0..3 拼成 4-bit 索引。"""
    raw = Path(path).read_bytes()
    xmin, ymin, xmax, ymax = struct.unpack_from("<HHHH", raw, 4)
    planes, stride = raw[65], struct.unpack_from("<H", raw, 66)[0]
    w, h = xmax - xmin + 1, ymax - ymin + 1
    pos = 128
    out = np.zeros((planes, h, stride), dtype=np.uint8)
    # 4-plane PCX 的交错顺序是「每行：plane0 的 stride 字节 → plane1 → plane2 → plane3」
    rows_done = h
    for y in range(h):
        for p in range(planes):
            col = 0
            while col < stride:
                if pos >= len(raw):
                    rows_done = y
                    break
                b = raw[pos]
                pos += 1
                if b >= 0xC0:
                    count = b & 0x3F
                    value = raw[pos]
                    pos += 1
                else:
                    count, value = 1, b
                count = min(count, stride - col)
                out[p, y, col:col + count] = value
                col += count
            if rows_done != h:
                break
        if rows_done != h:
            break
    idx = np.zeros((rows_done, w), dtype=np.uint8)
    bits = np.unpackbits(out[:, :, :stride], axis=2)  # (plane, row, pixels)
    for p in range(planes):
        idx |= bits[p, :rows_done, :w].astype(np.uint8) << p
    return idx


def save_index(idx, path, palette):
    im = Image.fromarray(np.asarray(idx, dtype=np.uint8), mode="P")
    im.putpalette([c for rgb in palette for c in rgb])
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    im.save(path)
    return im


def cmd_decode(args):
    pal = load_palette(os.path.join(args.src, "16.PAT"))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    set16 = Image.new("P", (16 * 32, 32))
    set16.putpalette([c for rgb in pal for c in rgb])
    set16.paste(Image.fromarray(np.arange(16, dtype=np.uint8).reshape(1, 16), mode="P").resize((16 * 32, 32), Image.NEAREST), (0, 0))
    set16.convert("RGB").save(out / "palette16.png")

    cards = decode_blk(os.path.join(args.src, "CARD.BLK"), pal, count=args.cards, out_dir=out / "cards")
    sheet = Image.new("P", (168 * 4, 224 * ((len(cards) + 3) // 4)))
    sheet.putpalette([c for rgb in pal for c in rgb])
    for k, idx in enumerate(cards):
        sheet.paste(Image.fromarray(idx, mode="P"), ((k % 4) * 168, (k // 4) * 224))
    sheet.convert("RGB").save(out / "cards16.png")
    print(f"cards: {len(cards)} tiles -> {out / 'cards16.png'}")

    if args.pcx:
        pcx = os.path.join(args.src, "SS.PCX")
        if os.path.exists(pcx):
            idx = decode_pcx4(pcx, pal)
            save_index(idx, out / "ss16.png", pal)
            print(f"SS.PCX (experimental, may be incomplete): {idx.shape} -> {out / 'ss16.png'}")


def main():
    ap = argparse.ArgumentParser(description="RICH3 asset decoder")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("decode")
    d.add_argument("--src", default=SRC_DEFAULT)
    d.add_argument("--out", default="preview")
    d.add_argument("--cards", type=int, default=26)
    d.add_argument("--pcx", action="store_true")
    d.set_defaults(func=cmd_decode)
    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
    
