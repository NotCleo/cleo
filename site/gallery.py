"""The gallery page: sections and texts of ../index.html, pictures of manifest.json, waveforms of waves/*.json, as plain HTML."""
import html
import json
import re

E = html.escape
PROGS = "https://github.com/NotCleo/JS-PE/blob/main/docs/spec/programs/"


def spots(ids):
    return "".join(f'<span id="{E(i)}"></span>' for i in ids)


def strip(s, name):
    dec = sum(r[1] == "d" for r in s["rows"])
    rows = [("Time", 20, "t"), ("Clocks", 20, "t")] + [
        (t, 22 if k == "d" else 20, k + (" tint" if k == "s" and (i - dec) // 3 % 2 else "")) for i, (t, k) in enumerate(s["rows"])]
    names = "".join(f'<div class="{c}" style="height:{h}px;line-height:{h}px">{E(t)}</div>' for t, h, c in rows)
    return (f'<div class="strip" tabindex="0" role="region" aria-label="{E(name)}"><div style="width:{s["w"]}px;height:{s["h"]}px" '
            f'data-src="../{E(s["file"])}"><div class="names">{names}</div></div></div>')


def signal_table(rows):
    out = "".join(f'<tr><td>{E(r["signal"])}' + (f'<small>in {E(r["only"])}</small>' if r["only"] else "") +
                  f'</td><td>{E(r["pin"])}</td><td>{E(r["direction"])}</td><td>{E(r["meaning"])}</td></tr>' for r in rows)
    return f'<div class="tbl"><table class="sig"><thead><tr><th>Signal</th><th>Pin</th><th>Direction</th><th>What it means</th></tr></thead><tbody>{out}</tbody></table></div>'


BACK = '<a href="#index-top" class="back">Back to index</a>'


def picture(d, link):
    src = "".join(f'<a href="{E(link(s["url"]))}">source: {E(s["path"])}</a>' for s in d.get("sources", []))
    out = f'<figure id="{E(d["id"])}"><h3>{E(d["title"])}</h3>'
    if d.get("description"):
        out += f'<p class="desc">{E(d["description"])}</p>'
    if d.get("bullets"):
        out += '<ul class="desc">' + "".join(f"<li>{E(b)}</li>" for b in d["bullets"]) + "</ul>"
    return out + (f'<div class="links">{src}<a href="../{d["light"]}">PNG (light)</a><a href="../{d["dark"]}">PNG (dark)</a>{BACK}</div>'
                  f'<a class="pic" title="Open full size" href="../{d["light"]}" data-light="../{d["light"]}" data-dark="../{d["dark"]}"><picture>'
                  f'<source media="(prefers-color-scheme: dark)" srcset="../{d["dark"]}">'
                  f'<img src="../{d["light"]}" alt="{E(d["title"])}" width="{d["width"]}" height="{d["height"]}" loading="lazy" decoding="async">'
                  f'</picture></a></figure>\n')


def waveforms(waves, signals, link):
    out, index, last = "", [], ""
    for w in waves:
        sg = signals[w["slug"]]
        index.append((sg["id"], w["title"]))
        if w["section"] != last:
            last = w["section"]
            out += f'<p class="lead"><strong>{E(last)}</strong></p>'
        progs = "".join(f'<a href="{E(link(PROGS + p + ".s"))}">program: {E(p)}.s</a>' for p in w["programs"])
        n = sum(bool(p.get("win")) for p in w["panels"])
        out += (f'<figure id="{E(sg["id"])}">{spots(sg["also"])}<h3>{E(w["title"])}</h3><div class="links">{progs}{BACK}</div>'
                f'<p class="desc">{n} mode{"s" if n > 1 else ""}</p>{signal_table(sg["signals"])}')
        for i, p in enumerate(w["panels"]):
            pid, *more = sg["panels"][str(i)]
            out += f'<div class="panel" id="{E(pid)}">{spots(more)}<div class="bar">{E(p["title"])}</div>'
            for s in p["strips"]:
                if s.get("zoom"):
                    px = f'{round(s["px"], 2):g}'
                    out += f'<div class="bar zoom">Edge zoom: clocks {s["at"][0]} to {s["at"][1]} of the panel above, {px} px per clock</div>'
                out += strip(s, p["title"] + (", edge zoom" if s.get("zoom") else ""))
            out += "</div>"
        out += "</figure>\n"
    return out, index


def build(root, link):
    """-> body html, search records [(id, title, text)]"""
    page = (root / "index.html").read_text()
    m = json.loads((root / "manifest.json").read_text())
    waves, signals = (json.loads((root / f"waves/{n}.json").read_text()) for n in ("waves", "signals"))
    fix = lambda t: re.sub(r'(href|src|poster)="([^"]+)"', lambda a: f'{a[1]}="{E(link(html.unescape(a[2])))}"', t)
    header = fix(re.search(r"<header>(.*?)</header>", page, re.S)[1])
    v = m["video"]
    header = header.replace('<p id="meta"></p>', f'<p id="meta">{m["count"]} diagrams. Source: <a href="https://github.com/NotCleo/JS-PE">NotCleo/JS-PE</a>.</p>')
    header = header.replace(" The page follows the light or dark setting of your system.", "")
    header += (f'<div class="video"><video src="../{v["src"]}" poster="../{v["poster"]}" controls preload="none" playsinline></video>'
               f'<p>This video shows {v["diagrams"]} of the diagrams in {v["seconds"]} s. <a href="../{v["src"]}" download="cleo_diagrams.mp4">Download the MP4</a></p></div>')
    items = {s["key"]: s for s in m["sections"]}
    body, index, records = "", "", []
    main = re.search(r'<main id="gallery">(.*?)</main>', page, re.S)[1]
    found = re.findall(r'<section id="([\w-]+)"([^>]*)>(.*?)</section>', main, re.S)
    found += [(k, "", f"<h2>{E(s['title'])}</h2>") for k, s in items.items() if k not in {f[0] for f in found}]
    for key, attrs, inner in found:
        links, extra = [], ""
        if key == "waveforms":
            extra, links = waveforms(waves, signals, link)
            records += [(i, t + " waveforms", " ".join(r["signal"] + " " + r["meaning"] for r in signals[w["slug"]]["signals"]) + " " +
                         " ".join(p["title"] for p in w["panels"])) for (i, t), w in zip(links, waves)]
        elif key in items:
            for d in items[key]["items"]:
                extra += picture(d, link)
                links.append((d["id"], d["title"]))
                records.append((d["id"], d["title"], " ".join([d.get("description", ""), *d.get("bullets", [])]) or d["title"]))
        body += f'<section id="{key}"{attrs}>{fix(inner)}{extra}</section>\n'
        title = re.search(r"<h2>(.*?)</h2>", inner, re.S)[1]
        index += f'<h2><a href="#{key}">{title}</a></h2>'
        if links:
            index += "<ol>" + "".join(f'<li><a href="#{E(i)}">{E(t)}</a></li>' for i, t in links) + "</ol>"
    sub = fix(re.search(r'<p class="sub">(.*?)</p>', page, re.S)[1])
    return (f'<div class="wrap"><header>{header}</header><nav aria-label="Diagram index" id="index-top"><p class="sub">{sub}</p>'
            f'<details id="idx" open><summary>Index of diagrams</summary><div id="index">{index}</div></details></nav>'
            f'<main id="gallery">{body}</main></div>'), records
