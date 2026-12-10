#!/usr/bin/env python3
"""Convert raw IR codes from a Flipper-IRDB .ir file to tuya-local `b64:` codes.

Our Moes IR blaster (tuya-local type basic_ir_remote, product key
key54vrth5askhsj) takes plain base64 of little-endian uint16 timings in
microseconds (mark, space, mark, ...). That is also the format it returns when
learning. Other Tuya blasters use a FastLZ-compressed variant; this one does not.

Prints one YAML line per raw entry: `<name>: <base64 of one frame>`.
Prefix with `b64:` for remote.send_command. A frame of 48 timings is 96 bytes,
a multiple of 3, so N repeats of a frame are just the base64 string repeated N
times (that is how the HA script `technics_ir` holds a button).

Usage:  ir2tuya.py FILE.ir
"""
import base64
import struct
import sys


def encode(timings):
    return base64.b64encode(struct.pack("<%dH" % len(timings), *(min(t, 65535) for t in timings))).decode()


def raw_entries(path):
    entry = {}
    for line in list(open(path, encoding="utf-8")) + ["#"]:
        key, sep, value = line.partition(":")
        if sep and not line.startswith("#"):
            entry[key.strip()] = value.strip()
        elif entry:
            if entry.get("type") == "raw":
                yield entry["name"], [int(x) for x in entry["data"].split()]
            entry = {}


if __name__ == "__main__":
    for name, timings in raw_entries(sys.argv[1]):
        note = "" if len(timings) * 2 % 3 == 0 else "  # frame not a multiple of 3 bytes: do not repeat by string"
        print(f'"{name}": "{encode(timings)}"{note}')
