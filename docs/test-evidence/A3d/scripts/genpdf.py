"""Build test PDFs for retest A3d."""
import io, sys, zlib, random
import fitz
out = sys.argv[1]

def text_pdf(pages, path, chars=3000):
    doc = fitz.open()
    rnd = random.Random(1)
    words = "court appeal contract breach damages plaintiff defendant section clause witness evidence".split()
    for p in range(pages):
        page = doc.new_page()
        txt = " ".join(rnd.choice(words) for _ in range(chars // 7))
        page.insert_textbox(fitz.Rect(36, 36, 576, 806), txt, fontsize=6)
    doc.save(path, deflate=True)

def image_pdf(pages, size, path, quality=85):
    from PIL import Image
    rnd = random.Random(2)
    img = Image.effect_noise((size, size), 64).convert("RGB")
    buf = io.BytesIO(); img.save(buf, "JPEG", quality=quality); jpg = buf.getvalue()
    doc = fitz.open()
    for p in range(pages):
        page = doc.new_page()
        page.insert_text((72, 72), f"Exhibit page {p+1}: photograph of the site", fontsize=12)
        page.insert_image(fitz.Rect(72, 100, 540, 568), stream=jpg)
    doc.save(path, deflate=True)

def bomb(mb, path):
    # one page whose content stream inflates to `mb` MB of harmless operators
    unit = b"0 0 m 1 1 l S\n"
    raw = unit * (mb * 1024 * 1024 // len(unit))
    comp = zlib.compress(raw, 9)
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R >>",
            b"<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(comp) + comp + b"\nendstream"]
    pdf = bytearray(b"%PDF-1.4\n"); offs = []
    for i, o in enumerate(objs, 1):
        offs.append(len(pdf)); pdf += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    x = len(pdf)
    pdf += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    for o in offs: pdf += b"%010d 00000 n \n" % o
    pdf += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, x)
    open(path, "wb").write(pdf)

text_pdf(1, f"{out}/one-page.pdf", 800)
text_pdf(500, f"{out}/text-500p.pdf")
image_pdf(300, 300, f"{out}/img-300p.pdf")
image_pdf(12, 2400, f"{out}/img-big-12p.pdf", quality=95)
bomb(200, f"{out}/bomb-200mb.pdf")
bomb(140, f"{out}/bomb-140mb.pdf")
