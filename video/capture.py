# Records what the demo video shows: real tool output and simulated pads of JS-PE, as JSON in video/data/.
#   env -u PYTHONPATH PYTHONDONTWRITEBYTECODE=1 <JS-PE>/.venv/bin/python video/capture.py <JS-PE> <job> [<work dir>]
# jobs: asm, board (uart echo script on the simulated board), i2c (sensor scenario), reload (use-case test), proto (work dir =
# a throw-away clone of JS-PE, where the template files are written). Nothing is written into JS-PE.
import json
import os
import re
import runpy
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT, JOB = os.path.abspath(sys.argv[1]), sys.argv[2]
WORK = os.path.abspath(sys.argv[3]) if len(sys.argv) > 3 else None
SIM = WORK or ROOT                                   # proto: the simulator of the clone, next to its new files
for p in ("sw/tests", "sw", "host"):
    sys.path.insert(0, os.path.join(SIM, p))
TMP = tempfile.mkdtemp(prefix="cleo-video-")
PROG = "docs/spec/programs/"


def save(name, d):
    p = os.path.join(HERE, "data", name + ".json")
    s = json.dumps(d, separators=(",", ":"))
    assert os.path.expanduser("~") not in s and TMP not in s, "a local path in " + name
    with open(p, "w") as f:
        f.write(s + "\n")
    print(name, len(s), "bytes")


def sh(cmd, cwd, shown=None, env=None):
    # one command as a reader would type it, with its output lines
    t = time.time()
    e = {**os.environ, "PATH": os.path.dirname(sys.executable) + ":" + os.environ["PATH"], **(env or {})}
    r = subprocess.run(cmd, shell=True, cwd=cwd, env=e, capture_output=True, text=True)
    out = [x for x in (r.stdout + r.stderr).replace(TMP + "/", "").splitlines() if os.path.expanduser("~") not in x]   # pytest's header has local paths
    return dict(cmd=shown or cmd, out=out, rc=r.returncode, s=round(time.time() - t, 1))


def asm():
    d = dict(one=sh("python3 sw/jspe_asm.py %suart_tx.s -o %s/uart_tx" % (PROG, TMP), ROOT, "python3 sw/jspe_asm.py %suart_tx.s -o uart_tx" % PROG))
    d["lst"] = open(TMP + "/uart_tx.lst").read().splitlines()
    c = "python3 sw/jspe_asm.py -D CLK_HZ=50000000 -D BAUD=500000 -D uart_rx.s:RXPIN=1 %suart_tx.s %suart_rx.s -o %suart"
    d["echo"] = sh(c % (PROG, PROG, TMP + "/"), ROOT, c % (PROG, PROG, ""))
    d["echo_lst"] = open(TMP + "/uart.lst").read().splitlines()
    d["src"] = open(os.path.join(ROOT, PROG, "uart_tx.s")).read().splitlines()
    assert d["one"]["rc"] == 0 and d["echo"]["rc"] == 0
    save("asm", d)


class Rec:
    # call trace of host/jspe.py's Link, link pins, chip pads and program memory on the clock of the simulated chip
    OPS = ("sync", "set_rate", "load", "_retire", "op", "wrreg", "rdreg", "wrmem", "rdmem", "send", "recv", "sent")

    def __init__(self, w, chip, words, jspe):
        self.w, self.chip, self.log, self.ui, self.mem, self.uio = w, chip, [], [], [], []
        self.want, self.depth = dict(words), 0
        self.pins = w.pins
        w.pins = self.see
        w.on_clk = self.clk
        for n in self.OPS:
            self.wrap(jspe.Link, n)

    def t(self):
        return self.w.cycle // self.w.ratio

    def pads(self):
        # pad_trace counts from the reset release; same clock as t() here
        off = self.t() - self.chip.cycle
        return [[t + off, *x] for t, *x in self.chip.pad_trace]

    def wrap(self, cls, n):
        f = getattr(cls, n)
        rec = self

        def g(k, *a, **kw):
            i = len(rec.log)
            args = [os.path.basename(x) if isinstance(x, str) else list(x) if isinstance(x, (bytes, bytearray, tuple)) else x for x in a
                    if isinstance(x, (int, str, bytes, bytearray, tuple, list))]
            rec.log.append(dict(t=rec.t(), d=rec.depth, fn=n, args=args))
            rec.depth += 1
            try:
                r = f(k, *a, **kw)
            finally:
                rec.depth -= 1
            rec.log[i]["end"] = rec.t()
            if isinstance(r, (int, bytes, tuple)):
                rec.log[i]["ret"] = list(r) if not isinstance(r, int) else r
            return r
        setattr(cls, n, g)

    def see(self, c, ui, uio):
        if self.pins:
            ui, uio = self.pins(c, ui, uio)
        if not self.ui or self.ui[-1][1:] != [ui, uio]:
            self.ui.append([self.t(), ui, uio])
        return ui, uio

    def clk(self, c):
        for a, v in list(self.want.items()):
            if c.mem[a] == v:
                self.mem.append([self.t(), a, v])
                del self.want[a]


