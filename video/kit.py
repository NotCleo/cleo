# Drawing helpers of the demo video: Skia canvas, text, easing, log panel, waveforms, isometric board.
import bisect
import math
import os
import skia

HOME = os.path.expanduser("~")
W, H = 1920, 1080
BG, CARD, LINE = "#151413", "#1F1E1D", "#34322F"
TEXT, SUB, MUTED = "#F1EFE8", "#B4B2A9", "#888780"
ACC, GRN, BLU, VIO, AMB, PNK, RED = "#E08A62", "#4CC38A", "#5AA2EE", "#9A92F0", "#EF9F27", "#ED93B1", "#E4574F"
INTER = os.environ.get("INTER_DIR", HOME + "/.local/share/fonts/inter/")
FONTS = {"r": INTER + "Inter-Regular.otf", "m": INTER + "Inter-Medium.otf", "s": INTER + "Inter-SemiBold.otf", "b": INTER + "Inter-Bold.otf",
         "mono": "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", "monob": "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"}
_tf, _fo = {}, {}


def font(size, w="r"):
    k = (round(size, 2), w)
    if k not in _fo:
        if w not in _tf:
            _tf[w] = skia.Typeface.MakeFromFile(FONTS[w])
            assert _tf[w], FONTS[w]
        f = skia.Font(_tf[w], size)
        f.setSubpixel(True)
        f.setEdging(skia.Font.Edging.kAntiAlias)
        f.setHinting(skia.FontHinting.kNone)
        _fo[k] = f
    return _fo[k]


def tw(s, size, w="r"):
    return font(size, w).measureText(s)


def col(c, a=1.0):
    n = int(c[1:], 16)
    return skia.Color(n >> 16, n >> 8 & 255, n & 255, max(0, min(255, round(255 * a))))


def mix(c, d, t):
    a, b = int(c[1:], 16), int(d[1:], 16)
    return "#%02X%02X%02X" % tuple(round((a >> s & 255) * (1 - t) + (b >> s & 255) * t) for s in (16, 8, 0))


def fill(c, a=1.0, blur=0):
    p = skia.Paint(AntiAlias=True, Color=col(c, a))
    if blur:
        p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    return p


def pen(c, w, a=1.0, blur=0, dash=None):
    p = skia.Paint(AntiAlias=True, Color=col(c, a), Style=skia.Paint.kStroke_Style, StrokeWidth=w, StrokeCap=skia.Paint.kRound_Cap,
                   StrokeJoin=skia.Paint.kRound_Join)
    if blur:
        p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    if dash:
        p.setPathEffect(skia.DashPathEffect.Make(dash, 0))
    return p


# ---- time
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def seg(t, a, b):
    # 0 before a, 1 after b, smooth between
    return ease((t - a) / (b - a)) if b > a else float(t >= b)


def lerp(a, b, k):
    return a + (b - a) * k


def ramp(t, pts):
    # piecewise linear: [(t, value), ...]
    if t <= pts[0][0]:
        return pts[0][1]
    for (a, x), (b, y) in zip(pts, pts[1:]):
        if t <= b:
            return x + (y - x) * (t - a) / (b - a) if b > a else y
    return pts[-1][1]


def inv(v, pts):
    # first time at which ramp() reaches v
    for (a, x), (b, y) in zip(pts, pts[1:]):
        if x <= v <= y and y > x:
            return a + (b - a) * (v - x) / (y - x)
    return pts[0][0] if v < pts[0][1] else pts[-1][0]


# ---- 2D
MIN = 20                                                   # smallest text, in px of the finished frame
SMALL = {}                                                 # what was drawn smaller: text -> px (render.py check)


def text(c, x, y, s, size=24, color=TEXT, w="r", a=1.0, align="l"):
    # y = baseline
    if a <= 0 or not s:
        return 0
    m = c.getTotalMatrix()
    px = size * math.sqrt(abs(m.getScaleX() * m.getScaleY() - m.getSkewX() * m.getSkewY()))
    if px < MIN - 0.05:
        SMALL[s] = min(px, SMALL.get(s, 99))
    n = tw(s, size, w)
    c.drawString(s, x - (n if align == "r" else n / 2 if align == "c" else 0), y, font(size, w), fill(color, a))
    return n


