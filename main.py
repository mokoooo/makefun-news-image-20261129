#!/usr/bin/env python3
"""Copy the entry image to the output directory.

The repository holds entry.png (1024x1024, under 1 MiB). This program
validates the asset — PNG signature, size cap, IHDR length 13, IHDR
CRC, IHDR field values, dimensions 1-1024, and a valid IEND trailer —
then writes it to /output/entry.png (or to the directory named by
MAKEFUN_OUTPUT_DIR) atomically, and verifies the written file is
byte-for-byte identical to the source.

Standard library only. No network, no randomness, no time dependence:
two runs write the same bytes.
"""

import os
import struct
import sys
import tempfile
import zlib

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
    crc_stored = struct.unpack(">I", data[29:33])[0]
    if zlib.crc32(data[12:29]) != crc_stored:
        fail("IHDR chunk CRC mismatch")
    width, height = struct.unpack(">II", data[16:24])
    if not 1 <= width <= MAX_DIMENSION:
        fail("image width %d is outside 1-%d" % (width, MAX_DIMENSION))
    if not 1 <= height <= MAX_DIMENSION:
        fail("image height %d is outside 1-%d" % (height, MAX_DIMENSION))
    bit_depth, color_type, compression, filter_method, interlace = \
        struct.unpack(">BBBBB", data[24:29])
    valid_depths = {0: (1, 2, 4, 8, 16), 2: (8, 16), 3: (1, 2, 4, 8),
                    4: (8, 16), 6: (8, 16)}
    if color_type not in valid_depths:
        fail("IHDR color type %d is not a valid PNG color type" % color_type)
    if bit_depth not in valid_depths[color_type]:
        fail("IHDR bit depth %d is not valid for color type %d"
             % (bit_depth, color_type))
    if compression != 0:
        fail("IHDR compression method %d is not 0" % compression)
    if filter_method != 0:
        fail("IHDR filter method %d is not 0" % filter_method)
    if interlace not in (0, 1):
        fail("IHDR interlace method %d is not 0 or 1" % interlace)
    if len(data) < 33 + 12:
        fail("entry.png is too short to hold an IEND chunk")
    iend_length, iend_type = struct.unpack(">I4s", data[-12:-4])
    iend_crc = struct.unpack(">I", data[-4:])[0]
    if iend_length != 0 or iend_type != b"IEND":
        fail("entry.png does not end with an IEND chunk")
    if zlib.crc32(b"IEND") != iend_crc:
        fail("IEND chunk CRC mismatch")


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
        # mkstemp creates the file mode 0600; the grader reads the output
        # as a different user, so make it world-readable before the
        # atomic replace publishes it as entry.png.
        os.fchmod(fd, 0o644)
        try:
            try:
                handle = os.fdopen(fd, "wb")
            except OSError:
                try:
                    os.close(fd)
                except OSError:
                    pass
                raise
            with handle:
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
