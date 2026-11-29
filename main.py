#!/usr/bin/env python3
"""Copy the entry image to the output directory.

The repository holds entry.png (1024x1024, under 1 MiB). This program
validates the asset, then writes it to /output/entry.png (or to the
directory named by MAKEFUN_OUTPUT_DIR) atomically, and verifies the
written file is byte-for-byte identical to the source.

Standard library only. No network, no randomness, no time dependence:
two runs write the same bytes.
"""

import os
import struct
import sys
import tempfile

MAX_BYTES = 1048576
MAX_DIMENSION = 1024
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def fail(message):
    print("error: " + message, file=sys.stderr)
    sys.exit(1)


def validate_png(data):
    if len(data) > MAX_BYTES:
        fail("entry.png is %d bytes, over the %d byte limit"
             % (len(data), MAX_BYTES))
    if len(data) < 8 or data[:8] != PNG_SIGNATURE:
        fail("entry.png does not start with the PNG signature")
    if len(data) < 8 + 8 + 13 + 4:
        fail("entry.png is too short to hold an IHDR chunk")
    length = struct.unpack(">I", data[8:12])[0]
    chunk_type = data[12:16]
    if chunk_type != b"IHDR":
        fail("first PNG chunk is not IHDR")
    if length != 13:
        fail("IHDR chunk has length %d, expected 13" % length)
    width, height = struct.unpack(">II", data[16:24])
    if not 1 <= width <= MAX_DIMENSION:
        fail("image width %d is outside 1-%d" % (width, MAX_DIMENSION))
    if not 1 <= height <= MAX_DIMENSION:
        fail("image height %d is outside 1-%d" % (height, MAX_DIMENSION))


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    source = os.path.join(here, "entry.png")
    try:
        with open(source, "rb") as handle:
            data = handle.read()
    except OSError as exc:
        fail("cannot read entry.png: %s" % exc)
    validate_png(data)

    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    try:
        os.makedirs(out_dir, exist_ok=True)
    except OSError as exc:
        fail("cannot create output directory %s: %s" % (out_dir, exc))
    target = os.path.join(out_dir, "entry.png")

    try:
        fd, tmp_path = tempfile.mkstemp(prefix=".entry-", dir=out_dir)
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
            os.replace(tmp_path, target)
        except BaseException:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise
    except OSError as exc:
        fail("cannot write %s: %s" % (target, exc))

    try:
        with open(target, "rb") as handle:
            written = handle.read()
    except OSError as exc:
        fail("cannot read back %s: %s" % (target, exc))
    if written != data:
        fail("written file differs from entry.png")


if __name__ == "__main__":
    main()
