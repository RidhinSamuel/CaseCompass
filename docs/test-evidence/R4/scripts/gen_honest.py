"""R4: honest 100-page text PDF (60 lines x 90 chars per page, one Flate content stream per page). python gen_honest.py out.pdf [pages]"""
import sys, zlib, random
out = sys.argv[1]; pages = int(sys.argv[2]) if len(sys.argv) > 2 else 100
rnd = random.Random(4)
words = "the court held that interest payable lease appeal roof tenant landlord notice damages section clause judgment order petition respondent".split()
def page_stream():
    lines = []
    for i in range(60):
        t = " ".join(rnd.choice(words) for _ in range(14))[:90]
        lines.append(b"BT /F1 9 Tf 40 %d Td (%s) Tj ET" % (760 - i * 12, t.encode()))
    return zlib.compress(b"\n".join(lines))
objs = [b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [" + b" ".join(b"%d 0 R" % (4 + 2 * i) for i in range(pages)) + b"] /Count %d >>" % pages,
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
for i in range(pages):
    n = 4 + 2 * i
    objs.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents %d 0 R /Resources << /Font << /F1 3 0 R >> >> >>" % (n + 1))
    c = page_stream()
    objs.append(b"<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(c) + c + b"\nendstream")
body = bytearray(b"%PDF-1.4\n"); offs = []
for i, o in enumerate(objs, 1):
    offs.append(len(body)); body += b"%d 0 obj\n" % i + o + b"\nendobj\n"
x = len(body)
body += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1) + b"".join(b"%010d 00000 n \n" % o for o in offs)
body += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, x)
open(out, "wb").write(bytes(body)); print(out, len(body), "bytes")
