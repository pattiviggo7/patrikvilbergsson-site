"""Compresses what images.js drew and puts it in place: python3 projects/site/images.py /tmp/site-images"""
import glob, os, sys
from PIL import Image

src = sys.argv[1]
root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for f in glob.glob(os.path.join(src, "*.png")):
    name, im = os.path.basename(f), Image.open(f)
    if name.startswith("thumb-"):
        im.convert("RGB").save(os.path.join(root, "img/thumbs", name[6:-4] + ".webp"), quality=88)
    elif name.startswith("feature-"):
        im.convert("RGB").save(os.path.join(root, "img/photos", name[8:-4] + ".webp"), quality=90)
    elif name.startswith("social-") and name != "social-card.png":
        im.convert("RGB").quantize(256).save(os.path.join(root, "img/social", name[7:]), optimize=True)
    elif name == "favicon-48.png":
        im.save(os.path.join(root, "favicon.ico"), sizes=[(48, 48), (32, 32), (16, 16)])
    else:
        im.convert("RGB").quantize(256).save(os.path.join(root, "img" if name == "social-card.png" else "", name), optimize=True)
