#!/usr/bin/env python3
"""Picker check: boot editor, TAB to ku list, move, ENTER select,
toggle a dot, collect, patch a ROM copy, verify bytes + MD5."""
import hashlib, shutil, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from mcp_client import Mcp
import patch_rom
from verify_editor import read_glyph

HERE = Path(__file__).parent
OUT = HERE.parent / 'out'

def key(mcp, k):
    mcp.tool('press_key', {'key': k, 'holdFrames': 30})
    mcp.tool('run_frames', {'frames': 30})

def main():
    shutil.copy(OUT / 'KANJI.ROM', '/tmp/romdir/kanji.rom')
    mcp = Mcp('/tmp/romdir', '/tmp/mzwork')
    try:
        mcp.tool('run_frames', {'frames': 300})
        mcp.tool('load_memory', {'path': str(HERE / 'editor.bin'),
                                 'address': '0x8000'})
        mcp.tool('set_register', {'register': 'pc', 'value': '0x8000'})
        mcp.tool('run_frames', {'frames': 120})
        ku, ten, glyph = read_glyph(mcp)
        print(f'start slot0 ku={ku} ten={ten}')
        key(mcp, 'm')                 # picker, ku20 ten33 cursor
        key(mcp, 'q')                   # ku21
        key(mcp, 'a')                   # back to ku20
        mcp.tool('screenshot')
        shots = sorted(Path('/tmp/mzwork').glob('screenshot*.png'))
        if shots:
            shutil.copy(shots[-1], OUT / 'editor-picker.png')
            print('picker screenshot:', OUT / 'editor-picker.png')
        key(mcp, 'right')               # ten34
        key(mcp, 'down')                # ten60
        key(mcp, 'cr')               # select -> edit screen
        ku, ten, glyph = read_glyph(mcp)
        print(f'selected ku={ku} ten={ten}')
        rom = (OUT / 'KANJI.ROM').read_bytes()
        off = patch_rom.kanji_offset(ku, ten)
        print('ROM glyph match:', rom[off:off+32] == glyph)
        # TAB -> ESC returns without changing slot
        key(mcp, 'm'); key(mcp, 'right'); key(mcp, 'esc')
        ku2, ten2, glyph2 = read_glyph(mcp)
        print(f'after esc ku={ku2} ten={ten2} unchanged={glyph2 == glyph}')
        # toggle dot at cursor (0,0) and patch
        key(mcp, 'space')
        mcp.tool('screenshot')
        shots = sorted(Path('/tmp/mzwork').glob('screenshot*.png'))
        if shots:
            shutil.copy(shots[-1], OUT / 'editor-picker-edit.png')
        ku3, ten3, edited = read_glyph(mcp)
        diff = [(i, glyph[i], edited[i]) for i in range(32)
                if glyph[i] != edited[i]]
        print('byte diffs:', [(i, hex(a), hex(b)) for i, a, b in diff])
        target = Path('/tmp/KANJI-picker-patched.ROM')
        shutil.copy(OUT / 'KANJI.ROM', target)
        before = hashlib.md5(target.read_bytes()).hexdigest()
        patch_rom.apply(target, 'kanji', ku, ten, edited)
        after_bytes = target.read_bytes()
        after = hashlib.md5(after_bytes).hexdigest()
        print(f'MD5 before={before} after={after}')
        print('patched slot match:', after_bytes[off:off+32] == edited)
    finally:
        mcp.close()

if __name__ == '__main__':
    main()
