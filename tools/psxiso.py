import os
import struct
import sys

SECTOR = 2352


def read_sector(f, lba):
    f.seek(lba * SECTOR)
    return f.read(SECTOR)


def read_data(f, lba, size):
    out = bytearray()
    while len(out) < size:
        out += read_sector(f, lba)[24:24 + 2048]
        lba += 1
    return bytes(out[:size])


def walk(f, lba, size, path, entries):
    data = read_data(f, lba, size)
    pos = 0
    while pos < len(data):
        n = data[pos]
        if n == 0:
            pos = (pos // 2048 + 1) * 2048
            continue
        rec = data[pos:pos + n]
        elba = struct.unpack_from('<I', rec, 2)[0]
        esize = struct.unpack_from('<I', rec, 10)[0]
        flags = rec[25]
        nlen = rec[32]
        name = rec[33:33 + nlen]
        pos += n
        if name in (b'\x00', b'\x01'):
            continue
        name = name.decode('ascii', 'replace').split(';')[0]
        full = path + '/' + name
        if flags & 2:
            walk(f, elba, esize, full, entries)
        else:
            entries.append((full, elba, esize))


def main():
    binpath, cmd = sys.argv[1], sys.argv[2]
    with open(binpath, 'rb') as f:
        pvd = read_sector(f, 16)[24:24 + 2048]
        root = pvd[156:156 + 34]
        entries = []
        walk(f, struct.unpack_from('<I', root, 2)[0], struct.unpack_from('<I', root, 10)[0], '', entries)
        if cmd == 'list':
            for name, lba, size in entries:
                print(f'{size:>11} {lba:>7} {name}')
        elif cmd == 'extract':
            outdir = sys.argv[3]
            wanted = [w.lower() for w in sys.argv[4:]]
            for name, lba, size in entries:
                base = name.rsplit('/', 1)[-1]
                if wanted and not any(base.lower().endswith(w) for w in wanted):
                    continue
                dst = os.path.join(outdir, base.lower())
                with open(dst, 'wb') as o:
                    o.write(read_data(f, lba, size))
                print('extracted', dst)


main()
