# The scenes of the demo video. Each is a function of the canvas and the seconds since its start; all text in the log panels and
# all waveforms come from data/*.json (capture.py).
import json
import math
import os
import re
import skia
from kit import *

HERE = os.path.dirname(os.path.abspath(__file__))
D = {n: json.load(open(os.path.join(HERE, "data", n + ".json"))) for n in ("asm", "board", "i2c", "reload", "proto")}
MAP = skia.Image.open(os.path.join(HERE, "data", "layout_plain.png"))   # the layout map without its small labels
MS = MAP.width() / 1800                                    # the die in the layout map (JS-PE scripts/layout_map.py)
DIE = (36 * MS, 93 * MS, 1728 * MS, 710 * MS)
C_RX, C_TX, C_RDY, C_TXD, C_RXD = BLU, GRN, AMB, VIO, PNK   # host link in, out, ready; the UART under test
PX, PY, PW, PH = 1116, 104, 764, 836                       # log panel
CAP_Y = 968


CLK_ = D["board"]["clk"] / 1e6


# ---- common parts
def chrome(c, n, title, t, tag="recorded in simulation, no hardware yet"):
    k = seg(t, 0, 0.5)
    text(c, 40, 66, str(n), 30, ACC, "b", k)
    text(c, 40 + tw(str(n), 30, "b") + 16, 66, title, 30, TEXT, "s", k)
    text(c, W - 40, 64, tag, 21, MUTED, "r", k, "r")


def captions(c, t, items):
    # (from, to, text): one line, or two joined by \n
    for a, b, s in items:
        k = seg(t, a, a + 0.35) * (1 - seg(t, b - 0.3, b))
        if k <= 0:
            continue
        ls = s.split("\n")
        rr(c, 40, CAP_Y, W - 80, 84, 10, CARD, None, fa=0.95 * k)
        rr(c, 40, CAP_Y, 6, 84, 3, ACC, fa=k)
        for i, x in enumerate(ls):
            text(c, 72, CAP_Y + (52 if len(ls) == 1 else 36 + 32 * i), x, 29 if len(ls) == 1 else 25, TEXT, "m", k)


def callout(c, p, q, title, sub, color, k, w=None, right=False):
    # anchor p on the part, box at q
    if k <= 0:
        return
    w = w or max(tw(title, 23, "s"), max(tw(s, 20) for s in sub) if sub else 0) + 34
    h = 44 + 27 * len(sub)
    x, y = q
    e = (x + w if right else x, y + 22)
    m = (lerp(p[0], e[0], ease(k)), lerp(p[1], e[1], ease(k)))
    line(c, [p, m], color, 2, k)
    dot(c, *p, 5, color, k)
    rr(c, x, y, w, h, 8, "#262422", color, 1.4, 0.96 * k, k)
    text(c, x + 16, y + 30, title, 23, TEXT, "s", k)
    for i, s in enumerate(sub):
        text(c, x + 16, y + 58 + 27 * i, s, 20, SUB, "r", k)


def clock(c, T, clk=CLK_, dy=0):
    c.save()
    c.translate(0, dy)
    rr(c, 836, PY + 14, 228, 40, 8, "#201F1E", LINE, 1.3, 0.94)
    text(c, 1048, PY + 41, "t = %.1f us" % (T / clk), 20, TEXT, "mono", 1, "r")
    c.restore()


def card(c, x, y, w, h, k=1.0, title=None, tag=None):
    rr(c, x, y, w, h, 14, "#1A1918", LINE, 1.5, k, k)
    if title:
        text(c, x + 20, y + 34, title, 22, SUB, "m", k)
    if tag:
        text(c, x + w - 20, y + 34, tag, 20, MUTED, "r", k, "r")


# ---- the board
ZC = 6.9                                                   # top of the breakout board


def board(s, open_=0.0, power=1.0, lid=0.0, ghost=0.25, die=True, used=(), a=1.0, pulses=(), uart0=(), plug=1.0, flash=0.0, labels=1.0):
    # open_: parts lifted apart; lid: package top away; pulses / uart0: (fraction, colour, trace) running on the copper
    c, o = s.c, ease(open_)
    dim = lambda col_: mix("#0B0A0A", col_, 0.45 + 0.55 * power)
    B = lambda x, y, z, dx, dy, dz, t, f, d, e=None, sw=1.0, al=1.0: s.box(x, y, z, dx, dy, dz, dim(t), dim(f), dim(d), e and dim(e), al * a, sw)
    z1, z2, z3 = 24 * o, 40 * o, 40 * o + 17 * ease(lid) * (0.35 + 0.65 * o)
    sh = [s.cam(x, y, -7) for x, y in ((3, 3), (90, 3), (90, 90), (3, 90))]
    p = skia.Path()
    p.addPoly([skia.Point(*q) for q in sh], True)
    c.drawPath(p, fill("#000000", 0.45 * a, 16))
    B(0, 0, 0, 85, 85, 1.6, "#1F4E46", "#173B35", "#12302B", "#0D2B26")
    # copper seen through the solder mask while the board is open
    if o > 0:
        for i in range(7):
            s.path([(6 + 4 * i, 77, 1.6), (6 + 4 * i, 64 - 2 * i, 1.6), (20 + 2.2 * i, 50 - 1.2 * i, 1.6), (20 + 2.2 * i, 40, 1.6)], "#3F8F7F", 1.3, 0.5 * o * a)
            s.path([(50 + 2.4 * i, 77, 1.6), (50 + 2.4 * i, 71, 1.6), (56 + 1.2 * i, 60 - i, 1.6), (56 + 1.2 * i, 40, 1.6)], "#3F8F7F", 1.3, 0.35 * o * a)
        s.poly([(18, 13, 1.65), (64, 13, 1.65), (64, 39, 1.65), (18, 39, 1.65)], "#0F2E2A", 0.6 * o * a, "#3F8F7F", 1.2)
    tr = {n: [u for u in q if u[2] < ZC] if o > 0 else q for n, q in TRACES.items()}
    for k, cc in (("rx", C_RX), ("tx", C_TX), ("rdy", C_RDY)):
        s.path(tr[k], dim(cc), 2.6, (0.35 + 0.65 * max(o, bool(pulses))) * a)
    if uart0:
        s.path(tr["txd"], dim(C_TXD), 2.6, a)
        s.path(tr["rxd"], dim(C_RXD), 2.6, a)
    B(6, 21, 1.6, 6, 16, 4, "#C6403A", "#8E2B26", "#7A2420")
    B(71, -1.5, 1.6, 9, 8, 3.2, "#C9C9C4", "#9A9A94", "#83837D")
    if plug < 1 or power > 0:                              # USB cable, away from the board while plug < 1
        d = -26 * (1 - ease(plug))
        B(72, -14 + d, 1.9, 7, 13, 2.6, "#3B3A38", "#2A2927", "#201F1E", al=1)
        s.path([(75.5, -14 + d, 3), (75.5, -24 + d, 3), (82, -40 + d, 2), (110, -58 + d, 0)], dim("#3B3A38"), 9, a)
    if power > 0:
        q = s.cam(66, 9, 3)
        dot(c, *q, 0.55 * s.cam.s, "#7CF29A", power * a, 1)
    B(64.8, 8.2, 1.6, 2.4, 1.4, 0.8, "#4FAF67" if power > 0.3 else "#3A4A3E", "#2E5E3B", "#2E5E3B")
    if o > 0:                                              # guides between the lifted parts
        for x, y in ((18, 13), (64, 13), (64, 39), (18, 39)):
            s.path([(x, y, 1.7), (x, y, 5.5 + z1)], "#8AA6FF", 1.3, 0.45 * o * a, dash=[5, 6])
    B(18, 13, 5.5 + z1, 46, 26, 1.4, "#2F3E78", "#222E5C", "#1B254C", "#141B38")
    s.label(25, 35, ZC + z1, "breakout", 2.7, "#C9D2F5", "m", labels * a, fit=15)
    for i in range(9):                                     # its fan-out
        s.path([(34 + 1.6 * i, 33, ZC + z1), (34 + 1.6 * i, 36, ZC + z1), (22 + 4.6 * i, 38, ZC + z1)], "#6E80C9", 1.1, 0.6 * a)
    if o == 0:                                             # the wires on top of the breakout
        for n, cc in (("rx", C_RX), ("tx", C_TX), ("rdy", C_RDY)) + ((("txd", C_TXD), ("rxd", C_RXD)) if uart0 else ()):
            q = [u for u in TRACES[n] if u[2] == ZC]
            s.path(q, dim(cc), 2.6, (1 if pulses or uart0 else 0.35) * a)
    if o > 0:
        for x, y in ((33, 18), (48, 18), (48, 33), (33, 33)):
            s.path([(x, y, ZC + z1), (x, y, ZC + z2)], "#E08A62", 1.3, 0.5 * o * a, dash=[5, 6])
    package(s, ZC + z2, ZC + z3 + 1.6, lid, dim, a, die, ghost)
    if flash:
        B(51.5, 47.5, 1.6, 5, 5.6, 1, mix("#2B2B2A", "#7A5A1E", 0.6 * flash), "#1A1A19", "#111110", mix("#0C0C0B", AMB, flash), 1.6)
    B(37, 45, 1.6, 12, 12, 1.2, "#2B2B2A", "#1A1A19", "#111110", mix("#0C0C0B", "#7CF29A", 0.55 * power))
    if 1.005 * MIN / s.mm() * 1.2 < 5.5:
        s.label(43, 48.4, 2.8, "RP", 4, dim("#E8E6DF"), "s", a)
        s.label(43, 53.4, 2.8, "2350", 4, dim("#E8E6DF"), "s", a)
    else:
        s.label(43, 51, 2.8, "RP2350", 4, dim("#E8E6DF"), "s", a, fit=1, flat=True)
    B(68, 52, 1.6, 13, 18, 6, "#20201F", "#141413", "#0E0E0D")
    s.label(74.5, 61, 7.6, "8.", 11, mix("#3A1614", "#E4574F", power), "b", a)
    s.label(11, 61, 1.6, "demo board", 2.7, dim("#BFE0D8"), "m", labels * a, fit=21)
    for h, bus, x1 in (("INPUT", "ui_in", 25.7), ("BIDIR", "uio", 48.56), ("OUTPUT", "uo_out", 71.42)):
        on = h in used
        x0, x1 = x1 - 14.73, x1 + 2.03
        B(x0, 78, 1.6, x1 - x0, 10.5, 8, "#3A3A38" if on else "#565550", "#1F1F1E" if on else "#45443F", "#161615" if on else "#3A3934", "#0C0C0B")
        two = 1.005 * MIN / s.mm() < 4.0
        s.label((x0 + x1) / 2, 80.9 if two else 83.2, 9.6, h, 3, dim("#FFFFFF" if on else "#D8D6CF"), "s", a if labels else 0, fit=16, flat=True)
        s.label((x0 + x1) / 2, 85.5, 9.6, bus, 2.7, dim("#F0D77A" if on else "#C9C6BC"), "m", a if labels else 0, fit=16, high=4.0)
        for k in range(12):
            x, z = x1 - 2.03 - 2.54 * (k % 6), 1.6 + (3.0 if k > 5 else 5.54)
            s.poly([(x - 0.75, 88.5, z - 0.75), (x + 0.75, 88.5, z - 0.75), (x + 0.75, 88.5, z + 0.75), (x - 0.75, 88.5, z + 0.75)], dim("#C9A227" if on else "#8D8A7E"), a)
    for k, cc, name in list(pulses) + list(uart0):
        if not 0 <= k <= 1:
            continue
        q = along([s.cam(*u) for u in tr[name]], k)
        dot(c, *q, 0.34 * s.cam.s, cc, a, 1)


