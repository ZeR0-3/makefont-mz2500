#!/usr/bin/env python3
"""End-to-end check: boot generated KANJI.ROM, load editor, toggle a dot,
collect the glyph from RAM, patch a copy of the ROM, verify bytes + MD5."""
import hashlib, shutil, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from mcp_client import Mcp
import patch_rom

HERE = Path(__file__).parent
OUT = HERE.parent / 'out'

def read_glyph(mcp, slot=0):
    addr = 0x9000 + 2 + slot * 34
    dump = mcp.tool('read_memory', {'address': hex(addr), 'length': 34})
    data = []
    for line in dump.splitlines():
        part = line.split(':', 1)[1].strip()
        for tok in part.split():
            if len(tok) == 2:
                try: data.append(int(tok, 16))
                except ValueError: pass
    return data[0], data[1], bytes(data[2:34])

def main():
    mcp = Mcp('/tmp/romdir', '/tmp/mzwork')
    try:
        print(mcp.tool('run_frames', {'frames': 300}))
        print(mcp.tool('load_memory', {'path': str(HERE / 'editor.bin'),
                                       'address': '0x8000'}))
        print(mcp.tool('set_register', {'register': 'pc', 'value': '0x8000'}))
        print(mcp.tool('run_frames', {'frames': 120}))
        ku, ten, glyph = read_glyph(mcp)
        print(f'slot0 ku={ku} ten={ten} glyph={glyph.hex()}')
        rom = (OUT / 'KANJI.ROM').read_bytes()
        off = patch_rom.kanji_offset(ku, ten)
        print('ROM glyph match:', rom[off:off+32] == glyph)
        # move right x3, down x2, toggle dot at (3,2)
        for key in ['right', 'right', 'right', 'down', 'down', 'space']:
            mcp.tool('press_key', {'key': key, 'holdFrames': 6})
            mcp.tool('run_frames', {'frames': 10})
        print(mcp.tool('screenshot'))
        ku2, ten2, edited = read_glyph(mcp)
        print(f'edited ku={ku2} ten={ten2} glyph={edited.hex()}')
        diff = [(i, glyph[i], edited[i]) for i in range(32) if glyph[i] != edited[i]]
        print('byte diffs:', [(i, hex(a), hex(b)) for i, a, b in diff])
        # patch a copy and verify
        target = Path('/tmp/KANJI-patched.ROM')
        shutil.copy(OUT / 'KANJI.ROM', target)
        before = hashlib.md5(target.read_bytes()).hexdigest()
        patch_rom.apply(target, 'kanji', ku, ten, edited)
        after_bytes = target.read_bytes()
        after = hashlib.md5(after_bytes).hexdigest()
        print(f'MD5 before={before} after={after}')
        print('patched slot match:', after_bytes[off:off+32] == edited)
        # screenshot artefact -> out/editor.png
        shots = sorted(Path('/tmp/mzwork').glob('screenshot*.png'))
        if shots:
            shutil.copy(shots[-1], OUT / 'editor.png')
            print('screenshot:', OUT / 'editor.png')
    finally:
        mcp.close()

if __name__ == '__main__':
    main()
