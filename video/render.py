# Renders the demo video from scenes.py. Needs skia-python and the Inter and DejaVu Sans Mono fonts.
#   python render.py stills [out dir]      one picture per scene, at the time given in scenes.py
#   python render.py still <scene> <seconds> <out.png>
#   python render.py video [out dir]       cleo_demo.mp4, cleo_demo_teaser.mp4, cleo_demo_poster.jpg; every frame is checked as below. Needs ffmpeg
#   python render.py check                 every scene at 5 frames a second: no text below kit.MIN px
import os
import subprocess
import sys
import tempfile
import time
from multiprocessing import Pool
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


FPS, WORKERS, FADE = 30, 6, 8       # one ffmpeg per worker: 12 processes
POSTER = (1, 5.0)
FULL = [(n, 0, v[1]) for n, v in SCENES.items()]
TEASER = [(1, 3.0, 5.0), (2, 5.0, 8.0), (3, 11.0, 15.0), (4, 12.8, 15.8), (6, 10.0, 13.0), (7, 8.6, 11.6), (9, 2.0, 4.0)]
BT709 = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]


def frames(cut):
    # (scene, frame of the scene, darkness): a short dip to the background at every change of scene
    out = []
    for k, (n, a, b) in enumerate(cut):
        m = round((b - a) * FPS)
        for i in range(m):
            near = min(i + 1 if k else FADE, m - i if k < len(cut) - 1 else FADE)
            out.append((n, round(a * FPS) + i, 1 - min(near, FADE) / FADE))
    return out


def segment(job):
    # draws its frames into a lossless piece; returns the texts that were too small
    part, out = job
    kit.SMALL.clear()
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "-",
                          "-vf", "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p", *BT709,
                          "-c:v", "libx264", "-qp", "0", "-preset", "ultrafast", "-threads", "1", out], stdin=subprocess.PIPE)
    for n, i, dark in part:
        s = skia.Surface.MakeRaster(skia.ImageInfo.Make(W, H, skia.kBGRA_8888_ColorType, skia.kPremul_AlphaType))
        c = s.getCanvas()
        c.drawImage(frame(n, i / FPS), 0, 0)
        if dark:
            c.drawColor(col(BG, dark))
        p.stdin.write(s.makeImageSnapshot().tobytes())
    p.stdin.close()
    assert p.wait() == 0
    return dict(kit.SMALL)


def encode(cut, out, crf):
    fr = frames(cut)
    size = -(-len(fr) // (WORKERS * 4))
    with tempfile.TemporaryDirectory() as tmp, Pool(WORKERS) as pool:
        jobs = [(fr[i:i + size], "%s/%03d.mkv" % (tmp, i // size)) for i in range(0, len(fr), size)]
        small = {k: v for d in pool.map(segment, jobs, 1) for k, v in d.items()}
        open(tmp + "/list", "w").writelines("file '%s'\n" % f for _, f in jobs)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", tmp + "/list", "-c:v", "libx264", "-preset", "slow", "-crf", str(crf),
                        "-tune", "animation", "-profile:v", "high", "-pix_fmt", "yuv420p", "-g", str(FPS * 2), "-threads", "12", *BT709,
                        "-movflags", "+faststart", "-an", out], check=True)
    print("%s: %d frames, %.1f MB, text below %d px: %s" % (os.path.basename(out), len(fr), os.path.getsize(out) / 1e6, kit.MIN, small or "none"))
    return small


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
    elif a[0] == "video":
        out = a[1] if len(a) > 1 else os.path.dirname(os.path.abspath(__file__))
        bad = encode(FULL, out + "/cleo_demo.mp4", 22)
        bad.update(encode(TEASER, out + "/cleo_demo_teaser.mp4", 23))
        frame(*POSTER).save(out + "/cleo_demo_poster.jpg", skia.kJPEG, 88)
        sys.exit(bool(bad))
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