TRACES = {"rx": [(41, 45, 1.7), (41, 42, 1.7), (38, 39.1, 1.7), (38, 39.1, ZC), (38, 33, ZC)], "tx": [(43, 33, ZC), (43, 39.1, ZC), (43, 39.1, 1.7), (43, 45, 1.7)],
          "rdy": [(47, 33, ZC), (47, 39.1, ZC), (47, 39.1, 1.7), (45, 42, 1.7), (45, 45, 1.7)],
          "txd": [(33, 30, ZC), (28, 30, ZC), (28, 39.1, ZC), (28, 39.1, 1.7), (28, 46, 1.7), (31, 51, 1.7), (37, 51, 1.7)],
          "rxd": [(37, 54, 1.7), (28, 54, 1.7), (24.5, 47, 1.7), (24.5, 39.1, 1.7), (24.5, 39.1, ZC), (24.5, 27, ZC), (33, 27, ZC)]}
DX, DY, DW, DH = 35.0, 23.23, 11.0, 4.52                   # die inside the package


def package(s, z, zl, lid, dim, a, die=True, ghost=0.25):
    c = s.c
    s.box(33, 18, z, 15, 15, 0.7 if lid > 0 else 1.6, dim("#1C1C1B"), dim("#111110"), dim("#0B0B0A"), dim("#3A3A38"), a)
    if lid > 0:
        s.poly([(34, 19, z + 0.72), (47, 19, z + 0.72), (47, 32, z + 0.72), (34, 32, z + 0.72)], "#2A2723", a, "#4A4438", 1)
        for i in range(12):                                # bond wires
            x = 34.8 + i * 1.02
            for y0, y1 in ((19.5, DY + 0.25), (31.5, DY + DH - 0.25)):
                s.path([(x, y0, z + 0.75), (lerp(x, 40.5, 0.12), (y0 + y1) / 2, z + 1.5), (lerp(x, 40.5, 0.2), y1, z + 0.95)], "#D9B25A", 1.1, 0.8 * a)
        if die:
            s.box(DX, DY, z + 0.72, DW, DH, 0.2, "#101418", "#2B2F36", "#23272D", "#6E7F95", a)
            s.image(MAP, DIE, DX, DY, z + 0.925, DW, DH, a)
        k = 1 - (1 - ghost) * ease(lid)
        if k > 0:
            s.box(33, 18, zl, 15, 15, 0.9, dim("#1C1C1B"), dim("#111110"), dim("#0B0B0A"), dim("#5A5A56"), a * k)
            s.label(40.5, 25.5, zl + 0.92, "Cleo", 4.6, "#FFFFFF", "s", a * k, fit=14, flat=True)
    else:
        s.label(40.5, 25.5, z + 1.6, "Cleo", 4.6, "#FFFFFF", "s", a, fit=14, flat=True)


# ---- log lines from the recordings
B, CLK = D["board"], D["board"]["clk"] / 1e6
us = lambda t, clk=CLK: "[%8.1f us] " % (t / clk)


def code_only(s):
    return re.sub(r"\s+#.*$", "", s).rstrip()


def script_log():
    # executed lines of the script (without comments, loops once), its prints and the library's calls: (cycle, text, colour)
    out, seen = [], set()
    for t, n in B["lines"]:
        s = code_only(B["src"][n - 1])
        if n in seen or s.startswith(("def ", "import ", "from ")) or not s:
            continue
        seen.add(n)
        out.append((t, n, s, SUB))
    return out, [(t, 1000, s, "*" + GRN) for t, s in B["prints"]]


SCRIPT, PRINTS = script_log()


def rows(items, m, clk=CLK):
    # sim cycle -> seconds of the scene through the map m, at most one line per frame step so that they stay readable
    out, last = [], -9
    for t, _, s, cc in sorted(items, key=lambda x: (x[0], x[1])):
        at = max(inv(t, m), last + 0.09)
        last = at
        out.append((at, us(t, clk) + s, cc, 14))
    return out


# ================ 2. power on
CAM2A = dict(target=(42, 40, 0), scale=9.3, at=(960, 560))
CAM2B = dict(target=(42, 42, 14), scale=7.6, at=(545, 590))
M2 = [(4.6, 0), (7.6, 49999), (8.4, 50000), (10.4, 100000), (11.2, 100960), (16, 100961)]
LOG2 = rows([x for x in SCRIPT if x[0] <= 100000 and x[2] not in ('IMAGE = "uart.bin"',)], M2) + \
    [(inv(100000, M2) + 0.25, us(100000) + "  op(0x74)", SUB, 14)] + rows([x for x in PRINTS if x[0] < 101000], M2)


def scene2(c, t):
    cam = Cam.between(CAM2A, CAM2B, seg(t, 3.0, 4.4))
    s = Scene3(c, cam)
    pw, op = seg(t, 1.6, 2.4), seg(t, 4.2, 6.6)
    T = ramp(t, M2)
    byte = [(T - a) / (b - a) for a, b, _ in HRX if a <= T <= b + 60]
    board(s, op, pw, seg(t, 5.6, 7.2), plug=seg(t, 0.3, 1.4), flash=seg(t, 5.0, 5.6), pulses=[(k, C_RX, "rx") for k in byte])
    k = seg(t, 6.8, 7.4)
    callout(c, cam(54, 50, 2.6), (790, 726), "Flash of the RP2350", ["written once, over USB:", "firmware, jspe.py, uart.bin"], AMB, seg(t, 5.4, 6.0))
    callout(c, cam(38, 52, 2.8), (64, 452), "RP2350", ["host: clock, reset,", "loads Cleo"], "#7CF29A", seg(t, 6.0, 6.6), right=True)
    callout(c, cam(37, 25.5, ZC + 41), (64, 300), "Cleo, opened", ["no flash: its SRAM", "is empty at power-up"], ACC, k, right=True)
    p = seg(t, 3.0, 3.6)
    if p > 0:
        x = lerp(W + 20, PX, p)
        panel(c, x, PY, PW, PH, "RP2350 runs cleo_uart_echo.py", 1, "excerpt, traced from the run")
        console(c, x, PY + 46, PW, PH - 46, t, LOG2)
    chrome(c, 2, "Power on: what is on the board", t)
    captions(c, t, [(0.3, 4.4, "The demo board gets its power over USB."), (4.4, 8.4, "The RP2350 starts from its own flash. That was written once."),
                    (8.4, 16, "It clocks Cleo, releases the reset, and says hello over three wires: SYNC.")])


HRX = uart([(t, u >> 3 & 1) for t, u in [(0, 8)] + B["ui"]], 16)
HTX = uart(bit(B["uo"], 4), 16, 100300)
E_RX, E_TX, E_RDY = bit([(0, 8)] + B["ui"], 3), bit(B["uo"], 4), bit(B["uo"], 5)

# ================ 3. zoom to the blocks
CAM3A = dict(target=(42, 42, 14), scale=8.6, at=(960, 590))
CAM3B = dict(target=(40.5, 25.5, ZC + 41), scale=52, at=(960, 560))
CAM3C = dict(target=(40.5, 25.49, ZC + 41), scale=154, yaw=0, pitch=90, at=(960, 530))
CAM3D = dict(target=(40.5, 25.49, ZC + 41), scale=900 / 11, yaw=0, pitch=90, at=(490, 400))
MAG, LIME, HOST = "#D946EF", "#9ADF30", "#E8862A"
BLK = {  # name: (box, colour of the layout map, title, sub, name on the map, spot on the map 1800 x 856)
    "pins": ((990, 204, 890, 66), "#F0365A", "Pins", ["input sync and filter, one owner engine per output pad"], "Pins", (330, 160)),
    "host": ((990, 336, 160, 120), HOST, "Host link", ["3 pins"], "Host link", (560, 240)),
    "fifo": ((990, 500, 160, 90), HOST, "FIFOs", ["2 per engine"], "FIFOs", (617, 493)),
    "feed": ((990, 650, 160, 90), LIME, "Feeder", ["SRAM to FIFO"], "Feeder", (447, 352)),
    "e0": ((1190, 336, 110, 120), "#4C7DF0", "E0", ["engine"], "Engine E0", (1228, 500)), "e1": ((1314, 336, 110, 120), "#2A9DF4", "E1", ["engine"], "Engine E1", (968, 235)),
    "e2": ((1438, 336, 110, 120), "#7B6CF6", "E2", ["engine"], "Engine E2", (797, 725)), "e3": ((1562, 336, 110, 120), "#20B2C8", "E3", ["engine"], "Engine E3", (276, 545)),
    "eth": ((1712, 336, 168, 120), MAG, "Ethernet RX", ["10BASE-T", "receiver"], "Ethernet RX", (152, 320)),
    "shared": ((1712, 500, 168, 90), LIME, "Shared", ["8 flags, LFSR"], "Shared", (888, 540)),
    "sram": ((990, 814, 890, 110), "#F5B52E", "SRAM 512 x 16", ["programs, tables and the ring of received Ethernet frames"], "SRAM", (158, 725)),
}
ORDER3 = [("pins", 8.0), ("host", 8.8), ("fifo", 9.4), ("sram", 10.0), ("feed", 10.5), ("e0", 11.0), ("e1", 11.2), ("e2", 11.4), ("e3", 11.6), ("shared", 12.6), ("eth", 13.2)]
EX = [1190 + 124 * i for i in range(4)]
P_, L_, F_, A_ = "#4CC38A", LIME, HOST, PNK
WIRES3 = [  # (points, colour), as in JS-PE docs/architecture.md section 2; the short drops first, then the bus they join
    ([(1070, 270), (1070, 336)], P_), ([(1796, 270), (1796, 336)], MAG)] + [([(x + 55, 270), (x + 55, 336)], P_) for x in EX] + [
    ([(1070, 456), (1070, 500)], F_), ([(1070, 650), (1070, 590)], F_), ([(1190, 700), (1150, 700)], A_),
    ([(1150, 425), (1170, 425), (1170, 666), (1190, 666)], A_), ([(1712, 425), (1692, 425), (1692, 684), (1672, 684)], MAG), ([(1796, 456), (1796, 500)], MAG),
    ([(1150, 520), (EX[3] + 25, 520)], F_), ([(1712, 562), (EX[0] + 55, 562)], L_), ([(1431, 716), (1431, 814)], A_)] + \
    [([(x + 25, 456), (x + 25, 520)], F_) for x in EX] + [([(x + 55, 456), (x + 55, 562)], L_) for x in EX] + [([(x + 85, 456), (x + 85, 650)], A_) for x in EX]


