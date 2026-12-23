"""R4: time each page of a PDF in the same way the reader child does. python timepages.py file.pdf  (run from backend/)"""
import sys, time, fitz
d = open(sys.argv[1], "rb").read(); t0 = time.monotonic()
doc = fitz.open(stream=d, filetype="pdf"); print("page_count", doc.page_count, "open %.3f" % (time.monotonic() - t0))
last = time.monotonic(); gaps = []
for n, p in enumerate(doc, 1):
    p.get_text("text", sort=True); now = time.monotonic(); gaps.append(now - last); last = now
print("pages read", len(gaps), "total %.2f s" % (time.monotonic() - t0), "per page:", " ".join("%.2f" % g for g in gaps[:14]), "..." if len(gaps) > 14 else "")
