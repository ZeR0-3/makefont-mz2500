#!/usr/bin/env python3
"""D88 + FAT12 (MSX-DOS / LSX-Dodgers style) host tool.

List, extract and insert files in a D88 disk image whose filesystem is
FAT12 with 512-byte sectors (720KB: 80 cyl x 2 heads x 9 sectors).
System tracks (256-byte sectors) are left untouched; filesystem LBAs
map straight to CHS (9 sectors/track, 2 heads) and only 512-byte
sectors are read/written.

Usage:
  d88fat.py image.d88 list
  d88fat.py image.d88 extract NAME.EXT out.bin
  d88fat.py image.d88 insert KANJI.ROM [NAME.EXT]
  d88fat.py image.d88 delete NAME.EXT
  d88fat.py image.d88 create   (empty FAT12 data disk, no boot code)
"""
import struct, sys
from pathlib import Path

class D88:
    def __init__(self, path):
        self.path = Path(path)
        self.data = bytearray(self.path.read_bytes())
        self.tracks = [struct.unpack('<I', self.data[0x20 + i * 4:0x24 + i * 4])[0]
                       for i in range(164)]
        self.sectors = {}   # (cyl, head, rec) -> file offset of data
        for off in self.tracks:
            if not off: continue
            pos = off
            while pos + 16 <= len(self.data):
                c, h, r, n = self.data[pos:pos + 4]
                count = struct.unpack('<H', self.data[pos + 4:pos + 6])[0]
                dlen = struct.unpack('<H', self.data[pos + 14:pos + 16])[0]
                if count == 0 or dlen == 0: break
                self.sectors[(c, h, r)] = (pos + 16, dlen)
                pos += 16 + dlen
                if r >= count: break
    def read_sector(self, lba):
        cyl, rem = divmod(lba, 18)
        head, sec = divmod(rem, 9)
        off, dlen = self.sectors[(cyl, head, sec + 1)]
        if dlen != 512:
            raise ValueError(f'LBA {lba} is a {dlen}-byte sector, not FAT area')
        return bytes(self.data[off:off + 512])
    def write_sector(self, lba, payload):
        assert len(payload) == 512
        cyl, rem = divmod(lba, 18)
        head, sec = divmod(rem, 9)
        off, dlen = self.sectors[(cyl, head, sec + 1)]
        if dlen != 512:
            raise ValueError(f'LBA {lba} is a {dlen}-byte sector, not FAT area')
        self.data[off:off + 512] = payload
    def save(self):
        self.path.write_bytes(bytes(self.data))