def scene3(c, t):
    k1, k2, k3 = seg(t, 0.4, 3.2), seg(t, 3.0, 5.2), seg(t, 6.6, 7.8)
    cam = Cam.between(CAM3A, CAM3B, k1) if t < 3.1 else Cam.between(CAM3B, CAM3C, k2) if t < 6.6 else Cam.between(CAM3C, CAM3D, k3)
    s = Scene3(c, cam)
    a = 1 - seg(t, 3.0, 4.2)
    if a > 0:
        board(s, 1, 1, lerp(1, 1.0, k1), a=a, labels=1 - k1)
    if t > 3.0:
        z = ZC + 40 + 0.925
        s.image(MAP, DIE, DX, DY, z, DW, DH, seg(t, 3.0, 4.0))
        s.poly([(DX, DY, z), (DX + DW, DY, z), (DX + DW, DY + DH, z), (DX, DY + DH, z)], None, 1, "#8FA6C4", 2, seg(t, 3.4, 4.4))
    spot = lambda q: cam(DX + (q[0] - 36) / 1728 * DW, DY + (q[1] + 14 - 93) / 710 * DH, ZC + 40.925)
    if t > 7.2:
        act = [n for n, at in ORDER3 if at <= t]
        fl = seg(t, 13.8, 14.4)                            # wires and traffic once all blocks stand
        text(c, 40, 190, "The die, 1724 x 711 \u00b5m, from the final layout", 22, SUB, "m", seg(t, 7.6, 8.2))
        text(c, 990, 128, "The blocks and their main data paths", 22, SUB, "m", seg(t, 7.6, 8.2))
        for x, n in ((1070, "ui_in[7:0]"), (1431, "uio[7:0]"), (1796, "uo_out[7:0]")):
            k = seg(t, 8.0, 8.5)
            rr(c, x - 80, 144, 160, 38, 8, "#2C2C2A", "#5F5E5A", 1.3, k, k)
            text(c, x, 170, n, 20, TEXT, "mono", k, "c")
            line(c, [(x, 182), (x, 204)], P_, 2.4, 0.75 * fl)
        for i, (n, u) in enumerate((("4 engines", "each runs its own program"), ("512 words", "of 16 bits, one memory for all"), ("24 signal pins", "3 of them are the host link"))):
            k = seg(t, 11.6 + 0.8 * i, 12.1 + 0.8 * i)
            y = 624 + 103 * i
            rr(c, 40, y, 900, 94, 12, CARD, LINE, 1.4, k, k)
            text(c, 70, y + 58, n, 32, TEXT, "s", k)
            text(c, 340, y + 56, u, 25, SUB, "r", k)
        for pts, cc in WIRES3:
            line(c, pts, cc, 2.4, 0.8 * fl)
            for j in range(2):
                q = along(pts, ((t * 0.7 + j / 2) % 1))
                dot(c, *q, 4, cc, fl, 0.7)
        for i, x in enumerate(EX):                         # where a drop joins its bus
            dot(c, x + 25, 520, 5, F_, fl)
            dot(c, x + 55, 562, 5, L_, fl)
        text(c, 1784, 310, "RXD uio[2]", 20, SUB, "r", fl, "r")
        rr(c, 1190, 650, 482, 66, 10, "#2A2A28", "#5F5E5A", 1.4, fl, fl)
        text(c, 1431, 691, "Arbiter: one access per clock", 23, TEXT, "m", fl, "c")
        eng = lambda n: n[0] == "e" and n[1:].isdigit()
        for n, at in ORDER3:
            (x, y, w, h), cc, title, sub, _, q = BLK[n]
            k = seg(t, at - 0.45, at)
            if k <= 0:
                continue
            hot = bool(act) and (n == act[-1] or eng(n) and eng(act[-1]))
            p0, e = spot(q), (x + w / 2, y + h / 2)
            f = seg(t, at - 0.45, at + 0.25)                # the block flies from the die to its place
            if f < 1:
                u = (lerp(p0[0], e[0], f), lerp(p0[1], e[1], f))
                rr(c, u[0] - w / 2 * f - 8, u[1] - h / 2 * f - 8, w * f + 16, h * f + 16, 10, cc, cc, 2, 0.3, 0.9)
            c.drawCircle(*p0, 12 + 3 * math.sin(t * 5) if hot else 8, pen(cc, 4 if hot else 3, 1))
            dot(c, *p0, 5, "#FFFFFF", 1)
            k = seg(t, at + 0.1, at + 0.4)
            rr(c, x, y, w, h, 10, mix("#1A1918", cc, 0.26 if hot else 0.15), cc, 2.6 if hot else 1.5, k, k)
            m = y + h / 2 - 13 * len(sub) + 8
            text(c, x + w / 2, m, title, 23, TEXT, "s", k, "c")
            for i, z in enumerate(sub):
                text(c, x + w / 2, m + 27 + 25 * i, z, 20, SUB, "r", k, "c")
    k = seg(t, 4.6, 5.4)
    if k > 0:                                              # names on the die, never smaller than 20 px
        z, left = lerp(32, 20, k3), cam(DX, DY, ZC + 40.925)[0] + 6
        for n, (_, _, _, _, name, q) in BLK.items():
            p0 = spot(q)
            halo(c, max(p0[0], left + tw(name, z, "s") / 2), p0[1] - 18 * seg(t, 7.0, 7.6), name, z, a=k)
        p0 = spot((1610, 470))
        halo(c, *p0, "Filler cells", z, a=k)
    chrome(c, 3, "Board, chip, die, blocks", t, "own drawing, not to scale" if t < 5 else "layout of the final sign-off run")
    captions(c, t, [(0.3, 4.0, "Under the lid of the package sits the die."), (4.0, 7.8, "This is the placed layout. Every colour is one block."),
                    (7.8, 10.8, "The host link fills one shared memory of 512 words."),
                    (10.8, 18, "Four equal engines run programs from that memory.\nA protocol is one of those programs, not a hardware block.")])


# ================ 4. assemble, load
A = D["asm"]
SRC4 = [84, 88, 89, 94, 132, 144, 159, 160]                # lines of uart_tx.s behind the eight words
LST = [re.match(r"([0-9a-f]{3})  ([0-9a-f]{4})  ", x) for x in A["lst"]]
EW = {a: v for a, v in B["words"]}
ASM = {}
for x in A["echo_lst"]:
    m_ = re.match(r"([0-9a-f]{3})  ([0-9a-f]{4})  (?:\w+: +)?(.*)$", x)
    if m_:
        ASM[int(m_[1], 16)] = re.sub(r"\s+", " ", re.sub(r"\s+(;|uart_\w+\.s:\d).*$", "", m_[3]))
M4 = [(10.4, 100960), (11.6, 105572), (12.4, 108500), (16.0, 111400), (17.0, 114852), (17.5, 115600), (20.6, 118300), (21.4, 121908), (22.8, 130389), (23.6, 136789), (24, 136789)]


def load_log(calls, mem, m, words, asm, name, clk=CLK):
    it, i = [], 0
    for c in calls:
        if c["d"] == 0 and c["fn"] == "load":
            it.append((c["t"], 0, 'link.load("%s")' % c["args"][0], TEXT))
        elif c["d"] == 1 and c["fn"] == "wrmem":
            it.append((c["t"], 1, "  wrmem(0x%03x, %d words)" % (c["args"][0], len(c["args"][1])), "*" + C_RX))
        elif c["d"] == 1 and c["fn"] == "rdmem":
            same = c["ret"] == [words[c["args"][0] + j] for j in range(c["args"][1])]
            it.append((c["end"], 1, "  rdmem(0x%03x, %d) -> %d words, %s" % (*c["args"], len(c["ret"]), "same" if same else "DIFFERENT"), "*" + C_TX))
        elif c["d"] == 1 and c["fn"] == "op" and c["args"][0] & 0xF0 == 0x30:
            it.append((c["t"], 2, "  op(0x%02x)" % c["args"][0], "*" + ACC))
    for t, a, v in mem:
        it.append((t, 1, "  mem[0x%03x] = %04x %s" % (a, v, asm.get(a, "")), SUB))
    return it


LOAD4 = [x for x in load_log(B["calls"], B["mem"], M4, EW, ASM, "uart.bin")] + [x for x in PRINTS if 101000 < x[0] < 140000]
LOG4 = [(0.5, "$ " + A["one"]["cmd"], TEXT), (1.5, A["one"]["out"][0], "*" + GRN), (2.2, "$ head -8 uart_tx.lst | cut -c1-58", TEXT)] + \
    [(2.5 + 0.35 * i, x[:58].rstrip(), SUB) for i, x in enumerate(A["lst"][:8])] + \
    [(5.6, "$ grep deadline uart_tx.lst", TEXT), (6.0, next(x for x in A["lst"] if x.startswith("deadline")), "*" + ACC)] + \
    [(8.0, "$ " + A["echo"]["cmd"], TEXT), (9.0, A["echo"]["out"][0], "*" + GRN), (9.8, "RP2350: host/jspe.py, calls and memory decoded from the run", "rule")] + rows(LOAD4, M4)


