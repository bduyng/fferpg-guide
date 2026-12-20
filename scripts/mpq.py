"""Minimal MPQ (v1) reader for WC3 maps: zlib/bzip2/pkware, encrypted files. Usage: mpq.py <map> <out_dir> [names...]"""
import struct, zlib, bz2, sys, os

def _table():
    t = [0]*0x500; seed = 0x00100001
    for i in range(0x100):
        idx = i
        for _ in range(5):
            seed = (seed*125+3) % 0x2AAAAB; t1 = (seed & 0xFFFF) << 16
            seed = (seed*125+3) % 0x2AAAAB; t[idx] = t1 | (seed & 0xFFFF); idx += 0x100
    return t
T = _table()

def h(s, kind):
    s1, s2 = 0x7FED7FED, 0xEEEEEEEE
    for c in s.upper().replace('/', '\\').encode('latin1'):
        s1 = (T[(kind << 8) + c] ^ (s1 + s2)) & 0xFFFFFFFF
        s2 = (c + s1 + s2 + (s2 << 5) + 3) & 0xFFFFFFFF
    return s1

def decrypt(data, key):
    n = len(data)//4; v = list(struct.unpack('<%dI' % n, data[:n*4])); s2 = 0xEEEEEEEE
    for i in range(n):
        s2 = (s2 + T[0x400 + (key & 0xFF)]) & 0xFFFFFFFF
        c = v[i] ^ ((key + s2) & 0xFFFFFFFF)
        key = ((((~key) << 0x15) + 0x11111111) | (key >> 0x0B)) & 0xFFFFFFFF
        s2 = (c + s2 + (s2 << 5) + 3) & 0xFFFFFFFF
        v[i] = c
    return struct.pack('<%dI' % n, *v) + data[n*4:]

def explode(data):
    # PKWARE DCL implode decompressor
    import itertools
    LEN_BITS=[3,2,3,3,4,4,4,5,5,5,5,6,6,6,7,7]; LEN_CODE=[5,3,1,6,10,2,12,20,4,24,8,48,16,32,64,0]
    EX_BITS=[0,0,0,0,0,0,0,0,1,2,3,4,5,6,7,8]; LEN_BASE=[0,1,2,3,4,5,6,7,8,10,14,22,38,70,134,262]
    DIST_BITS=[2,4,4,5,5,5,5,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,8,8,8,8,8,8,8,8,8,8,8,8,8,8,8,8]
    DIST_CODE=[0x03,0x0D,0x05,0x19,0x09,0x11,0x01,0x3E,0x1E,0x2E,0x0E,0x36,0x16,0x26,0x06,0x3A,0x1A,0x2A,0x0A,0x32,0x12,0x22,0x42,0x02,0x7C,0x3C,0x5C,0x1C,0x6C,0x2C,0x4C,0x0C,0x74,0x34,0x54,0x14,0x64,0x24,0x44,0x04,0x78,0x38,0x58,0x18,0x68,0x28,0x48,0x08,0xF0,0x70,0xB0,0x30,0xD0,0x50,0x90,0x10,0xE0,0x60,0xA0,0x20,0xC0,0x40,0x80,0x00]
    ctype, dsize = data[0], data[1]
    if ctype != 0: raise ValueError('pkware ascii mode unsupported')
    pos=2; bitbuf=0; bits=0
    def get(n):
        nonlocal pos,bitbuf,bits
        while bits < n:
            bitbuf |= (data[pos] if pos < len(data) else 0) << bits; pos+=1; bits+=8
        v = bitbuf & ((1<<n)-1); bitbuf >>= n; bits -= n; return v
    def decode(codes, lens):
        code=0; 
        for l in range(1,17):
            code |= get(1) << (l-1)
            for i,(c,cl) in enumerate(zip(codes,lens)):
                if cl==l and c==code: return i
        raise ValueError('bad code')
    out=bytearray()
    while True:
        if get(1)==0: out.append(get(8)); continue
        li = decode(LEN_CODE, LEN_BITS)
        ln = LEN_BASE[li] + (get(EX_BITS[li]) if EX_BITS[li] else 0) + 2
        if ln == 519: break
        di = decode(DIST_CODE, DIST_BITS)
        if ln == 2: dist = (di << 2) | get(2)
        else: dist = (di << dsize) | get(dsize)
        dist += 1
        for _ in range(ln): out.append(out[-dist])
    return bytes(out)