def rr(c, x, y, w, h, r, f=None, s=None, sw=1.5, fa=1.0, sa=1.0, blur=0, dash=None):
    q = skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x, y, w, h), r, r)
    if f:
        c.drawRRect(q, fill(f, fa, blur))
    if s:
        c.drawRRect(q, pen(s, sw, sa, dash=dash))


def halo(c, x, y, s, size=20, color="#FFFFFF", w="s", a=1.0, align="c", edge="#0B0D10"):
    # text over a picture
    if a <= 0:
        return
    x -= tw(s, size, w) * {"l": 0, "c": 0.5, "r": 1}[align]
    c.drawString(s, x, y, font(size, w), pen(edge, 5, 0.85 * a))
    text(c, x, y, s, size, color, w, a)


def line(c, pts, color, w=2, a=1.0, blur=0, dash=None):
    p = skia.Path()
    p.moveTo(*pts[0])
    for q in pts[1:]:
        p.lineTo(*q)
    c.drawPath(p, pen(color, w, a, blur, dash))


def arrow(c, pts, color, w=2.5, a=1.0, both=False):
    line(c, pts, color, w, a)
    for (x0, y0), (x1, y1) in ([(pts[-2], pts[-1])] + ([(pts[1], pts[0])] if both else [])):
        d = math.atan2(y1 - y0, x1 - x0)
        line(c, [(x1 - 11 * math.cos(d + s), y1 - 11 * math.sin(d + s)) if s else (x1, y1) for s in (-0.5, 0, 0.5)], color, w, a)


def along(pts, k):
    # point at fraction k of a polyline
    ls = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
    d = clamp(k) * sum(ls)
    for (a, b), n in zip(zip(pts, pts[1:]), ls):
        if d <= n:
            return tuple(lerp(p, q, d / n if n else 0) for p, q in zip(a, b))
        d -= n
    return pts[-1]


def dot(c, x, y, r, color, a=1.0, glow=0):
    if glow:
        c.drawCircle(x, y, r * 2.2, fill(color, 0.55 * a * glow, r * 1.1))
    c.drawCircle(x, y, r, fill(color, a))


def group(c, a):
    # everything until restore() with one opacity
    c.saveLayerAlpha(None, max(0, min(255, round(255 * a))))


def wrap(s, n, hang=4):
    out = []
    while len(s) > n:
        k = s.rfind(" ", hang + 1, n + 1)
        k = k if k > n * 0.45 else n
        out.append(s[:k])
        s = " " * hang + s[k:].lstrip()
    return out + [s]


# ---- log panel: entries (time, text, colour or [(text, colour)]); a line shows at its time and pushes the others up
def panel(c, x, y, w, h, title, k=1.0, tag=None):
    rr(c, x, y, w, h, 14, CARD, LINE, 1.5, k, k)
    rr(c, x, y, w, 46, 14, "#2A2826", None, fa=k)
    c.drawRect(skia.Rect.MakeXYWH(x, y + 30, w, 16), fill("#2A2826", k))
    line(c, [(x, y + 46), (x + w, y + 46)], LINE, 1.5, k)
    text(c, x + 20, y + 32, title, 22, SUB, "m", k)
    if tag:
        text(c, x + w - 20, y + 31, tag, 20, MUTED, "r", k, "r")