def lanes(c, x, y, w, now, span, rows_, lh=64, k=1.0, clk=CLK, lead=0.8, lab=186):
    # scrolling waveform: rows_ = (name, pin, edges, colour, decoded items[, note[, pad enable edges]]); `now` sits at `lead` of the width
    t0, t1 = now - span * lead, now + span * (1 - lead)
    nx, nw, bot = x + lab, w - lab, y + lh * len(rows_)
    c.save()
    c.clipRect(skia.Rect.MakeXYWH(nx, y - 34, nw, lh * len(rows_) + 64))
    step = 10 ** math.floor(math.log10(span / clk / 2))
    step = next(q * step for q in (1, 2, 5, 10) if q * step * clk >= span / 5.5)
    g = math.ceil(t0 / clk / step)
    while g * step * clk < t1:
        gx = nx + (g * step * clk - t0) / span * nw
        line(c, [(gx, y - 6), (gx, bot)], "#2B2927", 1.2, k)
        s = "%g us" % (g * step)
        if g >= 0 and gx + 5 + tw(s, 20) < nx + nw:
            text(c, gx + 5, bot + 16, s, 20, MUTED, "r", k)
        g += 1
    for i, (n, pin, ed, cc, dec, *more) in enumerate(rows_):
        yy = y + i * lh
        en = more[1] if len(more) > 1 else None
        if en is None:
            wave(c, nx, yy + 29, nw, lh - 43, ed, t0, t1, cc, now, 2.4, k)
        else:                                              # drawn only while the pad drives; dashed: released
            for (a, v), (b, _) in zip(en, en[1:] + [(1 << 60, 0)]):
                a, b = max(a, t0), min(b, now, t1)
                if b <= a:
                    continue
                xa, xb = nx + (a - t0) / span * nw, nx + (b - t0) / span * nw
                if v:
                    wave(c, xa, yy + 29, xb - xa, lh - 43, [e for e in ed if e[0] < b] or ed[:1], a, b, cc, now, 2.4, k)   # not the edge of the release
                else:
                    line(c, [(xa, yy + 29 + (lh - 43) / 2), (xb, yy + 29 + (lh - 43) / 2)], MUTED, 2, 0.8 * k, dash=[8, 8])
        if dec:
            chips(c, nx, yy - 1, nw, 26, dec, t0, t1, cc, now)
    px = nx + lead * nw
    line(c, [(px, y - 8), (px, bot)], ACC, 1.6, 0.8 * k)
    c.restore()
    for i, (n, pin, ed, cc, dec, *more) in enumerate(rows_):
        yy = y + i * lh
        lv = level(ed, now) if len(more) < 2 or more[1] is None or level(more[1], now) else 0
        dot(c, x + 22, yy + 28, 7, cc if lv else "#4A4744", k, 0.8 * lv)
        text(c, x + 40, yy + 22, n, 21, TEXT, "s", k)
        text(c, x + 40, yy + 45, pin, 20, MUTED, "mono", k)
        if more and more[0]:
            text(c, x + 40, yy + 68, more[0], 20, ACC, "m", k)


def on_wire(items, T, tail=0.45):
    # bytes under way at T -> fraction of the wire
    return [(T - a) / ((b - a) * (1 + tail)) for a, b, _ in items if a <= T <= b + (b - a) * tail]


CAM4 = dict(target=(42, 37.5, 6), scale=12.2, at=(600, 288))
hexs = lambda items: [(a, b, "%02x" % v) for a, b, v in items]


def scene4(c, t):
    q = seg(t, 9.6, 10.4)
    if q < 1:                                              # source on the left, word by word
        c.save()
        group(c, 1 - q)
        card(c, 40, PY, 1040, 560, 1, PROG4, "source, 8 of its lines")
        for i, n in enumerate(SRC4):
            at = 2.5 + 0.35 * i
            y = PY + 86 + 56 * i
            s = code_only_s(A["src"][n - 1])
            k = seg(t, at, at + 0.3)
            if 0 < k and t < at + 0.8:
                c.drawRect(skia.Rect.MakeXYWH(42, y - 30, 1036, 46), fill(ACC, 0.14 * (1 - seg(t, at + 0.3, at + 0.8))))
            text(c, 62, y, "%d" % n, 20, MUTED, "mono")
            text(c, 124, y, s, 23, TEXT, "mono")
            line(c, [(700, y - 7), (lerp(700, 850, k), y - 7)], ACC, 2, 0.6 * k)
            text(c, 870, y, LST[i][1], 21, MUTED, "mono", k)
            rr(c, 940, y - 27, 96, 38, 7, "#2B2540", VIO, 1.5, k, k)
            text(c, 988, y - 1, LST[i][2], 21, TEXT, "monob", k, "c")
        k = seg(t, 5.8, 6.6)
        card(c, 40, 684, 1040, 256, k, "The .deadline check: is the next edge always armed in time?", "worst case of every path")
        bx, by, bw, bt = 90, 800, 930, 50
        X = lambda n: bx + n / bt * bw
        rr(c, bx, by, bw, 34, 6, "#2A2826", LINE, 1.3, k, k)
        g = seg(t, 6.4, 7.4)
        rr(c, bx, by, X(10 * g) - bx, 34, 6, GRN, None, fa=0.85 * k)
        for n in range(0, 51, 10):
            line(c, [(X(n), by + 34), (X(n), by + 42)], MUTED, 1.5, k)
            text(c, X(n), by + 66, "%d clk" % n, 20, MUTED, "r", k, "c")
        text(c, X(0), by - 16, "stop bit starts", 20, SUB, "m", k)
        text(c, X(10) + 14, by + 24, "10 clk: limit 10, met. The next start bit cannot come late.", 20, TEXT, "m", k * g)
        text(c, X(50), by - 16, "next bit", 20, SUB, "m", k, "r")
        c.restore()
        c.restore()
    if q > 0:
        T = ramp(t, M4)
        c.save()
        group(c, q)
        card(c, 40, PY, 1040, 352)
        c.save()
        c.clipRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(41, PY + 1, 1038, 350), 14, 14), True)
        s = Scene3(c, Cam(**CAM4))
        board(s, 0, 1, 1, 0, pulses=[(k, C_RX, "rx") for k in on_wire(HRX, T)] + [(k, C_TX, "tx") for k in on_wire(HTX, T)], labels=0, flash=1)
        c.restore()
        for i, (n, p, cc) in enumerate((("H_RX", "ui_in[3]", C_RX), ("H_TX", "uo_out[4]", C_TX), ("H_RDY", "uo_out[5]", C_RDY))):
            rr(c, 60, PY + 20 + 48 * i, 236, 40, 8, "#201F1E", cc, 1.4, 0.92)
            text(c, 74, PY + 47 + 48 * i, n, 20, cc, "s")
            text(c, 284, PY + 47 + 48 * i, p, 20, SUB, "mono", 1, "r")
        clock(c, T)
        card(c, 40, 470, 1040, 192, 1, "Program memory (SRAM, 512 words, empty at power-up)", "%d of %d words" % (sum(m[0] <= T for m in B["mem"]), len(B["mem"])))
        at = {a: t_ for t_, a, _ in B["mem"]}
        for r, (base, n) in enumerate(((0, "E0  uart_tx"), (16, "E1  uart_rx"))):
            y = 524 + 66 * r
            text(c, 60, y + 22, n, 21, TEXT, "m")
            text(c, 60, y + 46, "0x%03x" % base, 20, MUTED, "mono")
            for j in range(8):
                a, x = base + j, 200 + 108 * j
                f = clamp((T - at[a]) / 90)
                new = f > 0 and T - at[a] < 420
                rr(c, x, y, 98, 50, 8, mix("#201F1E", VIO, 0.30 * f + 0.25 * new), VIO if f else LINE, 2.4 if new else 1.3)
                text(c, x + 49, y + 33, "%04x" % EW[a] if f else "....", 22, TEXT if f else MUTED, "monob" if f else "mono", 1, "c")
        card(c, 40, 676, 1040, 264)
        lanes(c, 50, 698, 1016, T, 1500, [("H_RX", "ui_in[3]", E_RX, C_RX, hexs(HRX)), ("H_TX", "uo_out[4]", E_TX, C_TX, hexs(HTX)), ("H_RDY", "uo_out[5]", E_RDY, C_RDY, None)], 68)
        c.restore()
        c.restore()
    panel(c, PX, PY, PW, PH, "PC: assembler, then RP2350: host/jspe.py loads uart.bin", 1, "excerpt")
    console(c, PX, PY + 46, PW, PH - 46, t, LOG4)
    chrome(c, 4, "Assemble, then load", t)
    captions(c, t, [(0.3, 5.4, "The assembler turns the UART transmitter into eight words."),
                    (5.4, 9.8, "It also checks the timing: every path is ready before its next edge."),
                    (9.8, 17.0, "At each power-up the RP2350 sends the program over three pins."),
                    (17.0, 24, "Every word is read back and compared. Then RUN.")])


PROG4 = "docs/spec/programs/uart_tx.s"


def code_only_s(s):
    return re.sub(r"\s+;.*$", "", s).rstrip()


# ================ 5. echo
E_TXD, E_RXD = bit(B["uo"], 0), bit([(0, 8 | 2)] + B["ui"], 1)
T5 = (236700, 279701)
TXD, RXD = uart(E_TXD, 100, T5[0]), uart(E_RXD, 100, T5[0])
asc = lambda v: "\u2423" if v == 32 else chr(v) if 32 < v < 127 else {10: "\\n", 27: "ESC"}.get(v, "%02x" % v)
ascs = lambda items: [(a, b, asc(v)) for a, b, v in items]
assert bytes(v for *_, v in TXD) == b"hello Cleo\necho me \x1b back\n" and bytes(v for *_, v in RXD) == b"echo me \x1b back\n"
M5 = [(0, 236600), (0.8, 236700), (6.4, 248800), (11.6, 263800), (16.2, 279701), (17, 279800)]
LOG5 = rows([x for x in SCRIPT if 236700 < x[0]] + [(c["end"], 500, "  recv(1) -> %r" % bytes(c["ret"]), C_TX) for c in B["calls"] if c["fn"] == "recv" and c["d"] == 0 and c.get("ret")] +
            [x for x in PRINTS if x[0] > 200000], M5)
CAM5 = dict(target=(37, 40, 4), scale=12.0, at=(620, 290))


