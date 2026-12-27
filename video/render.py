# Renders the demo video from scenes.py. Needs skia-python and the Inter and DejaVu Sans Mono fonts.
#   python render.py stills [out dir]      one picture per scene, at the time given in scenes.py
#   python render.py still <scene> <seconds> <out.png>
#   python render.py check                 every scene at 5 frames a second: no text below kit.MIN px
import os
import sys
import time
import skia
import kit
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
        for n, t, name in [(n, v[2], "") for n, v in SCENES.items()] + [(8, 10.4, "_edit")]:
            t0 = time.time()
            frame(n, t).save(os.path.join(out, "scene%d%s.png" % (n, name)), skia.kPNG)
            print("scene %d at %.1f s: %.2f s" % (n, t, time.time() - t0))
    elif a[0] == "check":
        bad = 0
        for n, (_, d, _) in SCENES.items():
            kit.SMALL.clear()
            for i in range(5 * d + 1):
                frame(n, i / 5)
            bad += len(kit.SMALL)
            print("scene %d, %d s: %s" % (n, d, "ok" if not kit.SMALL else "; ".join("%.1f px %r" % (v, k) for k, v in sorted(kit.SMALL.items(), key=lambda x: x[1]))))
        print("%d scenes, %d s" % (len(SCENES), sum(v[1] for v in SCENES.values())))
        sys.exit(bad > 0)


if __name__ == "__main__":
    main(sys.argv[1:])
