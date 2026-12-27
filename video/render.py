# Renders the demo video from scenes.py. Needs skia-python and the Inter and DejaVu Sans Mono fonts.
#   python render.py stills [out dir]      one picture per scene, at the time given in scenes.py
#   python render.py still <scene> <seconds> <out.png>
import os
import sys
import time
import skia
from kit import BG, H, W, col
from scenes import SCENES


def frame(n, t):
    s = skia.Surface(W, H)
    c = s.getCanvas()
    c.clear(col(BG))
    SCENES[n][0](c, t)
    assert c.getSaveCount() == 1, "unbalanced save in scene %s" % n
    return s.makeImageSnapshot()


def main(a):
    if a[0] == "still":
        frame(int(a[1]), float(a[2])).save(a[3], skia.kPNG)
    elif a[0] == "stills":
        out = a[1] if len(a) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "stills")
        os.makedirs(out, exist_ok=True)
        for n, (_, _, t) in SCENES.items():
            t0 = time.time()
            frame(n, t).save(os.path.join(out, "scene%d.png" % n), skia.kPNG)
            print("scene %d at %.1f s: %.2f s" % (n, t, time.time() - t0))


if __name__ == "__main__":
    main(sys.argv[1:])