def fly(c, s, items, T, trace, color, tail=0.9):
    for a, b, v in items:
        k = (T - a) / ((b - a) * (1 + tail))
        if 0 <= k <= 1:
            q = along([s.cam(*u) for u in TRACES[trace]], k)
            n = max(34, tw(asc(v), 20, "monob") + 16)
            rr(c, q[0] - n / 2, q[1] - 17, n, 34, 9, mix("#1A1918", color, 0.45), color, 1.8)
            text(c, q[0], q[1] + 7, asc(v), 20, TEXT, "monob", 1, "c")


def scene5(c, t):
    T = ramp(t, M5)
    card(c, 40, PY, 1040, 352)
    c.save()
    c.clipRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(41, PY + 1, 1038, 350), 14, 14), True)
    s = Scene3(c, Cam(**CAM5))
    board(s, 0, 1, 1, 0, pulses=[(k, C_RX, "rx") for k in on_wire(HRX, T)] + [(k, C_TX, "tx") for k in on_wire(HTX, T)] or [(-1, C_RX, "rx")],
          uart0=[(-1, C_TXD, "txd")], labels=0)
    fly(c, s, TXD, T, "txd", C_TXD)
    fly(c, s, RXD, T, "rxd", C_RXD)
    c.restore()
    clock(c, T)
    ph = 0 if T < 248741 else 1 if T < 263765 else 2
    for i, (n, sub) in enumerate((("1  host sends", "host > E0 > TXD"), ("2  partner sends", "RXD > E1 > host"), ("3  echo", "host > E0 > TXD"))):
        on = i == ph
        rr(c, 60, PY + 18 + 78 * i, 246, 68, 10, mix("#201F1E", ACC, 0.25 * on), ACC if on else LINE, 2 if on else 1.3, 0.94)
        text(c, 76, PY + 47 + 78 * i, n, 21, TEXT if on else SUB, "s")
        text(c, 76, PY + 74 + 78 * i, sub, 20, SUB if on else MUTED, "mono")
    card(c, 40, 470, 1040, 470, 1, "Pads, 500 kbaud, 100 clocks per bit", "decoded from the recorded levels")
    lanes(c, 50, 528, 1016, T, 5600, [("H_RX", "ui_in[3]", E_RX, C_RX, None), ("TXD", "uo_out[0]", E_TXD, C_TXD, ascs(TXD)), ("RXD", "ui_in[1]", E_RXD, C_RXD, ascs(RXD), "RXPIN=1 build"),
                                      ("H_TX", "uo_out[4]", E_TX, C_TX, None), ("H_RDY", "uo_out[5]", E_RDY, C_RDY, None)], 76)
    panel(c, PX, PY, PW, PH, "RP2350 runs cleo_uart_echo.py", 1, "excerpt, traced from the run")
    console(c, PX, PY + 46, PW, PH - 46, t + 0.0, LOG5)
    chrome(c, 5, "UART echo", t)
    captions(c, t, [(0.3, 6.2, "Engine 0 sends what the host writes, one bit every 100 clocks."), (6.2, 11.4, "Engine 1 receives the partner's line and hands it to the host."),
                    (11.4, 17, "The host sends it back out. Every byte arrives, the ESC too.")])


# ================ 6. sensor with a stretch
I = D["i2c"]
E_SCL, E_SDA = [(t, a) for t, a, _ in I["bus"]], [(t, b) for t, _, b in I["bus"]]


def i2c_decode(bus, half=250):
    # offsets below are for a half period of 250 clocks
    q = half / 250
    out, prev, bits, on = [], (1, 1), [], False
    for t, scl, sda in bus:
        if scl and prev[0] and sda != prev[1]:
            out.append((t - 120 * q, t + 380 * q, "S" if not sda else "P"))
            bits, on = [], not sda
        elif scl and not prev[0] and on:
            bits.append((t, sda))
            if len(bits) == 9:
                v = sum(b << (7 - i) for i, (_, b) in enumerate(bits[:8]))
                out.append((bits[0][0] - 100 * q, bits[7][0] + 300 * q, "%02x" % v))
                out.append((bits[8][0] - 150 * q, bits[8][0] + 300 * q, "A" if not bits[8][1] else "N"))
                bits = []
        prev = (scl, sda)
    return out


BUSD = i2c_decode(I["bus"])
_f, LOWS = None, []
for t_, v_ in E_SCL:
    if not v_:
        _f = t_ if _f is None else _f
    elif _f is not None:
        LOWS.append((t_ - _f, _f))
        _f = None
STR = max(LOWS)                                            # (length, start) of the stretched low
EXTRA = int(re.search(r"\[0, 0, (\d+), 0\]", I["report"][0])[1])
READT = [a for a, b, s in BUSD if s == "S"][::2] + [I["bus"][-1][0]]
WHAT = {0x90: "0x48 write", 0x00: "register 0x00", 0x91: "0x48 read"}
M6 = [(0, 0), (1.6, 3000), (5.0, 23000), (7.6, 43000), (9.4, 56900), (13.0, 61200), (14.2, 67000), (17.2, 88732), (19, 88732)]
LOG6 = [(0.4, "decoded from the run:", "rule")] + rows(
    [(t, 1, "E0 -> host  0x%02x   %s" % (v, WHAT[v]), SUB) for t, v in I["host"]] + [(t, 2, "driver reads 0x%02x" % v, "*" + GRN) for t, v in I["reads"]] +
    [(STR[1], 3, "SCL held low by Cleo", "*" + ACC), (sum(STR), 3, "SCL released after %d clk" % STR[0], "*" + ACC)], M6) + \
    [(17.3, "printed by the run:", "rule"), (17.4, "$ " + I["cmd"], TEXT)] + [(17.6 + 0.2 * i, x, "*" + GRN, 5) for i, x in enumerate(I["report"])]


def wire3(s, a, b, color, lift=16, out=14, w=3.4, k=1.0, glow=0.0):
    p1, p2 = (a[0], a[1] + out, a[2] + (2 if out else lift)), (b[0], b[1] - (6 if out else 0), b[2] + lift)
    q = [s.cam(*p) for p in (a, p1, p2, b)]
    p = skia.Path()
    p.moveTo(*q[0])
    p.cubicTo(*q[1], *q[2], *q[3])
    if glow:
        s.c.drawPath(p, pen(color, w * 3, 0.5 * glow, 6))
    s.c.drawPath(p, pen("#F1EFE8", w + 1.6, 0.45 * k))
    s.c.drawPath(p, pen(color, w, k))


PIN1 = {"INPUT": 25.7, "BIDIR": 48.56, "OUTPUT": 71.42}      # geometry of the wiring guides (JS-PE diagrams/gen/wiring.py), mm
PIT, BBY = 2.54, 122
RAIL_P, RAIL_N, ROW0 = BBY + 4, BBY + 4 + PIT, BBY + 4 + 3 * PIT
P_FAR = ROW0 + 7 * PIT + 34
W_RED, W_BLK = "#E04A44", "#17181A"


def pin_xyz(head, pin):
    return PIN1[head] - PIT * ((pin - 1) % 6), 88.5, 1.6 + (3.0 if pin > 6 else 3.0 + PIT)


def bench(s, lines, far, on=(), glow={}, back=None):
    # demo board, breadboard and partners. lines: name -> (header, pin, colour, pull-up); far: (title, its lines, has 3.3 V from the board);
    # on: names of the lines in use, the others are drawn faint
    col_, c0 = {}, 0
    for _, names, _ in far:
        for n in sorted(names, key=lambda n: pin_xyz(*lines[n][:2])[0]):
            col_[n] = c0
            c0 += 4
        c0 += 2
    n_ = max(c0 + 6, 26)
    x0 = sum(pin_xyz(*v[:2])[0] for v in lines.values()) / len(lines) - (c0 - 3) * PIT / 2
    X = lambda k: x0 + PIT * k
    hole = lambda k, row: (X(k), ROW0 + PIT * row, 5)
    board(s, 0, 1, 0, used={v[0] for v in lines.values()} | {"BIDIR"}, labels=1)
    bx = X(-4)
    s.box(bx - 3 - PIT / 2, BBY, 0, (n_ + 4) * PIT + 6, 33.4, 5, "#E4E1D6", "#C9C5B6", "#B5B1A1", "#8E8A7C")
    for y, cc in ((RAIL_P - 1.7, "#D32F2F"), (RAIL_N + 1.7, "#1F1E1D")):
        s.path([(bx - 2, y, 5), (bx + (n_ + 4) * PIT - 1, y, 5)], cc, 2)
    for y in [RAIL_P, RAIL_N] + [ROW0 + PIT * i for i in range(5)] + [ROW0 + 6 * PIT, ROW0 + 7 * PIT]:
        for i in range(n_ + 4):
            s.c.drawCircle(*s.cam(bx + PIT * i, y, 5), 1.3, fill("#7D7A6E"))
    # supply: BIDIR pin 6 to the red rail, pin 5 to the black rail
    wire3(s, pin_xyz("BIDIR", 6), (X(-3), RAIL_P, 5), W_RED, 12, 12)
    wire3(s, pin_xyz("BIDIR", 5), (X(-2), RAIL_N, 5), W_BLK, 12, 12)
    dimmed = lambda n, cc: cc if n in on else mix(cc, "#4A4844", 0.72)
    for n, (h, pin, cc, _) in lines.items():
        wire3(s, pin_xyz(h, pin), hole(col_[n], 2), dimmed(n, cc), 17, 14, glow=glow.get(n, 0))
    for n, (*_, pu) in lines.items():
        if pu:
            a, b = hole(col_[n], 3), (X(col_[n]) + PIT, RAIL_P, 5)
            u, v = s.cam(a[0], a[1], 7.5), s.cam(b[0], b[1], 7.5)
            line(s.c, [s.cam(*a), u, v, s.cam(*b)], "#9A9A94", 1.8)
            at = lambda f: (lerp(u[0], v[0], f), lerp(u[1], v[1], f))
            line(s.c, [at(0.2), at(0.8)], "#6B4E2A", 1.25 * s.cam.s + 1.6)
            line(s.c, [at(0.2), at(0.8)], "#D9B382", 1.25 * s.cam.s)
            for f, cc in ((0.32, "#7A3B10"), (0.46, "#1F1E1D"), (0.6, "#B3541E")):
                line(s.c, [at(f), at(f + 0.03)], cc, 1.15 * s.cam.s)
    prev = -1e9
    for title, names, v3 in far:
        idx, t = sorted(names, key=lambda n: col_[n]), []
        for n in idx:
            t.append(max(X(col_[n]), t[-1] + 6.5 if t else prev + 9))
        ex = [t[-1] + 6.5 * (k + 1) for k in range(1 + v3)]
        a0, a1 = t[0] - 4, max(ex[-1] + 4, t[0] + 26)
        live = any(n in on for n in names)
        f = (lambda q: q) if live else (lambda q: mix(q, "#1A1918", 0.45))
        s.box(a0, P_FAR, 0, a1 - a0, 24, 7, f("#8F8C80"), f("#6E6B60"), f("#5F5C52"), "#3D3C38")
        s.box(a0 + 1, P_FAR + 1, 7, a1 - a0 - 2, 5, 2.2, f("#2E7D5B"), f("#1F5A41"), f("#184835"))
        term = lambda x: (x, P_FAR + 3.4, 9.2)
        for k, x in enumerate(ex):                         # its 3.3 V (if the board feeds it) and GND
            sup = "3" if v3 and k == 0 else "G"
            q = min(max(round((x - x0) / PIT), -1), n_ - 3)
            wire3(s, (X(q), RAIL_P if sup == "3" else RAIL_N, 5), term(x), W_RED if sup == "3" else W_BLK, 15, 0)
        for n, x in zip(idx, t):
            wire3(s, hole(col_[n], 4), term(x), dimmed(n, lines[n][2]), 13, 0, glow=glow.get(n, 0))
        for x in t + ex:
            s.c.drawCircle(*s.cam(*term(x)), 3.2, fill("#E8E6DF"))
        q = s.cam((a0 + a1) / 2, P_FAR + 15, 7)
        for i, z in enumerate(title.split("\n")):
            halo(s.c, q[0], q[1] + 7 + 25 * (i - (title.count("\n")) / 2), z, 21, "#FFFFFF" if live else "#B4B2A9")
        prev = a1


