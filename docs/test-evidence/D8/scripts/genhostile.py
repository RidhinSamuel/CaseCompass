"""Build the hostile slow-to-parse PDF (one page whose Flate content stream inflates to 200 MB of
text operators, the recipe of `backend/tests/unit/test_a3_tester.py::_bomb_pdf`) and a one-page PDF."""
import sys, zlib

out = sys.argv[1]


def pdf(objs):
    body = bytearray(b"%PDF-1.4\n")
    offs = []
    for i, o in enumerate(objs, 1):
        offs.append(len(body))
        body += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    x = len(body)
    body += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    for o in offs:
        body += b"%010d 00000 n \n" % o
    body += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, x)
    return bytes(body)


PAGE = b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 3 0 R /Resources << /Font << /F1 5 0 R >> >> >>"
FONT = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"


def make(raw):
    comp = zlib.compress(raw, 9)
    return pdf([
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [4 0 R] /Count 1 >>",
        b"<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(comp) + comp + b"\nendstream",
        PAGE, FONT,
    ])


op = b"BT /F1 12 Tf 72 712 Td (A) Tj ET\n"
open(f"{out}/hostile.pdf", "wb").write(make(op * (200 * 1024 * 1024 // len(op))))
open(f"{out}/one-page.pdf", "wb").write(make(b"BT /F1 12 Tf 72 712 Td (A short pleading paragraph for the test.) Tj ET\n"))
