"""R3: hostile file made of MANY cheap pages: `pages` pages all pointing to one Flate content stream that
inflates to `mb` MB of operators. Every page finishes quickly, so the reader child reports progress (P line)
per page while the whole read takes many seconds."""
import sys, zlib
out, pages, mb, kind = sys.argv[1], int(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
ops = {"text": b"BT /F1 12 Tf 72 712 Td (A) Tj ET\n", "draw": b"0 0 m 100 100 l S\n", "qq": b"q Q\n"}[kind]
raw = ops * int(mb * 1024 * 1024 // len(ops))
comp = zlib.compress(raw, 9)
objs = [b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [" + b" ".join(b"%d 0 R" % (5 + i) for i in range(pages)) + b"] /Count %d >>" % pages,
        b"<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(comp) + comp + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
objs += [b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 3 0 R /Resources << /Font << /F1 4 0 R >> >> >>"] * pages
body = bytearray(b"%PDF-1.4\n"); offs = []
for i, o in enumerate(objs, 1):
    offs.append(len(body)); body += b"%d 0 obj\n" % i + o + b"\nendobj\n"
x = len(body)
body += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1) + b"".join(b"%010d 00000 n \n" % o for o in offs)
body += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, x)
open(out, "wb").write(bytes(body)); print(out, len(body), "bytes")
