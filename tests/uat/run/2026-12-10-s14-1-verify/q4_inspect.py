"""Host-side Q4 read: list BRep members and infer the deflate level of each zip (no FreeCAD)."""
import sys, zipfile, zlib
def raw(data, level):
    c = zlib.compressobj(level, zlib.DEFLATED, -15)
    return len(c.compress(data) + c.flush())
for path in sys.argv[1:]:
    with zipfile.ZipFile(path) as z:
        infos = z.infolist()
        shapes = [i.filename for i in infos if i.filename.endswith((".brp", ".bin"))]
        big = max((i for i in infos if i.compress_type == zipfile.ZIP_DEFLATED), key=lambda i: i.file_size)
        data = z.read(big.filename)
        levels = [lv for lv in range(1, 10) if raw(data, lv) == big.compress_size]
        print(path.split("/")[-1], "| shapes:", shapes, "| flag bits:", sorted({(i.flag_bits >> 1) & 3 for i in infos}),
              "| probe", big.filename, big.file_size, "->", big.compress_size, "| matching zlib levels:", levels,
              "| thumbnail:", any("Thumbnail" in i.filename for i in infos))