def board():
    # as sw/tests/test_demo_board.py does it, with the script's own lines and prints on the simulated clock
    import fake_rp2
    from harness import assemble
    from jspe_iss import Chip
    path = os.path.join(ROOT, "host/examples/tt_demoboard/cleo_uart_echo.py")
    src = open(path).read().splitlines()
    img = assemble([os.path.join(ROOT, PROG, p) for p in ("uart_tx.s", "uart_rx.s")],
                   {"CLK_HZ": "50000000", "BAUD": "500000", "uart_rx.s:RXPIN": "1"})
    open(TMP + "/uart.bin", "wb").write(img.bin_bytes())
    chip = Chip(direct=False)
    chip.mem = [0xDEAD] * len(chip.mem)
    w, _, mods = fake_rp2.install_board(chip, 50_000_000, pl011=True, ratio=2)
    rec = Rec(w, chip, img.words, mods["jspe"])
    sys.modules["time"] = w.time
    os.chdir(TMP)
    lines, prints = [], []

    def tracer(fr, ev, arg):
        if fr.f_code.co_filename != path or fr.f_code.co_name != "<module>":
            return None
        if ev == "line":
            lines.append([rec.t(), fr.f_lineno])
        return tracer
    import builtins
    real = builtins.print

    def pr(*a, **k):
        prints.append([rec.t(), " ".join(str(x) for x in a)])
    builtins.print = pr
    sys.settrace(tracer)
    try:
        runpy.run_path(path)
    finally:
        sys.settrace(None)
        builtins.print = real
        sys.modules["time"] = time
    assert prints[-1][1] == "events [] notices []" and not rec.want, prints
    pads = [[t, uo] for t, uo, *_ in rec.pads()]
    src = ["" if "shuttle" in x else x for x in src]        # the project-select line: the chip is on no board yet
    save("board", dict(clk=50_000_000, script=os.path.basename(path), src=src, lines=lines, prints=prints, calls=rec.log,
                       words=sorted(img.words.items()), mem=rec.mem, ui=[[t, u] for t, u, _ in rec.ui], uo=pads, end=rec.t()))


def i2c():
    import scenario as S
    p = os.path.join(ROOT, "scenarios/i2c_sensor_stretch.yaml")
    bus, reads, m = [], [], S.I2cCtrlPartner
    obs = m.observe

    def observe(self, t, ui, uio):
        n = len(self.m.read)
        obs(self, t, ui, uio)
        v = [S._level(self.key(0), ui, uio), S._level(self.key(1), ui, uio)]
        if not bus or bus[-1][1:3] != v:
            bus.append([t, *v, self.c.uio_oe if hasattr(self, "c") else 0])
        if len(self.m.read) > n:
            reads.append([t, self.m.read[-1]])
    m.observe = observe
    scn = S.load(p)
    img, _ = S.check(scn)
    res, r = S.run_iss(scn, img)
    ok, text = S.report(scn["name"], res)
    assert ok, text
    t0, c = r.t0, r.c
    save("i2c", dict(clk=50_000_000, cmd="make scenario S=scenarios/i2c_sensor_stretch.yaml", yaml=open(p).read().splitlines(), t0=t0,
                     bus=[[t - t0, a, b] for t, a, b, _ in bus], oe=[[t - t0, oe >> 5 & 3] for t, _, _, oe in c.pad_trace],
                     host=[[t - t0, v] for t, v in c.host_out[0]], reads=[[t - t0, v] for t, v in reads], report=text.splitlines(),
                     words=len(img.words), end=c.cycle - t0))


