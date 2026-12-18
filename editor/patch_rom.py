#!/usr/bin/env python3
"""Host-side patch tool: write an edited glyph back into a ROM file.

Usage:
  patch_rom.py KANJI.ROM  --ku 20 --ten 33 --glyph-hex <64 hex chars>
  patch_rom.py KANJI2.ROM --ku 20 --ten 33 --glyph-file glyph.bin
  patch_rom.py FONT.ROM   --set 0 --code 65 --glyph-hex <16 hex chars>
  patch_rom.py KANJI.ROM  --ku 20 --ten 33 --show

Glyph format: KANJI/KANJI2 = 32 bytes (left half 16 rows, then right half);
KANJI2 storage is row pairs, converted here. FONT = 8 bytes.
Prints MD5 before/after. The ROM file is modified in place.
"""
import argparse, hashlib, sys
from pathlib import Path

def kanji_offset(ku, ten):
    if ku <= 8:   return ((ku - 1) * 96 + ten) * 32
    if ku <= 47:  return 0x8000 + ((ku - 16) * 96 + ten) * 32
    return 0x20000 + ((ku - 48) * 96 + ten) * 32

def kanji2_pattern(ku, ten):
    if ku <= 8:   return 17 + (ku - 1) * 96 + (ten - 1)
    return 1024 + (ku - 16) * 96 + ten

def to_kanji2(glyph32):
    out = bytearray()
    for y in range(16):
        out.append(glyph32[y]); out.append(glyph32[16 + y])
    return bytes(out)

def from_kanji2(data32):
    return bytes(data32[y * 2] for y in range(16)) + \
           bytes(data32[y * 2 + 1] for y in range(16))

def apply(path, kind, ku, ten, glyph, code_set=0, code=0):
    data = bytearray(Path(path).read_bytes())
    if kind == 'kanji':
        off = kanji_offset(ku, ten); raw = glyph
    elif kind == 'kanji2':
        off = kanji2_pattern(ku, ten) * 32; raw = to_kanji2(glyph)
    elif kind == 'font':
        off = code_set * 0x800 + code * 8; raw = glyph
    else:
        raise ValueError(kind)
    if off + len(raw) > len(data):
        raise ValueError(f'offset {off:#x} beyond ROM size {len(data)}')
    data[off:off + len(raw)] = raw
    Path(path).write_bytes(bytes(data))
    return off

def show(path, kind, ku, ten, code_set=0, code=0):
    data = Path(path).read_bytes()
    if kind == 'kanji':
        off = kanji_offset(ku, ten); return data[off:off + 32]
    if kind == 'kanji2':
        off = kanji2_pattern(ku, ten) * 32
        return from_kanji2(data[off:off + 32])
    off = code_set * 0x800 + code * 8
    return data[off:off + 8]

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('rom')
    ap.add_argument('--kind', choices=['kanji', 'kanji2', 'font'],
                    help='default: guess from filename')
    ap.add_argument('--ku', type=int); ap.add_argument('--ten', type=int)
    ap.add_argument('--set', type=int, default=0, dest='code_set')
    ap.add_argument('--code', type=int, default=0)
    ap.add_argument('--glyph-hex'); ap.add_argument('--glyph-file')
    ap.add_argument('--show', action='store_true')
    a = ap.parse_args()
    kind = a.kind or ('kanji2' if 'KANJI2' in a.rom.upper()
                      else 'font' if 'FONT' in a.rom.upper() else 'kanji')
    if a.show:
        g = show(a.rom, kind, a.ku, a.ten, a.code_set, a.code)
        print(g.hex()); return
    if a.glyph_hex: glyph = bytes.fromhex(a.glyph_hex)
    elif a.glyph_file: glyph = Path(a.glyph_file).read_bytes()
    else: ap.error('give --glyph-hex or --glyph-file (or --show)')
    want = 8 if kind == 'font' else 32
    if len(glyph) != want:
        ap.error(f'glyph must be {want} bytes, got {len(glyph)}')
    before = hashlib.md5(Path(a.rom).read_bytes()).hexdigest()
    off = apply(a.rom, kind, a.ku, a.ten, glyph, a.code_set, a.code)
    after = hashlib.md5(Path(a.rom).read_bytes()).hexdigest()
    print(f'{a.rom} kind={kind} offset={off:#x}')
    print(f'MD5 before={before}')
    print(f'MD5 after ={after}')

if __name__ == '__main__':
    main()
