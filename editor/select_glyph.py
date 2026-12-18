#!/usr/bin/env python3
"""PC側から漢字を選んでMZ-2500グリフエディタへ送り、編集結果をROMへ書き戻す。

使い方:
  python3 select_glyph.py 鬱薔薇
  python3 select_glyph.py 鬱 --rom ../out/KANJI.ROM

区点は同梱の割り当て表（../mz2500_font.py に埋め込み）で引くので、
番号を調べる必要はない。
エミュレータ（zabaglione Web Emulator MCP）を起動し、エディタをロードして
指定した文字（最大8字）をスロットへ注入する。観戦ビュー
http://127.0.0.1:8425/ をブラウザで開くと画面が見える。
編集キーはこのターミナルで受ける（カーソルキー移動、SPACE反転、
N/Pスロット、L再読込、C全消去、I反転）。Enterで終了し、
編集結果をROMファイルへパッチする（.bakに控えを残す）。

検証用: --keys "right,right,down,space" でキー列を送って即終了、
--no-patch でパッチせず回収結果だけ表示、--screenshot で画面保存。
"""
import argparse, base64, hashlib, json, shutil, sys, threading, zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from mcp_client import Mcp
import patch_rom

HERE = Path(__file__).parent
SEGMENTS = HERE / 'segments.json'  # あれば優先、無ければ埋め込み表を使う
BUF = 0x9000
MAX_SLOTS = 8

def load_segments():
    if SEGMENTS.exists():
        return json.loads(SEGMENTS.read_text())
    sys.path.insert(0, str(HERE.parent))
    import mz2500_font
    return json.loads(zlib.decompress(base64.b85decode(mz2500_font.SEGMENTS_B85)))

def build_table():
    """char -> (ku, ten) from the MZ-2500 old-JIS assignment table."""
    table = {}
    for s in load_segments():
        ku = s['base'] // 100
        for col, ch in s['chars'].items():
            if ch and ch not in table:
                table[ch] = (ku, s['base'] % 100 + int(col))
    return table

def read_mem(mcp, addr, length):
    dump = mcp.tool('read_memory', {'address': hex(addr), 'length': length})
    data = []
    for line in dump.splitlines():
        if ':' not in line:
            continue
        for tok in line.split(':', 1)[1].split():
            if len(tok) == 2:
                try: data.append(int(tok, 16))
                except ValueError: pass
    return bytes(data[:length])

def write_mem(mcp, addr, data):
    mcp.tool('write_memory', {'address': hex(addr), 'bytes': data.hex()})

def inject(mcp, slots):
    """slots: list of (ku, ten, glyph32). Write buffer, then raise request flag."""
    buf = bytearray([len(slots), 0])
    for ku, ten, glyph in slots:
        buf += bytes([ku, ten]) + glyph
    write_mem(mcp, BUF, bytes(buf))
    # flags last: bit0 use buffer as-is, bit1 host request (editor redraws)
    write_mem(mcp, BUF + 1, bytes([0b011]))
    mcp.tool('run_frames', {'frames': 30})

def collect(mcp, count):
    out = []
    for i in range(count):
        d = read_mem(mcp, BUF + 2 + i * 34, 34)
        out.append((d[0], d[1], d[2:34]))
    return out

KEYMAP = {'up': 'up', 'down': 'down', 'left': 'left', 'right': 'right',
          'space': 'space', 'n': 'n', 'p': 'p', 'l': 'l', 'c': 'c', 'i': 'i',
          'q': 'q', 'a': 'a', 'w': 'w', 's': 's',
          'tab': 'tab', 'enter': 'cr', 'esc': 'esc', 'm': 'm'}

def send_key(mcp, key):
    mcp.tool('press_key', {'key': key, 'holdFrames': 6})
    mcp.tool('run_frames', {'frames': 10})

def interactive(mcp):
    """Forward terminal keys to the emulator while it runs; Enter finishes."""
    import termios, tty
    stop = threading.Event()
    lock = threading.Lock()
    def runner():
        while not stop.is_set():
            with lock:
                mcp.tool('run_frames', {'frames': 6})
    t = threading.Thread(target=runner, daemon=True)
    t.start()
    print('編集キー: カーソル移動 / SPACE反転 / N,Pスロット / L再読込 / '
          'C全消去 / I反転 / Enter終了してROMへ書き戻し')
    print('画面: http://127.0.0.1:8425/ をブラウザで開く')
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        while True:
            ch = sys.stdin.read(1)
            if ch in ('\r', '\n', '\x1b') and ch != '\x1b':
                break
            if ch == '\x03':  # Ctrl-C: abort without patching
                stop.set(); t.join()
                raise KeyboardInterrupt
            key = None
            if ch == '\x1b':
                seq = sys.stdin.read(2)
                key = {'[A': 'up', '[B': 'down', '[C': 'right',
                       '[D': 'left'}.get(seq)
                if key is None:
                    break  # bare Esc finishes
            elif ch == ' ':
                key = 'space'
            elif ch.lower() in KEYMAP:
                key = ch.lower()
            if key:
                with lock:
                    send_key(mcp, key)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
        stop.set(); t.join()

