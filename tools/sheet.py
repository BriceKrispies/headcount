"""Contact sheet: python tools/sheet.py out.jpg columns width picture..."""
import sys
from PIL import Image, ImageDraw
out, cols, w, files = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4:]
ims = [Image.open(f).convert("RGB") for f in files]
h = max(round(i.height * w / i.width) for i in ims)
s = Image.new("RGB", (cols * w, -(-len(ims) // cols) * h))
for k, (i, f) in enumerate(zip(ims, files)):
    i = i.resize((w, round(i.height * w / i.width)), Image.LANCZOS)
    s.paste(i, (k % cols * w, k // cols * h))
    ImageDraw.Draw(s).text((k % cols * w + 6, k // cols * h + 4), f.replace("\\", "/").split("/")[-1], fill=(255, 200, 90))
s.save(out, quality=90)