def decomp(b, usize):
    if len(b) >= usize: return b[:usize]
    m = b[0]; d = b[1:]
    if m & 0x08: d = explode(d); m &= ~0x08
    if m & 0x10: d = bz2.decompress(d); m &= ~0x10
    if m & 0x02: d = zlib.decompress(d); m &= ~0x02
    if m & 0x01: raise ValueError('huffman unsupported')
    if m: raise ValueError('unsupported compression %x' % b[0])
    return d

class MPQ:
    def __init__(self, path):
        self.f = open(path,'rb').read()
        off = self.f.find(b'MPQ\x1a')
        while off >= 0 and off % 512: off = self.f.find(b'MPQ\x1a', off+1)
        self.off = off
        hs, asz, ver, ss, hp, bp, hn, bn = struct.unpack('<IIHHIIII', self.f[off+4:off+32])
        self.sector = 512 << ss
        ht = decrypt(self.f[off+hp: off+hp+hn*16], h('(hash table)',3))
        self.hash = [struct.unpack('<IIHHI', ht[i*16:i*16+16]) for i in range(hn)]
        bt = decrypt(self.f[off+bp: off+bp+bn*16], h('(block table)',3))
        self.block = [struct.unpack('<IIII', bt[i*16:i*16+16]) for i in range(bn)]
    def find(self, name):
        a, b, i0 = h(name,1), h(name,2), h(name,0) % len(self.hash)
        for k in range(len(self.hash)):
            e = self.hash[(i0+k) % len(self.hash)]
            if e[4] == 0xFFFFFFFF: return None
            if e[0]==a and e[1]==b and e[4] != 0xFFFFFFFE: return e[4]
        return None
    def read(self, name):
        bi = self.find(name)
        if bi is None or bi >= len(self.block): return None
        pos, csize, usize, flags = self.block[bi]
        pos &= 0xFFFFFFFF
        raw = self.f[self.off+pos: self.off+pos+csize]
        key = None
        if flags & 0x10000:
            key = h(name.replace('/','\\').split('\\')[-1], 3)
            if flags & 0x20000: key = ((key + pos) ^ usize) & 0xFFFFFFFF
        if flags & 0x1000000:  # single unit
            if key is not None: raw = decrypt(raw, key)
            return decomp(raw, usize) if flags & 0x200 else raw
        if not (flags & 0x300):
            return decrypt(raw, key) if key is not None else raw
        ns = (usize + self.sector - 1)//self.sector
        tbl = raw[:(ns+1)*4]
        if key is not None: tbl = decrypt(tbl, (key-1) & 0xFFFFFFFF)
        offs = struct.unpack('<%dI' % (ns+1), tbl)
        out = bytearray()
        for s in range(ns):
            chunk = raw[offs[s]:offs[s+1]]
            if key is not None: chunk = decrypt(chunk, (key+s) & 0xFFFFFFFF)
            want = min(self.sector, usize - s*self.sector)
            out += decomp(chunk, want) if len(chunk) < want else chunk[:want]
        return bytes(out)

COMMON = ['(listfile)','(attributes)','war3map.j','scripts\\war3map.j','war3map.lua','war3map.w3i','war3map.wts','war3map.w3t','war3map.w3a','war3map.w3u','war3map.w3b','war3map.w3d','war3map.w3h','war3map.w3q','war3map.wtg','war3map.wct','war3mapSkin.txt','war3mapMisc.txt','war3map.imp','war3mapUnits.doo','Units\\UnitSkin.txt','Units\\ItemFunc.txt','Units\\ItemStrings.txt','Units\\CommonAbilityStrings.txt']

if __name__ == '__main__':
    m = MPQ(sys.argv[1]); out = sys.argv[2]; os.makedirs(out, exist_ok=True)
    names = sys.argv[3:] or COMMON
    lf = None
    try: lf = m.read('(listfile)')
    except Exception as e: print('listfile err', e)
    if lf and not sys.argv[3:]: names = sorted(set(names) | set(x for x in lf.decode('latin1').replace('\r','').split('\n') if x))
    ok = 0
    for n in names:
        try: d = m.read(n)
        except Exception as e: print('ERR', n, e); continue
        if d is None: continue
        p = os.path.join(out, n.replace('\\','/')); os.makedirs(os.path.dirname(p) or out, exist_ok=True)
        open(p,'wb').write(d); ok += 1
    print('blocks', len(m.block), 'extracted', ok, 'listfile', bool(lf))