def main():
    ap = argparse.ArgumentParser(description='漢字を選んでエディタへ送る')
    ap.add_argument('chars', help='編集したい文字（最大8字）例: 鬱薔薇')
    ap.add_argument('--rom', default=str(HERE.parent / 'out/KANJI.ROM'),
                    help='パッチ先KANJI.ROM（既定 ../out/KANJI.ROM）')
    ap.add_argument('--rom-dir', default='/tmp/romdir',
                    help='エミュレータ用ROM一式（ipl/kanji/dict.rom）')
    ap.add_argument('--workdir', default='/tmp/mzwork')
    ap.add_argument('--keys', help='検証用キー列（カンマ区切り）指定時は対話しない')
    ap.add_argument('--no-patch', action='store_true', help='ROMへ書き戻さない')
    ap.add_argument('--screenshot', help='注入後のスクリーンショット保存先PNG')
    a = ap.parse_args()

    chars = list(dict.fromkeys(a.chars))  # dedupe, keep order
    if len(chars) > MAX_SLOTS:
        ap.error(f'一度に編集できるのは{MAX_SLOTS}字までです')
    table = build_table()
    missing = [c for c in chars if c not in table]
    if missing:
        print(f'エラー: 対応表に無い文字です: {"".join(missing)}'
              '（MZ-2500の文字集合に含まれていません）', file=sys.stderr)
        return 1
    rom_path = Path(a.rom)
    rom = rom_path.read_bytes()
    slots = []
    for c in chars:
        ku, ten = table[c]
        off = patch_rom.kanji_offset(ku, ten)
        slots.append((ku, ten, rom[off:off + 32]))
        print(f'{c}: 区{ku} 点{ten}')

    # emulator ROM dir must hold the generated kanji.rom being edited
    rom_dir = Path(a.rom_dir)
    if not (rom_dir / 'ipl.rom').exists():
        print(f'エラー: {rom_dir} に ipl.rom がありません。'
              '--rom-dir でROM一式の場所を指定してください', file=sys.stderr)
        return 1
    shutil.copy(rom_path, rom_dir / 'kanji.rom')
    Path(a.workdir).mkdir(parents=True, exist_ok=True)

    mcp = Mcp(str(rom_dir), a.workdir,
              spectate_port=0 if a.keys else 8425)
    try:
        mcp.tool('run_frames', {'frames': 300})
        mcp.tool('load_memory', {'path': str(HERE / 'editor.bin'),
                                 'address': '0x8000'})
        mcp.tool('set_register', {'register': 'pc', 'value': '0x8000'})
        mcp.tool('run_frames', {'frames': 120})
        inject(mcp, slots)
        got = collect(mcp, len(slots))
        for c, (ku, ten, glyph), (gku, gten, gglyph) in zip(chars, slots, got):
            ok = (ku, ten, glyph) == (gku, gten, gglyph)
            print(f'注入確認 {c}: 区{gku} 点{gten} 字形一致={ok}')
            if not ok:
                print('エラー: エディタへの注入が一致しません', file=sys.stderr)
                return 1
        if a.screenshot:
            mcp.tool('screenshot')
            shots = sorted(Path(a.workdir).glob('screenshot*.png'))
            if shots:
                shutil.copy(shots[-1], a.screenshot)
                print(f'スクリーンショット: {a.screenshot}')
        if a.keys:
            for key in a.keys.split(','):
                send_key(mcp, KEYMAP[key.strip().lower()])
        elif sys.stdin.isatty():
            interactive(mcp)
        else:
            print('対話ターミナルではないため編集をスキップします'
                  '（--keys でキー列を指定できます）')
        edited = collect(mcp, len(slots))
    except KeyboardInterrupt:
        print('\n中止しました（ROMは変更していません）')
        return 130
    finally:
        mcp.close()

    changed = [(c, ku, ten, glyph)
               for c, (ku, ten, glyph), (_, _, orig)
               in zip(chars, edited, slots) if glyph != orig]
    if not changed:
        print('変更なし。ROMはそのままです')
        return 0
    for c, ku, ten, _ in changed:
        print(f'変更: {c}（区{ku} 点{ten}）')
    if a.no_patch:
        print('--no-patch のため書き戻しません')
        return 0
    backup = rom_path.with_suffix(rom_path.suffix + '.bak')
    shutil.copy(rom_path, backup)
    before = hashlib.md5(rom_path.read_bytes()).hexdigest()
    for c, ku, ten, glyph in changed:
        patch_rom.apply(rom_path, 'kanji', ku, ten, glyph)
    after = hashlib.md5(rom_path.read_bytes()).hexdigest()
    print(f'書き戻し完了: {rom_path}（控え: {backup}）')
    print(f'MD5 before={before}')
    print(f'MD5 after ={after}')
    return 0

if __name__ == '__main__':
    sys.exit(main())