def console(c, x, y, w, h, t, entries, size=20, lh=28, fresh=0.6):
    # colour "rule": not a log line but a heading of ours, set in the text font with a line
    cols = int((w - 40) / tw("0", size, "mono"))
    rows = []
    for e in entries:
        if e[0] > t:
            break
        parts = e[2] if isinstance(e[2], list) else None
        if parts or e[2] == "rule":
            rows.append((e[0], parts or [(e[1], "rule")]))
        else:
            for i, s in enumerate(wrap(e[1], cols, e[3] if len(e) > 3 else 4)):
                rows.append((e[0], [(s, e[2])]))
    full = sum(lh * ease((t - r[0]) / 0.2) for r in rows)
    y0 = y + 14 - max(0, full - (h - 28))
    c.save()
    c.clipRect(skia.Rect.MakeXYWH(x, y, w, h))
    newest = rows[-1][0] if rows else 0
    yy = y0
    for at, parts in rows:
        k = ease((t - at) / 0.2)
        yy += lh * k
        if yy > y - 4:
            if at == newest:
                c.drawRect(skia.Rect.MakeXYWH(x + 2, yy - lh + 7, w - 4, lh), fill(ACC, 0.13 * clamp(1 - (t - at) / fresh)))
            xx = x + 20
            for s, cc in parts:
                if cc == "rule":
                    xx += text(c, xx, yy, s, 20, ACC, "m", clamp(2 * k - 1)) + 14
                    line(c, [(xx, yy - 7), (x + w - 20, yy - 7)], ACC, 1.4, 0.6 * k)
                    continue
                b = cc.startswith("*")
                xx += text(c, xx, yy, s, size, cc.lstrip("*"), "monob" if b else "mono", clamp(2 * k - 1))
    c.restore()


# ---- waveforms
def bit(edges, n):
    out = []
    for t, v in edges:
        b = v >> n & 1
        if not out or out[-1][1] != b:
            out.append((t, b))
    return out


def level(ed, t):
    i = bisect.bisect_right(ed, (t, 2)) - 1
    return ed[i][1] if i >= 0 else ed[0][1]


def wave(c, x, y, w, h, ed, t0, t1, color, now=None, sw=2.5, a=1.0):
    # digital trace of [t0, t1] in the box, drawn up to `now`
    end = t1 if now is None else min(t1, now)
    if end <= t0:
        return
    X = lambda t: x + (t - t0) / (t1 - t0) * w
    Y = lambda v: y + (0 if v else h)
    p = skia.Path()
    v = level(ed, t0)
    p.moveTo(X(t0), Y(v))
    for t, n in ed[bisect.bisect_right(ed, (t0, 2)):]:
        if t > end:
            break
        p.lineTo(X(t), Y(v))
        p.lineTo(X(t), Y(n))
        v = n
    p.lineTo(X(end), Y(v))
    c.drawPath(p, pen(color, sw + 5, 0.16 * a, 3))
    c.drawPath(p, pen(color, sw, a))


def uart(ed, bt, t0=0, t1=1 << 60, esc=False):
    # 8N1 bytes of a line: (start, end, value)
    out, free = [], t0
    for t, v in ed:
        if t < free or t > t1 or v:
            continue
        b = sum(level(ed, t + bt * (k + 1.5)) << k for k in range(8))
        if level(ed, t + bt * 9.5):
            out.append((t, t + 10 * bt, b))
            free = t + 9.6 * bt
    return out


def chips(c, x, y, w, h, items, t0, t1, color, now=None, size=20):
    # decoded bytes as boxes over their time span: (start, end, label)
    for a, b, s in items:
        if b < t0 or a > t1 or now is not None and a > now:
            continue
        xa, xb = x + max(0, (a - t0) / (t1 - t0)) * w, x + min(1, (min(b, now or b) - t0) / (t1 - t0)) * w
        if xb - xa < 2:
            continue
        rr(c, xa + 1, y, xb - xa - 2, h, 5, color, color, 1.3, 0.2, 0.9)
        if xb - xa > tw(s, size, "mono") + 6:
            text(c, (xa + xb) / 2, y + h / 2 + size * 0.36, s, size, TEXT, "mono", align="c")


