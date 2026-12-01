#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Smoke-test nominal rate selection and PCM encoding through the private ABI."""
import ctypes as C
import pathlib
import sys

U = C.c_uint32
H = C.c_void_p
P = C.POINTER(U)
if len(sys.argv) != 2:
    sys.exit("usage: check_encoder.py /path/to/liblhdc4linux-encoder.so")
lib = C.CDLL(str(pathlib.Path(sys.argv[1]).resolve()))

def bind(name, *args):
    fn = getattr(lib, "lhdcv5BT_" + name)
    fn.argtypes = args
    fn.restype = C.c_int32
    return fn

get_handle = bind("get_handle", U, C.POINTER(H))
free_handle = bind("free_handle", H)
init = bind("init_encoder", H, U, U, U, U, U, U)
get_rate = bind("get_bitrate", H, P)
get_block = bind("get_block_Size", H, P)
set_min = bind("set_min_bitrate", H, U)
set_max = bind("set_max_bitrate", H, U)
set_rate = bind("set_bitrate", H, U)
encode = bind("encode", H, H, U, H, U, P, P)

def check(ret, where):
    if ret != 0:
        raise RuntimeError(f"{where}: error {ret}")

def test(rate, depth, index, expected):
    h = H()
    check(get_handle(1, C.byref(h)), "get_handle")
    try:
        check(init(h, rate, depth, index, 881, 20, 0), "init")
        check(set_min(h, 1), "min")
        check(set_max(h, 9 if rate == 96000 else 8), "max")
        if index != 13:
            check(set_rate(h, index), "set_bitrate")
        actual, block = U(), U()
        check(get_rate(h, C.byref(actual)), "get_bitrate")
        if actual.value != expected:
            raise RuntimeError(f"rate {rate}, depth {depth}, index {index}: got {actual.value}, expected {expected}")
        check(get_block(h, C.byref(block)), "get_block")
        if block.value == 0:
            raise RuntimeError("zero block size")
        pcm = C.create_string_buffer(block.value * 2 * (depth // 8))
        out = C.create_string_buffer(881)
        total_frames = 0
        for _ in range(24):
            written, frames = U(), U()
            check(encode(h, pcm, len(pcm), out, len(out), C.byref(written), C.byref(frames)), "encode")
            if written.value > len(out):
                raise RuntimeError("output exceeds MTU")
            total_frames += frames.value
        if not total_frames:
            raise RuntimeError("no encoded frames")
        print(f"PASS {rate} Hz {depth}-bit index={index} target={expected} kbps frames={total_frames}")
    finally:
        check(free_handle(h), "free_handle")

for rate in (44100, 48000, 96000):
    for depth in (16, 24):
        for index, nominal in enumerate((256, 320, 400, 500, 600, 700, 800, 900, 1000), 1):
            test(rate, depth, index, min(nominal, 900 if rate != 96000 else 1000))
        test(rate, depth, 13, 400)
print("All 60 configurations passed nominal-rate and encoding smoke checks.")