def reload():
    # test_usecases.py test_controller_reload_without_reset, order uart, spi, i2c, recorded
    import pathlib
    import test_usecases as T
    import usecase_models as U
    c, w, k, dev = T.system()
    rec = Rec(w, c, {}, sys.modules[type(k).__module__])
    jobs = []
    for name in ("uart", "spi", "i2c"):
        a = rec.t()
        img = T.image(name)
        before, after = T.talk(w, k, dev, name, pathlib.Path(TMP))
        U.check_alone(name, before, after)
        jobs.append(dict(name=name, t=a, end=rec.t(), files=U.JOBS[name][0], words=len(img.words), out=U.JOBS[name][3], back=U.JOBS[name][4],
                         pads=sorted(T.enabled(c)), seen=repr(after[4]) if name == "i2c" else None))
    v = sh("python3 -m pytest -v -p no:cacheprovider sw/tests/test_usecases.py -k 'test_controller_reload_without_reset and order0'", ROOT,
           env=dict(PYTHONDONTWRITEBYTECODE="1"))
    save("reload", dict(clk=48_000_000, jobs=jobs, calls=rec.log, ui=rec.ui, pads=rec.pads(), test=v, end=rec.t()))


def proto():
    J = WORK
    steps = [sh("python3 sw/trial/new_protocol.py --dry myproto", J)]
    f, a, b = PROG + "myproto.s", "sw/tests/test_trial_myproto.py", "test/test_trial_myproto.py"
    steps.append(sh("sed -i 's/BIT,  50 /BIT,  25 /; s/BIT (50)/BIT (25)/; s/1 Mbit/2 Mbit/' %s" % f, J))
    steps.append(sh("sed -i 's/^BIT = 50/BIT = 25/' %s %s" % (a, b), J))
    steps.append(sh("git diff --no-index -U0 sw/trial/template/prog.s %s" % f, J))
    steps.append(sh("python3 sw/jspe_asm.py %s -o %s/myproto" % (f, TMP), J, "python3 sw/jspe_asm.py %s -o myproto" % f))
    steps.append(sh("JSPE_LINT=error python3 -m pytest %s" % a, J))
    steps.append(sh("make -C test COCOTB_TEST_MODULES=test_trial_myproto && python3 -m cocotb_tools.check_results test/results.xml", J))
    for s in steps:
        s["out"] = [x.replace(J, ".") for x in s["out"]]
        print(s["rc"], s["s"], s["cmd"], *s["out"][-6:], sep="\n   ")
    assert all(s["rc"] == 0 for i, s in enumerate(steps) if i != 3)
    # the pad of the ISS test above; the RTL test sends the same bytes and compares every pad with the ISS
    import test_trial_myproto as M
    data = [0x55, 0xA5, 0x00, 0xFF, 0x01]
    iss = M.run(data, 10 * M.BIT * len(data) + 400)[1]
    assert iss.frames() == data
    # uo_out[0] of the RTL run itself, from the bench's wave file, in clocks of 20 ns
    vcd = subprocess.run(["fst2vcd", os.path.join(J, "test/tb.fst")], capture_output=True, text=True, check=True).stdout
    key = re.search(r"\$var \w+ 8 (\S+) uo_out ", vcd)[1]
    unit = {"1ps": 1e-3, "1ns": 1}[re.sub(r"\s", "", re.search(r"\$timescale(.*?)\$end", vcd, re.S)[1])]
    rtl, now = [], 0
    for x in vcd[vcd.index("$enddefinitions"):].splitlines():
        if x[:1] == "#":
            now = int(x[1:]) * unit
        elif x[:1] == "b" and x.split()[1:] == [key]:
            b = x.split()[0][-1]
            if b in "01" and (not rtl or rtl[-1][1] != int(b)):
                rtl.append([round(now / 20), int(b)])
    # the load on the simulated board, then three bytes
    from harness import assemble
    from test_uart_link import world
    c, w, k = world(ui=lambda c: 0x80, clk=50_000_000)
    img = assemble([os.path.join(J, f)], {})
    c.mem = [0xDEAD] * len(c.mem)
    rec = Rec(w, c, img.words, sys.modules[type(k).__module__])
    k.sync()
    k.load(TMP + "/myproto.bin")
    k.send(0, b"\x55\xa5\x01")
    w.run(4000)
    save("proto", dict(clk=50_000_000, steps=steps, src=open(os.path.join(J, f)).read().splitlines(), calls=rec.log, mem=rec.mem, uo=[[t, u] for t, u, *_ in rec.pads()],
                       words=sorted(img.words.items()), ui=[[t, u] for t, u, _ in rec.ui], iss=iss.edges, rtl=rtl[-40:], bit=M.BIT, end=rec.t()))


{"asm": asm, "board": board, "i2c": i2c, "reload": reload, "proto": proto}[JOB]()
