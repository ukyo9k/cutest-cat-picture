#!/usr/bin/env python3
"""Cutest Cat Picture Showdown — entry program.

Writes the AI-generated cat picture (cat.png, shipped in this repo) to
/output/entry.png, then validates it against the competition gate:
a whole PNG or JPEG, at most 1 MiB, at most 1024x1024 pixels.

The picture is deterministic: every run copies the same bundled file, so a
rebuild from a fresh clone produces the byte-identical output.
"""

import hashlib
import os
import shutil
import struct
import sys
import zlib

MAX_BYTES = 1_048_576
MAX_SIDE = 1024
SOURCE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cat.png")
DEST = "/output/entry.png"


def png_dimensions(data):
    """Return (width, height) of a PNG from its IHDR chunk, or None."""
    if len(data) < 33 or data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    if data[12:16] != b"IHDR":
        return None
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def jpeg_dimensions(data):
    """Return (width, height) of a JPEG by scanning its SOF markers."""
    if len(data) < 4 or data[:2] != b"\xff\xd8":
        return None
    i = 2
    while i + 9 < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xC0, 0xC1, 0xC2):
            height, width = struct.unpack(">HH", data[i + 5:i + 9])
            return width, height
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        length = struct.unpack(">H", data[i + 2:i + 4])[0]
        i += 2 + length
    return None


def png_idat_payload(data):
    """Concatenate the IDAT payloads of a PNG by walking its chunks."""
    if len(data) < 8 or data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    payload = bytearray()
    pos = 8
    saw_ihdr = saw_iend = False
    while pos + 12 <= len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        ctype = data[pos + 4:pos + 8]
        end = pos + 12 + length
        if end > len(data):
            return None
        if ctype == b"IHDR":
            saw_ihdr = True
        elif ctype == b"IDAT":
            payload += data[pos + 8:pos + 8 + length]
        elif ctype == b"IEND":
            saw_iend = True
            break
        pos = end
    if not (saw_ihdr and saw_iend):
        return None
    return bytes(payload)


def validate(data):
    """Check the gate: whole PNG/JPEG, <= 1 MiB, <= 1024x1024."""
    if len(data) > MAX_BYTES:
        raise SystemExit(f"entry too large: {len(data)} bytes > {MAX_BYTES}")
    dims = png_dimensions(data) or jpeg_dimensions(data)
    if dims is None:
        raise SystemExit("entry is not a whole PNG or JPEG")
    width, height = dims
    if width > MAX_SIDE or height > MAX_SIDE:
        raise SystemExit(f"entry too big: {width}x{height} > {MAX_SIDE}x{MAX_SIDE}")
    # A whole PNG must decompress cleanly: verify the IDAT stream.
    if png_dimensions(data):
        payload = png_idat_payload(data)
        if payload is None:
            raise SystemExit("entry PNG is truncated or malformed")
        zlib.decompress(payload)
    return width, height


def main():
    with open(SOURCE, "rb") as f:
        data = f.read()
    width, height = validate(data)
    # Never delete or recreate /output; only write the file inside it.
    os.makedirs("/output", exist_ok=True)
    with open(DEST, "wb") as f:
        f.write(data)
    # Re-read what landed on disk and validate that copy too, so a
    # truncated or partial write can never pass silently.
    with open(DEST, "rb") as f:
        written = f.read()
    if written != data:
        raise SystemExit("written file differs from the bundled picture")
    validate(written)
    sha = hashlib.sha256(data).hexdigest()
    print(f"wrote {DEST}: {width}x{height}, {len(data)} bytes, sha256={sha}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
