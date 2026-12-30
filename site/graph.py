"""The map on the cover: one node per page group, arrows routed like the traces of a board. Places and arrows come from nav.toml."""
import html

E = html.escape
# key: column width, row height, node width, node height, margin
SIZE = {"at": (219, 108, 164, 52, 2), "atm": (184, 78, 152, 46, 24)}
CUT = 12   # length of the 45 degree corners


def title(groups, key):
    return next(g["title"] for g in groups if g["key"] == key)


def chamfer(pts):
    """polyline with cut corners"""
    d = f"M{pts[0][0]:g} {pts[0][1]:g}"
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        for p, sign in ((a, "L"), (c, "L")):
            n = max(abs(p[0] - b[0]), abs(p[1] - b[1]))
            k = min(CUT, n / 2) / n if n else 0
            d += f"{sign}{b[0] + (p[0] - b[0]) * k:g} {b[1] + (p[1] - b[1]) * k:g}"
    return d + f"L{pts[-1][0]:g} {pts[-1][1]:g}"


def route(a, b, w, h, wide, x_max):
    (ax, ay), (bx, by) = a, b
    cx, cy, dx, dy = ax + w / 2, ay + h / 2, bx + w / 2, by + h / 2
    if ay == by:
        s = 1 if bx > ax else -1
        return [(cx + s * w / 2, cy), (dx - s * w / 2, dy)]
    if ax == bx:
        s = 1 if by > ay else -1
        if abs(by - ay) < h * 2.4:
            return [(cx, cy + s * h / 2), (dx, dy - s * h / 2)]
        side = -1 if ax < x_max / 2 else 1                              # past a neighbour: round the outside
        rail = cx + side * (w / 2 + (12 if by > ay else 21))
        return [(cx + side * w / 2, cy + 8 * s), (rail, cy + 8 * s), (rail, dy - 8 * s), (dx + side * w / 2, dy - 8 * s)]
    s = 1 if bx > ax else -1
    if wide and s < 0:                                                  # back to the left: down first, then in from the side
        x, gap, lane = cx - w / 2 + 34, (ay + h + by) / 2, ax - 27
        return [(x, ay + h), (x, gap), (lane, gap), (lane, dy - 11), (dx + w / 2, dy - 11)]
    mid = (cx + s * w / 2 + dx - s * w / 2) / 2
    off = 10 if by > ay else -10
    return [(cx + s * w / 2, cy + off), (mid, cy + off), (mid, dy - (off if not wide else 0)), (dx - s * w / 2, dy - (off if not wide else 0))]


def svg(groups, at):
    cw, rh, w, h, m = SIZE[at]
    pos = {g["key"]: (m + g[at][0] * cw, m + g[at][1] * rh) for g in groups}
    width = m * 2 + w + cw * max(g[at][0] for g in groups)
    height = m * 2 + h + rh * max(g[at][1] for g in groups)
    wires = nodes = ""
    for g in groups:
        for t in g["to"]:
            pts = route(pos[g["key"]], pos[t], w, h, at == "at", width)
            (x0, y0), (x1, y1) = pts[-2:]
            ux, uy = (x1 > x0) - (x1 < x0), (y1 > y0) - (y1 < y0)
            tip = f"M{x1 - 7 * ux - 4.5 * uy:g} {y1 - 7 * uy - 4.5 * ux:g}L{x1:g} {y1:g}L{x1 - 7 * ux + 4.5 * uy:g} {y1 - 7 * uy + 4.5 * ux:g}"
            d = chamfer(pts)
            wires += f'<g class="wire" data-a="{g["key"]}" data-b="{t}"><path d="{d}{tip}"/><path class="run" pathLength="100" d="{d}"/><circle cx="{pts[0][0]:g}" cy="{pts[0][1]:g}" r="3.2"/></g>'
    for g in groups:
        x, y = pos[g["key"]]
        nodes += (f'<a class="node" href="{g["key"]}/" data-k="{g["key"]}" data-t="{E(g["text"])}." aria-label="{E(g["title"])}: {E(g["text"])}">'
                  f'<rect x="{x:g}" y="{y:g}" width="{w}" height="{h}" rx="7"/><text x="{x + w / 2:g}" y="{y + h / 2 + 5:g}">{E(g["title"])}</text></a>')
    return f'<svg class="{at}" viewBox="0 0 {width:g} {height:g}" width="{width:g}" height="{height:g}"><g aria-hidden="true">{wires}</g>{nodes}</svg>'