# ---- board, the drawing of the wiring guides (JS-PE diagrams/gen/wiring.py) with a free camera; units: mm
class Cam:
    def __init__(self, target, scale, yaw=45.0, pitch=35.264, at=(W / 2, H / 2)):
        self.p, self.s, self.at = target, scale, at
        a, b = math.radians(yaw), math.radians(pitch)
        self.ca, self.sa, self.cb, self.sb = math.cos(a), math.sin(a), math.cos(b), math.sin(b)

    def __call__(self, x, y, z=0.0):
        x, y, z = x - self.p[0], y - self.p[1], z - self.p[2]
        return (self.at[0] + (x * self.ca - y * self.sa) * self.s,
                self.at[1] + ((x * self.sa + y * self.ca) * self.sb - z * self.cb) * self.s)

    @staticmethod
    def between(a, b, k):
        # a, b: dicts of the arguments; scale on a log curve so that a zoom looks even
        m = lambda u, v: tuple(lerp(p, q, k) for p, q in zip(u, v))
        return Cam(m(a["target"], b["target"]), math.exp(lerp(math.log(a["scale"]), math.log(b["scale"]), k)),
                   lerp(a.get("yaw", 45), b.get("yaw", 45), k), lerp(a.get("pitch", 35.264), b.get("pitch", 35.264), k),
                   m(a.get("at", (W / 2, H / 2)), b.get("at", (W / 2, H / 2))))


class Scene3:
    def __init__(self, c, cam):
        self.c, self.cam = c, cam

    def poly(self, pts, f, a=1.0, s=None, sw=1.0, sa=1.0):
        p = skia.Path()
        q = [self.cam(*x) for x in pts]
        p.moveTo(*q[0])
        for u in q[1:]:
            p.lineTo(*u)
        p.close()
        if f:
            self.c.drawPath(p, fill(f, a))
        if s:
            self.c.drawPath(p, pen(s, sw, sa * a))

    def box(self, x, y, z, dx, dy, dz, top, front, side, edge=None, a=1.0, sw=1.0):
        X, Y, Z = x + dx, y + dy, z + dz
        self.poly([(x, Y, z), (X, Y, z), (X, Y, Z), (x, Y, Z)], front, a, edge, sw)
        self.poly([(X, y, z), (X, Y, z), (X, Y, Z), (X, y, Z)], side, a, edge, sw)
        self.poly([(x, y, Z), (X, y, Z), (X, Y, Z), (x, Y, Z)], top, a, edge, sw)

    def mm(self):
        # px of 1 mm on a horizontal plane (geometric mean of both directions)
        return self.cam.s * math.sqrt(self.cam.sb)

    def plane(self, x, y, z):
        # canvas matrix whose unit is 1 mm on the plane z, origin (x, y)
        o, i, j = self.cam(x, y, z), self.cam(x + 1, y, z), self.cam(x, y + 1, z)
        m = skia.Matrix()
        m.setAll(i[0] - o[0], j[0] - o[0], o[0], i[1] - o[1], j[1] - o[1], o[1], 0, 0, 1)
        return m

    def label(self, x, y, z, s, size, color, w="s", a=1.0, fit=99, high=99, flat=False):
        # text lying on the plane, size in mm, centred; enlarged to MIN px. Wider than fit or taller than high (mm): upright (flat) or left out
        c = self.c
        size = max(size, 1.005 * MIN / self.mm())
        if tw(s, 100, w) * size / 100 > fit or size > high:
            if flat:
                q = self.cam(x, y, z)
                halo(c, q[0], q[1] + 7, s, MIN, color, w, a)
            return
        c.save()
        c.concat(self.plane(x, y, z))
        c.scale(size / 100, size / 100)
        text(c, 0, 36, s, 100, color, w, a, "c")
        c.restore()

    def image(self, img, src, x, y, z, dx, dy, a=1.0):
        c = self.c
        c.save()
        c.concat(self.plane(x, y, z))
        c.drawImageRect(img, skia.Rect.MakeXYWH(*src), skia.Rect.MakeXYWH(0, 0, dx, dy), skia.SamplingOptions(skia.CubicResampler.Mitchell()),
                        skia.Paint(AntiAlias=True, Alphaf=clamp(a)))
        c.restore()

    def path(self, pts, color, w, a=1.0, blur=0, dash=None):
        line(self.c, [self.cam(*p) for p in pts], color, w, a, blur, dash)