CAM6 = dict(target=(40, 150, 4), scale=5.1, at=(500, 330))
LINES6 = {"SCL": ("BIDIR", 9, C_RX, 1), "SDA": ("BIDIR", 8, C_TX, 1)}


def legend(c, x, y, items):
    # wire colours: (colour, text); one below the other
    w = max(tw(z, 20) for _, z in items) + 74
    rr(c, x - w, y, w, 28 * len(items) + 16, 8, "#201F1E", LINE, 1.3, 0.94)
    for i, (cc, z) in enumerate(items):
        yy = y + 30 + 28 * i
        line(c, [(x - w + 18, yy - 7), (x - w + 44, yy - 7)], "#F1EFE8", 6.5, 0.45)
        line(c, [(x - w + 18, yy - 7), (x - w + 44, yy - 7)], cc, 5)
        text(c, x - w + 58, yy, z, 20, SUB)


def scene6(c, t):
    T = ramp(t, M6)
    hold = STR[1] <= T <= STR[1] + STR[0]
    card(c, 40, PY, 1040, 420)
    c.save()
    c.clipRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(41, PY + 1, 1038, 418), 14, 14), True)
    ln = dict(LINES6, SCL=("BIDIR", 9, ACC if hold else C_RX, 1))
    bench(Scene3(c, Cam(**CAM6)), ln, [("Driver\nunder test", ("SCL", "SDA"), 0)], ("SCL", "SDA"), {"SCL": 1 if hold else 0.5 * (1 - level(E_SCL, T)), "SDA": 0.5 * (1 - level(E_SDA, T))})
    c.restore()
    text(c, 60, PY + 42, "Cleo is the sensor", 25, TEXT, "s")
    text(c, 60, PY + 72, "i2c_tgt.s, %d words, I2C address 0x48" % I["words"], 20, SUB)
    n = sum(a <= T for a in READT[:-1])
    for i in range(4):
        done = T > (I["reads"][i][0])
        x = 60 + 84 * i
        on = i + 1 == n and not done
        cc = ACC if i == 2 else GRN
        rr(c, x, PY + 90, 76, 62, 10, mix("#201F1E", cc, 0.35 if done or on else 0.05), cc if done or on else LINE, 2.4 if on else 1.4)
        text(c, x + 38, PY + 115, "read %d" % (i + 1), 20, SUB, "m", 1, "c")
        text(c, x + 38, PY + 141, "%02x" % I["reads"][i][1] if done else "..", 21, TEXT, "monob", 1, "c")
    legend(c, 1064, PY + 224, [(ACC if hold else C_RX, "SCL uio[6], 4.7 k\u03a9 to 3.3 V"), (C_TX, "SDA uio[5], 4.7 k\u03a9 to 3.3 V"), (W_RED, "3.3 V, BIDIR pin 6"), (W_BLK, "GND, BIDIR pin 5")])
    clock(c, T, dy=354)
    # overview of the four reads, then the window around now
    card(c, 40, 540, 1040, 400)
    ox, ow = 236, 824
    X = lambda u: ox + u / I["end"] * ow
    text(c, 60, 597, "all 4 reads", 21, TEXT, "s")
    c.drawRect(skia.Rect.MakeLTRB(X(STR[1]), 556, X(clamp(T, STR[1], sum(STR))), 622), fill(ACC, 0.30 * float(T > STR[1])))
    wave(c, ox, 566, ow, 18, E_SCL, 0, I["end"], C_RX, T, 1.1)
    wave(c, ox, 594, ow, 18, E_SDA, 0, I["end"], C_TX, T, 1.1)
    line(c, [(X(T), 556), (X(T), 622)], ACC, 2)
    line(c, [(60, 636), (1060, 636)], LINE, 1.3)
    span, lead = 9000, 0.78
    t0 = T - span * lead
    zx = lambda u: 236 + (u - t0) / span * 830
    if T > STR[1]:
        a, b = max(236, zx(STR[1])), min(1066, zx(min(T, sum(STR))))
        if b > a:
            c.drawRect(skia.Rect.MakeLTRB(a, 650, b, 924), fill(ACC, 0.17))
            z = "SCL held low: %d clk so far" % (T - STR[1]) if hold else "SCL low for %.1f us, %.1f us longer than usual" % (STR[0] / CLK, EXTRA / CLK)
            k = seg(b - a, 290, 310) if hold else seg(b, 600, 700)
            text(c, max((a + b) / 2, 240 + tw(z, 21, "s") / 2), 912, z, 21, ACC, "s", k, "c")
    lanes(c, 50, 664, 1016, T, span, [("SCL", "uio[6]", E_SCL, C_RX, None), ("SDA", "uio[5]", E_SDA, C_TX, BUSD)], 98, lead=lead)
    # right: the scenario file, then its run
    panel(c, PX, PY, PW, 384, "scenarios/i2c_sensor_stretch.yaml", 1, "excerpt")
    y = PY + 76
    for s in I["yaml"]:
        if not s or s[0] == "#" or not re.search(r"i2c_tgt|fault:|send:|partner: \{model|reads: 4|partner: driver|stimulus|programs|expect", s):
            continue
        hot = "fault:" in s
        for i, z in enumerate(wrap(s.split("     #")[0], 60, 8)):
            if hot:
                c.drawRect(skia.Rect.MakeXYWH(PX + 2, y - 20, PW - 4, 27), fill(ACC, 0.22))
            text(c, PX + 20, y, z, 20, TEXT if hot else SUB, "mono")
            y += 26.4
    panel(c, PX, PY + 398, PW, PH - 398, "The run", 1, "decoded, simulated clock" if t < 17.3 else "simulated clock")
    console(c, PX, PY + 444, PW, PH - 444, t, LOG6)
    chrome(c, 6, "Application 1: a sensor that misbehaves on demand", t)
    captions(c, t, [(0.3, 5.0, "Cleo plays an I2C sensor, so a driver can be tested without the real part."), (5.0, 9.2, "One fault word says: stretch the clock, on read 3 only."),
                    (9.2, 13.4, "Read 3: Cleo holds the clock low before the data byte."), (13.4, 19, "The driver waited and got the right byte. The other reads are untouched.")])


# ================ 7. three programs, one after the other
R, RC = D["reload"], D["reload"]["clk"] / 1e6
JOBS7 = R["jobs"]
LINES7 = {"TXD": ("OUTPUT", 1, C_TXD, 0), "RXD": ("INPUT", 10, C_RXD, 0), "SCK": ("BIDIR", 4, AMB, 0), "MISO": ("BIDIR", 3, "#C5D04A", 0), "MOSI": ("BIDIR", 2, "#D98BE0", 0),
          "CS": ("BIDIR", 1, "#35B6C4", 1), "SCL": ("BIDIR", 9, C_RX, 1), "SDA": ("BIDIR", 8, C_TX, 1)}
PAD7 = {"TXD": "uo_out[0]", "RXD": "ui_in[7]", "CS": "uio[0]", "MOSI": "uio[1]", "MISO": "uio[2]", "SCK": "uio[3]", "SCL": "uio[6]", "SDA": "uio[5]"}
FAR7 = [("UART device", ("RXD", "TXD"), 1), ("SPI device", ("SCK", "MISO", "MOSI", "CS"), 1), ("I2C device", ("SCL", "SDA"), 1)]
USE7 = [("TXD", "RXD"), ("CS", "SCK", "MOSI", "MISO"), ("SCL", "SDA")]
_uio = [(0, 0xFB)] + [(t, w) for t, _, w in R["ui"]]
E7 = {"TXD": bit([(t, u) for t, u, *_ in R["pads"]], 0), "RXD": bit([(0, 128)] + [(t, u) for t, u, _ in R["ui"]], 7)}
for n_, p_ in PAD7.items():
    if p_[:3] == "uio":
        E7[n_] = bit(_uio, int(p_[4]))
OE7 = {n: bit([(t, oe) for t, _, _, oe in R["pads"]], int(PAD7[n][4])) for n in ("CS", "SCK", "MOSI")}


def spi_decode(cs, sck, d):
    # mode 0: data taken at the rising clock edge while CS is low
    out, b = [], []
    for t, v in sck[1:]:
        if v and not level(cs, t):
            b.append((t, level(d, t)))
            if len(b) == 8:
                h = (b[1][0] - b[0][0]) / 2
                out.append((b[0][0] - h, b[7][0] + h, sum(x << (7 - i) for i, (_, x) in enumerate(b))))
                b = []
    return out


