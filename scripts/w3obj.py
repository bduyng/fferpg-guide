"""Parse WC3 object modification files (w3t/w3u/w3a...). parse(path, levels) -> {id: {'base':..,'mods':{field:value}}}"""
import struct
def parse(path, levels=False):
    d = open(path,'rb').read(); p = 0
    def i32():
        nonlocal p; v = struct.unpack_from('<i', d, p)[0]; p += 4; return v
    def raw4():
        nonlocal p; v = d[p:p+4].decode('latin1'); p += 4; return v
    def cstr():
        nonlocal p; e = d.index(b'\0', p); v = d[p:e].decode('utf8','replace'); p = e+1; return v
    ver = i32(); out = {}
    for _table in range(2):
        n = i32()
        for _ in range(n):
            orig, new = raw4(), raw4()
            oid = new if new != '\0\0\0\0' else orig
            sets = i32() if ver >= 3 else 1
            obj = out.setdefault(oid, {'base': orig, 'mods': {}})
            for _s in range(sets):
                if ver >= 3: i32()
                for _m in range(i32()):
                    f = raw4(); t = i32()
                    lvl = None
                    if levels: lvl = i32(); i32()
                    v = i32() if t == 0 else (struct.unpack_from('<f', d, p)[0] if t in (1,2) else None)
                    if t in (1,2): p += 4
                    if t == 3: v = cstr()
                    i32()  # end
                    key = f if not lvl else f'{f}{lvl}'
                    obj['mods'][key] = v
    return out
