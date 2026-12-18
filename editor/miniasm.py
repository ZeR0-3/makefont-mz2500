#!/usr/bin/env python3
"""Tiny two-pass Z80 assembler for the subset editor.asm uses.
No external assembler was available in the sandbox; this covers only the
instruction forms the editor source contains and fails loudly otherwise.
"""
import re, sys

R = {'b':0,'c':1,'d':2,'e':3,'h':4,'l':5,'(hl)':6,'a':7}
RP = {'bc':0,'de':1,'hl':2,'sp':3}
CC = {'nz':0,'z':1,'nc':2,'c':3,'po':4,'pe':5,'p':6,'m':7}

def parse_num(s, syms):
    s = s.strip()
    if s in syms: return syms[s]
    if s.startswith('$'): return int(s[1:], 16)
    if s.lower().endswith('h') and re.fullmatch(r'[0-9][0-9a-fA-F]*h', s):
        return int(s[:-1], 16)
    if s.startswith("'") and s.endswith("'") and len(s) == 3: return ord(s[1])
    # simple a+b / a-b with one operator
    m = re.fullmatch(r'(.+?)([+-])(.+)', s)
    if m and not s.startswith('-'):
        a, op, b = m.groups()
        return parse_num(a, syms) + (parse_num(b, syms) if op == '+' else -parse_num(b, syms))
    try: return int(s, 0)
    except ValueError: return 0  # forward reference, pass 2 resolves

def split_ops(s):
    out, depth, cur = [], 0, ''
    for ch in s:
        if ch == '(': depth += 1
        if ch == ')': depth -= 1
        if ch == ',' and depth == 0:
            out.append(cur.strip()); cur = ''
        else: cur += ch
    if cur.strip(): out.append(cur.strip())
    return out