_on = next(t for t, v in E7["TXD"] if v)                    # the pad is low from reset until the first program drives it
D7 = {"TXD": uart(E7["TXD"], 48, _on), "RXD": uart(E7["RXD"], 48)}
D7["MOSI"], D7["MISO"] = (spi_decode(E7["CS"], E7["SCK"], E7[n]) for n in ("MOSI", "MISO"))
BUS7 = [(t, level(E7["SCL"], t), level(E7["SDA"], t)) for t in sorted({t for n in ("SCL", "SDA") for t, _ in E7[n] if t > JOBS7[1]["end"]})]
D7["SDA"] = i2c_decode(BUS7, 64)
assert [v for *_, v in D7["TXD"]] == JOBS7[0]["out"] and [v for *_, v in D7["RXD"]] == JOBS7[0]["back"]
assert [v for *_, v in D7["MOSI"]] == JOBS7[1]["out"][1:] and [v for *_, v in D7["MISO"]] == JOBS7[1]["back"]
assert " ".join(v for *_, v in D7["SDA"]) == "S 90 A 0f A S 91 A 19 A 80 N P"
OFF7 = max(t for n in OE7 for t, v in OE7[n] if not v)      # the last SPI pad lets go
ON7 = min(t for n in OE7 for t, v in OE7[n] if v)
LOADS = [c for c in R["calls"] if c["fn"] == "load"]
M7 = [(0, JOBS7[0]["t"] - 100), (0.8, JOBS7[0]["t"]), (3.0, LOADS[0]["end"]), (6.2, 16400), (6.8, JOBS7[1]["t"]), (9.0, LOADS[1]["end"]), (11.4, 28000), (11.9, JOBS7[2]["t"]),
      (12.5, 31500), (13.4, 32200), (14.6, LOADS[2]["end"]), (18.4, 52000), (19, 52600), (21, 52600)]


def log7():
    it = []
    for c in R["calls"]:
        if c["d"] == 0 and c["fn"] == "send":
            it.append((c["t"], 0, "link.send(0, %s)" % (bytes(c["args"][1]) if c["args"][1][0] == 73 else "bytes(%s)" % c["args"][1]), TEXT))
        elif c["d"] == 0 and c["fn"] == "recv" and c.get("ret"):
            it.append((c["end"], 5, "  recv(%d) -> %s" % (c["args"][0], bytes(c["ret"]) if c["args"][0] else c["ret"]), C_TX))
    words = {c["args"][0] + i: v for c in R["calls"] if c["d"] == 1 and c["fn"] == "wrmem" for i, v in enumerate(c["args"][1])}
    it += load_log(R["calls"], [], M7, words, {}, "")
    it += [(ON7, 9, "SPI pads driven: uio[0], uio[1], uio[3]", "*" + ACC), (OFF7, 9, "SPI pads released: uio[0], uio[1], uio[3]", "*" + ACC)]
    return it


V7 = [x for x in R["test"]["out"] if "PASSED" in x or " passed" in x]
LOG7 = [(0.3, "decoded from the run: host/jspe.py calls, pad enables", "rule")] + rows(log7(), M7, RC) + \
    [(18.9, "printed by the test:", "rule"), (19.0, "$ " + R["test"]["cmd"], TEXT)] + [(19.4 + 0.3 * i, x[:60] if x[0] == "=" else x, "*" + GRN) for i, x in enumerate(V7)]
CAM7 = dict(target=(38, 150, 4), scale=4.3, at=(570, 338))


def scene7(c, t):
    T = ramp(t, M7)
    job = 0 if T < JOBS7[1]["t"] else 1 if T < JOBS7[2]["t"] else 2
    run = T >= LOADS[job]["end"]
    card(c, 40, PY, 1040, 452)
    c.save()
    c.clipRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(41, PY + 1, 1038, 450), 14, 14), True)
    bench(Scene3(c, Cam(**CAM7)), LINES7, FAR7, USE7[job] if run else (), {n: 0.8 * (1 - level(E7[n], T)) for n in USE7[job]} if run else {})
    c.restore()
    for i, j in enumerate(JOBS7):
        cc = GRN if i < job else ACC if i == job else LINE
        rr(c, 60, PY + 18 + 50 * i, 292, 42, 10, mix("#201F1E", cc, 0.25 if i <= job else 0), cc, 2.2 if i == job else 1.3, 0.94)
        text(c, 76, PY + 46 + 50 * i, "%s.bin, %d words" % (j["name"], j["words"]), 21, TEXT if i <= job else MUTED, "s")
    clock(c, T, RC)
    # the eight pads and who drives them
    card(c, 40, 570, 1040, 370)
    for i, n in enumerate(n for u in USE7 for n in u):
        x = 56 + 127 * i
        if n == "TXD":
            st = "driven" if T >= _on else "off"
        elif n in OE7:
            st = "driven" if level(OE7[n], T) else "released"
        else:
            st = {"RXD": "input", "MISO": "input"}.get(n, "bus") if run and n in USE7[job] else "released" if n in USE7[2] else "unused"
        live = st in ("driven", "input", "bus")
        cc = LINES7[n][2]
        rr(c, x, 584, 119, 62, 9, mix("#201F1E", cc, 0.25 if live else 0), cc if live else LINE, 1.6)
        text(c, x + 60, 610, n, 21, TEXT if live else MUTED, "s", 1, "c")
        text(c, x + 60, 635, st, 20, SUB if live else MUTED, "r", 1, "c")
    w = 0 if T < JOBS7[1]["t"] + 3000 else 1 if T < OFF7 + 2600 else 2
    names = USE7[w]
    dec = {n: hexs(v) if n != "SDA" else v for n, v in D7.items()}
    lanes(c, 50, 672, 1016, T, 5200 if w != 1 else lerp(3000, 1250, seg(t, 8.6, 9.6) * (1 - seg(t, 11.8, 12.4))), [(n, PAD7[n], E7[n], LINES7[n][2], dec.get(n), None, OE7.get(n)) for n in names], 59 if w == 1 else 104, clk=RC)
    panel(c, PX, PY, PW, PH, "RP2350: one chip, three programs", 1, "excerpt, decoded" if t < 18.9 else "excerpt")
    console(c, PX, PY + 46, PW, PH - 46, t, LOG7)
    chrome(c, 7, "Application 2: one chip, three controllers", t)
    captions(c, t, [(0.3, 6.6, "Three devices stay wired. First Cleo is loaded as a UART."), (6.6, 11.7, "Then the same chip is loaded as an SPI controller."),
                    (11.7, 14.4, "Before the next program starts, the SPI pads let go."), (14.4, 18.7, "Then it is an I2C controller. No reset, no power cycle."),
                    (18.7, 21, "The test checks that each device saw its own traffic only.")])


# ================ 8. a new protocol
P8, ST = D["proto"], D["proto"]["steps"]
STEPS8 = [("Copy the template", 0.4), ("Edit", 3.6), ("Assemble", 8.2), ("Test on the simulator", 11.0), ("Test on the RTL", 14.4), ("Load", 19.0), ("Run", 21.6)]
PW8 = {a: v for a, v in P8["words"]}
PL = next(c for c in P8["calls"] if c["fn"] == "load")
M8 = [(19.0, PL["t"] - 200), (19.4, PL["t"]), (20.0, P8["mem"][0][0] - 300), (21.2, P8["mem"][-1][0] + 100), (21.9, PL["end"]), (22.2, PL["end"] + 200), (24, P8["end"])]
E8 = bit(P8["uo"], 0)
B8 = uart(E8, P8["bit"], PL["end"])
assert [v for *_, v in B8] == [0x55, 0xA5, 0x01]
iss8 = [(t, v) for t, v in P8["iss"]]
ISSB = uart(iss8, P8["bit"], 20)
clean = lambda s: re.sub(r"\s{2,}", "  ", re.sub(r"^ *([\d.]+ns) INFO +", r"\1 ", s)).strip()
# the last falling edges: the first start bit of both runs is laid on top of each other
_r = [(t, v) for t, v in P8["rtl"]][-len(iss8) + 1:]
rtl8 = [(0, 1)] + [(t - _r[0][0] + iss8[1][0], v) for t, v in _r]
assert [v for *_, v in uart(rtl8, P8["bit"], 20)] == [v for *_, v in ISSB] and rtl8[1:] == iss8[1:]


def pick(step, *pats):
    # output lines that match, in order
    return [clean(x) for x in ST[step]["out"] if any(re.search(p, x) for p in pats)]


DIFF = ST[3]["out"][next(i for i, x in enumerate(ST[3]["out"]) if x.startswith("@@")):]
ASM8 = {i: re.sub(r"^\w+:\s*", "", code_only_s(s)).strip() for i, s in enumerate([x for x in P8["src"][P8["src"].index(".org ORG") + 1:] if x and not re.match(r"\s+\.", x)])}
LOG8 = [(0.6, "$ " + ST[0]["cmd"], TEXT)] + [(1.4 + 0.2 * i, x, SUB) for i, x in enumerate(ST[0]["out"][:5])] + \
    [(3.8, "$ " + ST[1]["cmd"], TEXT), (5.0, "$ " + ST[2]["cmd"], TEXT), (6.2, "$ " + ST[3]["cmd"], TEXT)] + \
    [(6.6 + 0.12 * i, x, GRN if x[0] == "+" else RED if x[0] == "-" else MUTED) for i, x in enumerate(DIFF)] + \
    [(8.4, "$ " + ST[4]["cmd"], TEXT), (9.4, ST[4]["out"][0], "*" + GRN), (11.2, "$ " + ST[5]["cmd"], TEXT)] + \
    [(12.4 + 0.3 * i, x[:60], "*" + GRN if "passed" in x else SUB) for i, x in enumerate(pick(5, "collected", "test_trial", "passed"))] + \
    [(14.6, "$ " + ST[6]["cmd"], TEXT)] + [(15.8 + 0.5 * i, x, "*" + GRN if "passed" in x else SUB) for i, x in enumerate(pick(6, "Running on Icarus", r"running test_trial", "regression +test_trial.* passed"))] + \
    [(17.4, " ".join(re.search(r"TESTS=\d+ PASS=\d+ FAIL=\d+ SKIP=\d+", " ".join(ST[6]["out"]))[0].split()), "*" + GRN)] + \
    [(18.95, "RP2350: host/jspe.py, calls and memory decoded from the run", "rule")] + rows([x for x in load_log(P8["calls"], P8["mem"], M8, PW8, ASM8, "myproto.bin")] + [(c["t"], 0, "link.send(0, %r)" % bytes(c["args"][1]), TEXT) for c in P8["calls"] if c["fn"] == "send"], M8)


