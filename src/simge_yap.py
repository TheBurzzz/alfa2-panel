"""Program simgelerini çizer"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageDraw
import balik_botu_nobeti as B

def simge(boy, alarm):
    k = 8 if boy < 64 else 4; n = boy * k
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0)); c = ImageDraw.Draw(im)
    m = Image.new("L", (n, n), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, n - 1, n - 1), n * .22, fill=255)
    z = Image.new("RGBA", (n, n), "#24405C"); d = ImageDraw.Draw(z)
    su = n * .62
    dalga = lambda g, b, f, y: [(x, y + g * np.sin((x / n * b + f) * 2 * np.pi)) for x in range(0, n + 1, max(1, n // 128))]
    s = B.samandira(200, "yatik" if alarm else "dik", 4.5 if boy > 48 else 7.5)
    h = n * (1.16 if not alarm else .60); o = h / s.height
    s = s.resize((round(s.width * o), round(s.height * o)), Image.LANCZOS)
    d.polygon(dalga(n * .02, 1.6, .15, su - n * .04) + [(n, n), (0, n)], fill="#2F7F86")
    z.alpha_composite(s, (round((n - s.width) / 2), round(n * .07) if not alarm else round(su - s.height * .66)))
    o_ = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    ImageDraw.Draw(o_).polygon(dalga(n * .025, 1.3, .55, su + n * .06) + [(n, n), (0, n)], fill=(19, 78, 92, 215))
    z.alpha_composite(o_)
    im.paste(z, (0, 0), m)
    return im.resize((boy, boy), Image.LANCZOS)

for ad, al in (("simge", False), ("simge_alarm", True)):
    boylar = [16, 20, 24, 32, 40, 48, 64, 128, 256]
    r = [simge(b, al) for b in boylar]
    r[-1].save(os.path.join(os.path.dirname(os.path.abspath(__file__)), "veri", ad + ".ico"), sizes=[(b, b) for b in boylar], append_images=r[:-1])
t = Image.new("RGB", (900, 280), "#3a3a3a"); x = 10
for al in (False, True):
    for b in (256, 64, 32, 24, 16):
        i = simge(b, al); t.paste(i, (x, 12), i); x += b + 12
t.save("/tmp/simge.png")