class Fat12:
    def __init__(self, d88):
        self.d = d88
        boot = d88.read_sector(0)
        self.bps = struct.unpack('<H', boot[11:13])[0]
        self.spc = boot[13]
        self.reserved = struct.unpack('<H', boot[14:16])[0]
        self.nfats = boot[16]
        self.root_entries = struct.unpack('<H', boot[17:19])[0]
        self.fat_size = struct.unpack('<H', boot[22:24])[0]
        self.root_lba = self.reserved + self.nfats * self.fat_size
        self.root_secs = self.root_entries * 32 // 512
        self.data_lba = self.root_lba + self.root_secs
        self.fat = bytearray()
        for i in range(self.fat_size):
            self.fat += d88.read_sector(self.reserved + i)
    def fat_get(self, cluster):
        i = cluster * 3 // 2
        v = self.fat[i] | (self.fat[i + 1] << 8)
        return (v >> 4) if cluster & 1 else (v & 0xFFF)
    def fat_set(self, cluster, value):
        i = cluster * 3 // 2
        v = self.fat[i] | (self.fat[i + 1] << 8)
        if cluster & 1: v = (v & 0x000F) | (value << 4)
        else: v = (v & 0xF000) | value
        self.fat[i] = v & 0xFF; self.fat[i + 1] = v >> 8
    def flush_fat(self):
        for f in range(self.nfats):
            for i in range(self.fat_size):
                self.d.write_sector(self.reserved + f * self.fat_size + i,
                                    bytes(self.fat[i * 512:(i + 1) * 512]))
    def root(self):
        entries = []
        for s in range(self.root_secs):
            sec = self.d.read_sector(self.root_lba + s)
            for i in range(16):
                e = sec[i * 32:(i + 1) * 32]
                if e[0] == 0x00: return entries
                if e[0] == 0xE5: continue
                entries.append((s, i, e))
        return entries
    @staticmethod
    def name_of(e):
        base = e[:8].decode('ascii', 'replace').strip()
        ext = e[8:11].decode('ascii', 'replace').strip()
        return base + ('.' + ext if ext else '')
    def cluster_lba(self, cluster):
        return self.data_lba + (cluster - 2) * self.spc
    def read_file(self, name):
        for s, i, e in self.root():
            if self.name_of(e).upper() == name.upper():
                size = struct.unpack('<I', e[28:32])[0]
                cluster = struct.unpack('<H', e[26:28])[0]
                out = bytearray()
                while 2 <= cluster < 0xFF8:
                    for k in range(self.spc):
                        out += self.d.read_sector(self.cluster_lba(cluster) + k)
                    cluster = self.fat_get(cluster)
                return bytes(out[:size])
        raise FileNotFoundError(name)
    def delete(self, name):
        for s, i, e in self.root():
            if self.name_of(e).upper() == name.upper():
                cluster = struct.unpack('<H', e[26:28])[0]
                while 2 <= cluster < 0xFF8:
                    nxt = self.fat_get(cluster)
                    self.fat_set(cluster, 0)
                    cluster = nxt
                sec = bytearray(self.d.read_sector(self.root_lba + s))
                sec[i * 32] = 0xE5
                self.d.write_sector(self.root_lba + s, bytes(sec))
                self.flush_fat(); self.d.save()
                return True
        return False
    def write_file(self, name, payload):
        if any(self.name_of(e).upper() == name.upper() for _, _, e in self.root()):
            self.delete(name)
            self.__init__(self.d)  # reload FAT/root after delete
        base, _, ext = name.upper().partition('.')
        raw_name = base.ljust(8)[:8].encode() + ext.ljust(3)[:3].encode()
        nclusters = max(1, (len(payload) + self.spc * 512 - 1) // (self.spc * 512))
        free = []
        cluster = 2
        while len(free) < nclusters:
            if self.fat_get(cluster) == 0: free.append(cluster)
            cluster += 1
            if cluster > 0xFF0: raise ValueError('disk full')
        for j, cl in enumerate(free):
            self.fat_set(cl, free[j + 1] if j + 1 < len(free) else 0xFFF)
            chunk = payload[j * self.spc * 512:(j + 1) * self.spc * 512]
            chunk = chunk.ljust(self.spc * 512, b'\x00')
            for k in range(self.spc):
                self.d.write_sector(self.cluster_lba(cl) + k,
                                    chunk[k * 512:(k + 1) * 512])
        # root entry
        placed = False
        for s in range(self.root_secs):
            sec = bytearray(self.d.read_sector(self.root_lba + s))
            for i in range(16):
                if sec[i * 32] in (0x00, 0xE5):
                    entry = bytearray(32)
                    entry[:11] = raw_name
                    entry[11] = 0x20
                    struct.pack_into('<H', entry, 26, free[0])
                    struct.pack_into('<I', entry, 28, len(payload))
                    sec[i * 32:(i + 1) * 32] = entry
                    self.d.write_sector(self.root_lba + s, bytes(sec))
                    placed = True; break
            if placed: break
        if not placed: raise ValueError('root directory full')
        self.flush_fat(); self.d.save()

def main():
    if len(sys.argv) < 3:
        print(__doc__); return 2
    if sys.argv[2] == 'create':
        create_blank(sys.argv[1]); print(f'created {sys.argv[1]}'); return 0
    d88 = D88(sys.argv[1]); fat = Fat12(d88)
    cmd = sys.argv[2]
    if cmd == 'list':
        print(f'bps={fat.bps} spc={fat.spc} reserved={fat.reserved} '
              f'nfats={fat.nfats} fat_size={fat.fat_size} root={fat.root_entries} '
              f'data_lba={fat.data_lba}')
        for _, _, e in fat.root():
            print(f"{fat.name_of(e):14s} {struct.unpack('<I', e[28:32])[0]:8d} bytes")
    elif cmd == 'extract':
        data = fat.read_file(sys.argv[3])
        Path(sys.argv[4]).write_bytes(data)
        print(f'{sys.argv[3]} -> {sys.argv[4]} ({len(data)} bytes)')
    elif cmd == 'insert':
        payload = Path(sys.argv[3]).read_bytes()
        name = sys.argv[4] if len(sys.argv) > 4 else Path(sys.argv[3]).name
        fat.write_file(name, payload)
        print(f'{sys.argv[3]} -> {name} ({len(payload)} bytes)')
    elif cmd == 'delete':
        print('deleted' if fat.delete(sys.argv[3]) else 'not found')
    else:
        print(__doc__); return 2
    return 0


def create_blank(path, name=b'FONTEDIT'):
    """Create an empty FAT12 D88 (720KB geometry, no boot code: data disk
    for use alongside a bootable LSX-Dodgers/MSX-DOS system disk)."""
    tracks = []
    body = bytearray()
    header_size = 0x20 + 164 * 4
    for cyl in range(80):
        for head in range(2):
            tracks.append(header_size + len(body))
            for sec in range(1, 10):
                body += bytes([cyl, head, sec, 2]) + struct.pack('<H', 9) \
                    + bytes([0, 0, 0]) + bytes(5) + struct.pack('<H', 512)
                payload = bytearray(512)
                lba = (cyl * 2 + head) * 9 + (sec - 1)
                if lba == 0:
                    payload[0:3] = b'\xEB\xFE\x90'
                    payload[3:11] = b'FONTEDIT'
                    struct.pack_into('<H', payload, 11, 512)
                    payload[13] = 2
                    struct.pack_into('<H', payload, 14, 1)
                    payload[16] = 2
                    struct.pack_into('<H', payload, 17, 112)
                    struct.pack_into('<H', payload, 19, 1440)
                    payload[21] = 0xF9
                    struct.pack_into('<H', payload, 22, 3)
                    struct.pack_into('<H', payload, 24, 9)
                    struct.pack_into('<H', payload, 26, 2)
                if lba in (1, 4):  # FAT starts
                    payload[0:3] = b'\xF9\xFF\xFF'
                body += payload
    header = bytearray(header_size)
    header[:len(name)] = name
    header[0x1B] = 0x10
    struct.pack_into('<I', header, 0x1C, header_size + len(body))
    for i, off in enumerate(tracks):
        struct.pack_into('<I', header, 0x20 + i * 4, off)
    Path(path).write_bytes(bytes(header) + bytes(body))

if __name__ == '__main__':
    sys.exit(main())