def scene8(c, t):
    now = sum(t >= a for _, a in STEPS8) - 1
    for i, (n, at) in enumerate(STEPS8):
        x, w = 40 + 149 * i, 141
        done, on = i < now, i == now
        cc = ACC if on else GRN if done else LINE
        rr(c, x, PY, w, 74, 10, mix(CARD, cc, 0.22 if on else 0.10 if done else 0), cc, 2.4 if on else 1.4)
        text(c, x + 14, PY + 29, "%d" % (i + 1), 20, cc if on or done else MUTED, "b")
        if done:
            line(c, [(x + w - 32, PY + 22), (x + w - 25, PY + 29), (x + w - 14, PY + 15)], GRN, 3)
        ws = {"Copy the template": "Template", "Test on the simulator": "Test: ISS", "Test on the RTL": "Test: RTL"}.get(n, n)
        text(c, x + 14, PY + 58, ws, 21, TEXT if on or done else MUTED, "m")
    Y, HH = PY + 92, 744
    at = STEPS8[max(now, 0)][1]
    k = seg(t, at, at + 0.35)
    if now <= 0:
        card(c, 40, Y, 1040, HH, k, "new_protocol.py puts your name into four files")
        for i, (f, d) in enumerate((("docs/spec/programs/myproto.s", "the program"), ("docs/spec/programs/myproto_design.md", "the design note"),
                                    ("sw/tests/test_trial_myproto.py", "its test on the simulator"), ("test/test_trial_myproto.py", "its test on the RTL"))):
            q = seg(t, 1.4 + 0.2 * i, 1.8 + 0.2 * i)
            rr(c, 80, Y + 84 + 150 * i, 960, 118, 12, "#201F1E", VIO if i == 0 else LINE, 1.8, q, q)
            text(c, 112, Y + 134 + 150 * i, f, 25, TEXT, "mono", q)
            text(c, 112, Y + 172 + 150 * i, d, 21, SUB, "r", q)
    elif now in (1, 2):
        card(c, 40, Y, 1040, HH, k if now == 1 else 1, "docs/spec/programs/myproto.s", "25 clocks per bit: 2 Mbit/s")
        src = [(i + 1, code_only_s(x)) for i, x in enumerate(P8["src"]) if x and not x.startswith(";")]
        words = {}
        for i, (n, s) in enumerate(src):
            if n > P8["src"].index(".org ORG") + 1 and not re.match(r"\s+\.", s):
                words[n] = len(words)
        for i, (n, s) in enumerate(src):
            y = Y + 74 + 27 * i
            hot = s.startswith(".equ BIT")
            if hot:
                q = seg(t, 5.0, 5.4)
                c.drawRect(skia.Rect.MakeXYWH(42, y - 19, 1036, 26), fill(GRN, 0.25 * q))
                s = s if q > 0.5 else s.replace("25", "50")
            text(c, 62, y, "%d" % n, 20, MUTED, "mono")
            text(c, 112, y, s, 20, TEXT if hot or n in words else SUB, "mono")
            if now == 2 and n in words:
                j = words[n]
                q = seg(t, 9.2 + 0.1 * j, 9.5 + 0.1 * j)
                rr(c, 940, y - 19, 84, 25, 5, "#2B2540", VIO, 1.2, q, q)
                text(c, 982, y, "%04x" % PW8[j], 20, TEXT, "monob", q, "c")
    elif now in (3, 4):
        rtl = now == 4
        card(c, 40, Y, 1040, 380, 1, "uo_out[0], the pad the program drives", "5 bytes, both runs recorded")
        T = lerp(0, iss8[-1][0] + 60, seg(t, 12.0, 13.8) if not rtl else 1)
        end = iss8[-1][0] + 60
        chips(c, 80, Y + 76, 960, 34, hexs(ISSB), 0, end, C_TXD, T, 21)
        wave(c, 80, Y + 126, 960, 60, iss8, 0, end, C_TXD, T, 3)
        text(c, 80, Y + 226, "simulator (ISS)", 21, SUB, "m")
        if rtl:
            q = seg(t, 15.8, 17.2)
            wave(c, 80, Y + 256, 960, 60, rtl8, 0, end, C_TX, q * end, 3)
            text(c, 80, Y + 354, "Verilog (RTL): the bench compares every output pad with the simulator in every clock", 21, SUB, "m", seg(t, 15.0, 15.4))
        card(c, 40, Y + 396, 1040, 348, 1, "What the test checks")
        for i, (s, a) in enumerate((("The bytes that arrive are 55 a5 00 ff 01", 12.6), ("No event to the host, no overrun", 13.0), ("The same traffic on the Verilog, through its host link", 15.8),
                                    ("Every output pad equal to the simulator, on every clock", 17.2))):
            q = seg(t, a, a + 0.3)
            y = Y + 474 + 66 * i
            rr(c, 76, y - 24, 32, 32, 8, "#201F1E", GRN if q else LINE, 1.8)
            if q:
                line(c, [(83, y - 8), (90, y - 1), (101, y - 16)], GRN, 3.2, q)
            text(c, 128, y, s, 23, TEXT if q else MUTED, "m")
    else:
        T = ramp(t, M8)
        rx, tx = [(a, b, v) for a, b, v in P8RX], P8TX
        card(c, 40, Y, 1040, 330)
        c.save()
        c.clipRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(41, Y + 1, 1038, 328), 14, 14), True)
        s = Scene3(c, Cam(**dict(CAM4, scale=11.6, at=(560, Y + 176))))
        board(s, 0, 1, 1, 0, pulses=[(q, C_RX, "rx") for q in on_wire(rx, T)] + [(q, C_TX, "tx") for q in on_wire(tx, T)] or [(-1, C_RX, "rx")], labels=0)
        c.restore()
        card(c, 40, Y + 346, 1040, 128, 1, "Program memory", "%d of 8 words" % sum(m[0] <= T for m in P8["mem"]))
        for tt, a, v in P8["mem"]:
            f = T >= tt
            rr(c, 62 + 124 * a, Y + 396, 114, 56, 8, mix("#201F1E", VIO, 0.3 * f), VIO if f else LINE, 1.5)
            text(c, 119 + 124 * a, Y + 432, "%04x" % v if f else "....", 23, TEXT if f else MUTED, "monob", 1, "c")
        card(c, 40, Y + 490, 1040, 254)
        lanes(c, 50, Y + 530, 1016, T, 1500, [("H_RX", "ui_in[3]", bit([(0, 8)] + P8["ui"], 3), C_RX, hexs(rx)), ("TXD", "uo_out[0]", E8, C_TXD, hexs(B8))], 86)
    panel(c, PX, PY, PW, PH, "PC: your own protocol, then the RP2350 loads it", 1, "excerpt")
    console(c, PX, PY + 46, PW, PH - 46, t, LOG8)
    chrome(c, 8, "Your own protocol", t)
    captions(c, t, [(0.3, 3.4, "The template is a small transmitter that already works, with its tests."), (3.4, 8.0, "Change it to your protocol. Here: twice the bit rate."),
                    (8.0, 14.2, "Assemble it and test it on the simulator."), (14.2, 18.8, "The same test on the Verilog, compared with the simulator on every clock."),
                    (18.8, 24, "Load it like any other program. No new hardware.")])


P8RX = uart(bit([(0, 8)] + P8["ui"], 3), 16)
P8TX = uart(bit(P8["uo"], 4), 16, PL["t"] - 400)

# ================ 1. title, 9. end
def scene1(c, t):
    s = Scene3(c, Cam((40.5, 25.5, 0), 27 + 0.7 * t, at=(1430, 420)))
    k = seg(t, 0.2, 1.4)
    package(s, 0, 12, 1, lambda q: q, k, ghost=0)
    text(c, 120, 400, "Cleo", 150, TEXT, "b", seg(t, 0.2, 0.9))
    text(c, 126, 480, "Semper Mutans, Semper Idem", 48, ACC, "s", seg(t, 0.7, 1.4))
    text(c, 126, 556, "A protocol emulator chip: every protocol is a program.", 32, SUB, "r", seg(t, 1.2, 1.9))
    # one recorded line of each recording, drawn as time passes
    q = seg(t, 1.6, 4.8)
    for i, (n, ed, a, b, cc) in enumerate((("UART", E7["TXD"], 12100, 14700, C_TXD), ("SPI", E7["SCK"], 27050, 27950, AMB), ("I2C", E7["SCL"], 45400, 52000, C_RX))):
        y = 760 + 74 * i
        text(c, 126, y + 30, n, 26, SUB, "m", seg(t, 1.4, 1.8))
        wave(c, 240, y, 1560, 40, ed, a, b, cc, a + (b - a) * q, 3)
    text(c, 126, 1010, "Designed, verified and laid out, not made yet. All signals and logs in this video are recorded in simulation.", 24, MUTED, "r", seg(t, 1.8, 2.4))


def scene9(c, t):
    text(c, W / 2, 330, "Cleo", 110, TEXT, "b", seg(t, 0.1, 0.6), "c")
    text(c, W / 2, 400, "Semper Mutans, Semper Idem", 38, ACC, "s", seg(t, 0.3, 0.8), "c")
    for i, (n, u) in enumerate((("source", "github.com/NotCleo/JS-PE"), ("gallery", "notcleo.github.io/cleo-gallery"), ("start here", "template/README.md"))):
        k, y = seg(t, 0.7 + 0.3 * i, 1.2 + 0.3 * i), 500 + 118 * i
        rr(c, 480, y, 960, 96, 14, CARD, ACC if i == 2 else LINE, 2 if i == 2 else 1.5, k, k)
        text(c, 520, y + 59, n, 28, SUB, "m", k)
        text(c, 720, y + 60, u, 33, TEXT, "mono", k)
    text(c, W / 2, 930, "The chip has not been made. Everything shown is recorded in simulation.", 24, MUTED, "r", seg(t, 1.6, 2.1), "c")


# name -> (function, seconds, still time)
SCENES = {1: (scene1, 6, 5.0), 2: (scene2, 16, 11.0), 3: (scene3, 18, 15.5), 4: (scene4, 24, 14.75), 5: (scene5, 17, 9.4), 6: (scene6, 19, 12.5), 7: (scene7, 21, 13.5),
          8: (scene8, 24, 17.8), 9: (scene9, 5, 3.5)}