class Asm:
    def __init__(self):
        self.syms = {}; self.lines = []; self.org = 0
    def load(self, text):
        for raw in text.splitlines():
            line = raw.split(';')[0].rstrip()
            if not line.strip(): continue
            self.lines.append(line)
    def assemble(self):
        # pass 1: symbols + sizes (encode with dummy values to measure)
        for _ in range(2):
            self.pc = self.org; self.out = bytearray(); self.base = None
            for line in self.lines:
                self.one(line)
        return bytes(self.out), self.base
    def emit(self, *bs):
        if self.base is None: self.base = self.pc
        for b in bs: self.out.append(b & 0xFF)
        self.pc += len(bs)
    def one(self, line):
        label = None
        m = re.match(r'^([A-Za-z_][\w]*):\s*(.*)$', line)
        if m:
            label, line = m.group(1), m.group(2)
            self.syms[label] = self.pc
            if not line.strip(): return
        m = re.match(r'^([A-Za-z_][\w]*)\s+equ\s+(.+)$', line, re.I)
        if m:
            try: self.syms[m.group(1)] = parse_num(m.group(2), self.syms)
            except Exception: pass
            return
        parts = line.strip().split(None, 1)
        mn = parts[0].lower(); rest = parts[1] if len(parts) > 1 else ''
        ops = split_ops(rest) if rest else []
        lo = [o.lower().replace(' ', '') for o in ops]
        N = lambda s: parse_num(s, self.syms)
        def nn(v): return [v & 0xFF, (v >> 8) & 0xFF]
        if mn == 'org':
            target = N(rest)
            if self.base is not None and target > self.pc:
                self.out.extend(bytes(target - self.pc))
            self.pc = target; self.org = self.pc; return
        if mn == 'db':
            for o in ops:
                if o.startswith('"'):
                    for ch in o[1:-1]: self.emit(ord(ch))
                else: self.emit(N(o))
            return
        if mn == 'dw':
            for o in ops: self.emit(*nn(N(o)))
            return
        if mn == 'ds':
            n = N(ops[0]); v = N(ops[1]) if len(ops) > 1 else 0
            for _ in range(n): self.emit(v)
            return
        if mn == 'nop': return self.emit(0)
        if mn == 'ret':
            if not ops: return self.emit(0xC9)
            return self.emit(0xC0 + CC[lo[0]] * 8)
        if mn in ('di','ei','halt','exx','ldir','lddr','cpl','neg','daa','scf','ccf','rla','rra','rlca','rrca'):
            table = {'di':0xF3,'ei':0xFB,'halt':0x76,'exx':0xD9,'cpl':0x2F,'daa':0x27,
                     'scf':0x37,'ccf':0x3F,'rla':0x17,'rra':0x1F,'rlca':0x07,'rrca':0x0F}
            if mn == 'ldir': return self.emit(0xED, 0xB0)
            if mn == 'lddr': return self.emit(0xED, 0xB8)
            if mn == 'neg': return self.emit(0xED, 0x44)
            return self.emit(table[mn])
        if mn == 'ex':
            assert lo == ['de','hl']; return self.emit(0xEB)
        if mn == 'push': return self.emit(0xC5 + (RP[lo[0]] if lo[0] != 'af' else 3) * 16)
        if mn == 'pop': return self.emit(0xC1 + (RP[lo[0]] if lo[0] != 'af' else 3) * 16)
        if mn == 'jp':
            if len(ops) == 1:
                if lo[0] == '(hl)': return self.emit(0xE9)
                return self.emit(0xC3, *nn(N(ops[0])))
            return self.emit(0xC2 + CC[lo[0]] * 8, *nn(N(ops[1])))
        if mn == 'call':
            if len(ops) == 1: return self.emit(0xCD, *nn(N(ops[0])))
            return self.emit(0xC4 + CC[lo[0]] * 8, *nn(N(ops[1])))
        if mn == 'jr':
            if len(ops) == 1: cond, tgt = None, ops[0]
            else: cond, tgt = lo[0], ops[1]
            op = 0x18 if cond is None else 0x20 + CC[cond] * 8
            try: d = N(tgt) - (self.pc + 2)
            except Exception: d = 0
            if tgt in self.syms and not -128 <= d <= 127:
                raise ValueError(f'jr out of range: {line} ({d})')
            return self.emit(op, d & 0xFF)
        if mn == 'djnz':
            try: d = N(ops[0]) - (self.pc + 2)
            except Exception: d = 0
            if ops[0] in self.syms and not -128 <= d <= 127:
                raise ValueError(f'djnz out of range: {line} ({d})')
            return self.emit(0x10, d & 0xFF)
        if mn == 'out':
            assert lo[1] == 'a' and lo[0].startswith('(')
            return self.emit(0xD3, N(ops[0][1:-1]))
        if mn == 'in':
            assert lo[0] == 'a' and lo[1].startswith('(')
            return self.emit(0xDB, N(ops[1][1:-1]))
        if mn in ('inc','dec'):
            base = 0x04 if mn == 'inc' else 0x05
            if lo[0] in R: return self.emit(base + R[lo[0]] * 8)
            return self.emit((0x03 if mn == 'inc' else 0x0B) + RP[lo[0]] * 16)
        if mn == 'add':
            if lo[0] == 'hl': return self.emit(0x09 + RP[lo[1]] * 16)
            if lo[0] == 'a' and lo[1] in R: return self.emit(0x80 + R[lo[1]])
            if lo[0] == 'a': return self.emit(0xC6, N(ops[1]))
            raise ValueError(line)
        if mn == 'adc' and lo[0] == 'hl': return self.emit(0xED, 0x4A + RP[lo[1]] * 16)
        if mn == 'sbc' and lo[0] == 'hl': return self.emit(0xED, 0x42 + RP[lo[1]] * 16)
        alu = {'sub':0x90,'and':0xA0,'xor':0xA8,'or':0xB0,'cp':0xB8,'adc':0x88,'sbc':0x98}
        if mn in alu:
            o = lo[-1]
            if o in R: return self.emit(alu[mn] + R[o])
            return self.emit(alu[mn] + 0x46, N(ops[-1]))
        if mn in ('srl','sla','sra','rl','rr','rlc','rrc','bit','res','set'):
            if mn in ('bit','res','set'):
                b = N(ops[0]); base = {'bit':0x40,'res':0x80,'set':0xC0}[mn]
                return self.emit(0xCB, base + b * 8 + R[lo[1]])
            base = {'rlc':0,'rrc':8,'rl':16,'rr':24,'sla':32,'sra':40,'srl':56}[mn]
            return self.emit(0xCB, base + R[lo[0]])
        if mn == 'ld':
            d, s = lo
            if d in R and s in R:
                assert not (d == '(hl)' and s == '(hl)')
                return self.emit(0x40 + R[d] * 8 + R[s])
            if d in R and not s.startswith('('):
                return self.emit(0x06 + R[d] * 8, N(ops[1]))
            if d == 'a' and s.startswith('(') and s[1:-1] in ('bc','de'):
                return self.emit(0x0A if s == '(bc)' else 0x1A)
            if s == 'a' and d.startswith('(') and d[1:-1] in ('bc','de'):
                return self.emit(0x02 if d == '(bc)' else 0x12)
            if d == 'a' and s.startswith('('):
                return self.emit(0x3A, *nn(N(ops[1][1:-1])))
            if s == 'a' and d.startswith('('):
                return self.emit(0x32, *nn(N(ops[0][1:-1])))
            if d in RP and s.startswith('('):
                op = {'bc':0x4B,'de':0x5B,'hl':0x2A,'sp':0x7B}[d]
                return self.emit(*([0xED, op] if d != 'hl' else [op]), *nn(N(ops[1][1:-1])))
            if s in RP and d.startswith('('):
                op = {'bc':0x43,'de':0x53,'hl':0x22,'sp':0x73}[s]
                return self.emit(*([0xED, op] if s != 'hl' else [op]), *nn(N(ops[0][1:-1])))
            if d in RP:
                return self.emit(0x01 + RP[d] * 16, *nn(N(ops[1])))
            if d == 'sp' and s == 'hl': return self.emit(0xF9)
        raise ValueError('unsupported: ' + line)

if __name__ == '__main__':
    src = open(sys.argv[1]).read()
    a = Asm(); a.load(src)
    data, base = a.assemble()
    open(sys.argv[2], 'wb').write(data)
    print(f'base={base:04X} size={len(data)}')
    for k in sorted(a.syms): print(f'{k}={a.syms[k]:04X}')
