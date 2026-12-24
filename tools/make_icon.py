"""Draw the program's icon, the yellow case with its tag, into assets_src/icon/: python tools/make_icon.py"""
import os
from PIL import Image, ImageDraw
S = 1024
im = Image.new("RGBA", (S, S)); d = ImageDraw.Draw(im)
d.rounded_rectangle((16, 16, S - 16, S - 16), 190, fill=(20, 22, 24, 255), outline=(62, 60, 55, 255), width=14)
d.rounded_rectangle((372, 222, 652, 420), 74, outline=(112, 62, 34, 255), width=54)                 # handle
d.rounded_rectangle((128, 340, 896, 818), 64, fill=(226, 158, 20, 255))                            # body
d.rounded_rectangle((128, 700, 896, 818), 64, fill=(186, 122, 12, 255)); d.rectangle((128, 660, 896, 740), fill=(226, 158, 20, 255))
d.rectangle((128, 556, 896, 582), fill=(122, 78, 10, 255))                                         # seam
for x in (128, 896):
    for y in (340, 818):
        a, b = (x, x + 116) if x < 500 else (x - 116, x); c, e = (y, y + 116) if y < 500 else (y - 116, y)
        d.rounded_rectangle((a, c, b, e), 50, fill=(70, 66, 60, 255))
for x in (330, 694): d.rounded_rectangle((x - 40, 526, x + 40, 622), 14, fill=(196, 188, 172, 255))  # latches
t = Image.new("RGBA", (S, S)); q = ImageDraw.Draw(t)
q.line((600, 400, 600, 520), fill=(230, 224, 208, 255), width=16)
q.polygon([(530, 560), (600, 500), (670, 560), (670, 790), (530, 790)], fill=(240, 233, 215, 255)); q.ellipse((582, 546, 618, 582), fill=(60, 56, 50, 255))
q.rectangle((556, 640, 644, 664), fill=(168, 34, 26, 255)); q.rectangle((556, 692, 644, 708), fill=(90, 84, 76, 255)); q.rectangle((556, 732, 620, 748), fill=(90, 84, 76, 255))
im.alpha_composite(t.rotate(-14, center=(600, 420), resample=Image.BICUBIC))
os.makedirs("assets_src/icon", exist_ok=True)
im.resize((256, 256), Image.LANCZOS).save("assets_src/icon/icon.png")
im.save("assets_src/icon/icon.ico", sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])
