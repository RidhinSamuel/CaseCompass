"""R4: hostile PDFs with a chosen cost per page, to break the projected-finish rule (T-R3-6).
  python genseg.py out.pdf SEGMENTS [announced_count_override]
SEGMENTS is a comma list of COUNTxMB: that many pages whose (shared) content stream inflates to MB megabytes of
text operators (about 35 ms per 0.5 MB with PyMuPDF), e.g.  3x0.001,9x25  = 3 cheap pages, then 9 pages of about 1.8 s.
The optional third argument writes that number as /Count of the page tree (a lie: MuPDF then reads only that many
pages, or fails)."""
import sys, zlib
out, spec = sys.argv[1], sys.argv[2]
lie = int(sys.argv[3]) if len(sys.argv) > 3 else None
op = b"BT /F1 12 Tf 72 712 Td (A) Tj ET\n"
segs = [(int(a), float(b)) for a, b in (s.split("x") for s in spec.split(","))]
streams = {}
for _, mb in segs:
    if mb not in streams:
        streams[mb] = zlib.compress(op * max(1, int(mb * 1024 * 1024 // len(op))), 9)
mbs = list(streams)
pages = sum(c for c, _ in segs)
objs = [b"<< /Type /Catalog /Pages 2 0 R >>", None, b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
for mb in mbs:
    c = streams[mb]
    objs.append(b"<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(c) + c + b"\nendstream")
first_page = 4 + len(mbs)
kids = []
for c_n, mb in segs:
    sid = 4 + mbs.index(mb)
    for _ in range(c_n):
        kids.append(first_page + len(kids))
        objs.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents %d 0 R /Resources << /Font << /F1 3 0 R >> >> >>" % sid)
objs[1] = b"<< /Type /Pages /Kids [" + b" ".join(b"%d 0 R" % k for k in kids) + b"] /Count %d >>" % (lie if lie is not None else pages)
body = bytearray(b"%PDF-1.4\n"); offs = []
for i, o in enumerate(objs, 1):
    offs.append(len(body)); body += b"%d 0 obj\n" % i + o + b"\nendobj\n"
x = len(body)
body += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1) + b"".join(b"%010d 00000 n \n" % o for o in offs)
body += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, x)
open(out, "wb").write(bytes(body)); print(out, len(body), "bytes", pages, "pages")
