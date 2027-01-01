#!/usr/bin/env python3
"""Build the whole site into _site/.   build.py [REF]   REF = branch, tag or commit of JS-PE (default: the word in site/REF)

One page per node of the map, from the documents that nav.toml lists for it (JS-PE's Markdown at REF); the gallery comes from the files of this repository. Run it through ../site.sh, which also checks the result.
JSPE=<folder> uses another clone of JS-PE (default ../JS-PE, cloned when missing; only fetched, never changed). OFFLINE=1 does not fetch.
"""
import html
import io
import json
import multiprocessing
import os
import posixpath
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import tomllib
import urllib.request
from pathlib import Path

import gallery
import graph
import md

SITE = Path(__file__).resolve().parent
ROOT = SITE.parent
OUT = ROOT / "_site"
CFG = tomllib.loads((SITE / "nav.toml").read_text())
REPO, GROUPS, E = CFG["repo"], CFG["group"], html.escape
JSPE = Path(os.environ.get("JSPE", ROOT / "JS-PE"))


def git(*a, cwd=JSPE, text=True):
    return subprocess.run(["git", "-C", str(cwd), *a], check=True, capture_output=True, text=text).stdout


def source(ref):
    """fetch JS-PE and unpack REF -> folder, short name for the pages, ref for links"""
    if not (JSPE / ".git").exists():
        subprocess.run(["git", "clone", "-q", REPO, str(JSPE)], check=True)
    elif not os.environ.get("OFFLINE"):
        subprocess.run(["git", "-C", str(JSPE), "fetch", "-q", "--tags", "origin"], check=True)
    tag = ref in git("tag").split()
    for name in ([f"refs/tags/{ref}"] if tag else [f"origin/{ref}", ref]):
        try:
            sha = git("rev-parse", "--verify", "-q", name + "^{commit}").strip()
            break
        except subprocess.CalledProcessError:
            continue
    else:
        sys.exit(f"JS-PE has no branch, tag or commit {ref}")
    src = ROOT / "build" / "src"
    shutil.rmtree(src, ignore_errors=True)
    src.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(git("archive", sha, text=False))) as t:
        t.extractall(src, filter="data")
    return src, sha, tag


def out_path(p):
    """the page a document had of its own until December 2026; it now sends the reader on"""
    d, f = posixpath.split(p)
    p = posixpath.join(d, re.sub(r"^\d\d_", "", f)) if d == "docs" else p    # they had no numbers then
    return "readme.html" if p == "README.md" else posixpath.join(d, "index.html") if f == "README.md" else p[:-3] + ".html"


def url(target, page):
    """relative address of a site file, seen from another one; folder/index.html is written folder/"""
    path, _, frag = target.partition("#")
    if path == page and frag:
        return "#" + frag
    r = posixpath.relpath(path, posixpath.dirname(page) or ".")
    if posixpath.basename(r) == "index.html":
        r = r[:-10] or "./"
    return r + ("#" + frag if frag else "")


class Piece:
    """one document, or one section of it, on the page of a node"""
    def __init__(self, entry, key):
        self.entry, self.key, self.page = entry, key, key + "/index.html"
        self.path, _, self.sec = entry.partition("#")
        self.moved, self.ids, self.root, self.level = {}, {}, True, 2


class Site:
    def __init__(self, ref):
        self.src, self.sha, self.tag = source(ref)
        self.extra = []                                         # pages of the simulator besides its first one
        self.ref, self.at = ref, ref if self.tag else self.sha     # a branch moves on: its links name the commit
        files = [str(p.relative_to(self.src)) for p in self.src.rglob("*") if p.is_file()]
        self.files = set(files)
        self.dirs = {posixpath.dirname(f) for f in files} | {str(d) for f in files for d in Path(f).parents}
        if "web/sim/build.sh" not in self.files:                # a tag from before the simulator
            GROUPS[:] = [dict(g, to=[t for t in g["to"] if t != "sim"]) for g in GROUPS if g["key"] != "sim"]
        self.docs = sorted(f for f in files if f.endswith(".md") and not f.startswith(tuple(CFG["skip"])))
        self.arrange()

    def arrange(self):
        named = {p for g in GROUPS for p in g["docs"]}
        left, entries = [d for d in self.docs if d not in named], []
        for g in GROUPS:
            for p in g["docs"]:
                hit = [d for d in left if d.startswith(p[:-1])] if p.endswith("*") else [p] if p.split("#")[0] in self.docs else []
                if not hit:
                    print(f"warning: nav.toml names {p}, which is not in JS-PE at {self.ref}")
                left = [d for d in left if d not in hit]
                entries += [(h, g["key"]) for h in hit]
        if left:
            print("warning: not in nav.toml, put at the end of Overview:", *left)
        order = [g["key"] for g in GROUPS]
        self.pieces = [Piece(e, k) for e, k in sorted(entries + [(d, "overview") for d in left], key=lambda e: order.index(e[1]))]
        self.of = {}                                            # document -> its pieces, sections first
        for x in self.pieces:
            self.of.setdefault(x.path, []).append(x)
        for xs in self.of.values():
            xs.sort(key=lambda x: not x.sec)
            for x in xs[:-1]:
                if not xs[-1].sec:
                    xs[-1].moved[x.sec] = f'<p>On its own page: <a href="#{x.sec}">{E(self.label(x))}</a>.</p>'
        self.names = {}

    def text(self, p):
        t = (self.src / p).read_text()
        return re.sub(r"^\[Root README\]\(.*\n", "", t, flags=re.M)    # the line of links at the top of a document: the sidebar does that here

    def label(self, x):
        h = re.search(r"^# (.+)$", self.text(x.path), re.M)
        return CFG["labels"].get(x.entry) or re.sub(r"[`*]", "", h[1] if h else x.path)

    def scan(self, i):
        """the anchors of a piece as its document has them, the first one is its own; and whether it has a title"""
        x = self.pieces[i]
        out, heads = md.Renderer(lambda h: h, lambda s: s, lambda s: None)(self.text(x.path), take=x.sec, moved=x.moved)
        ids = re.findall(r"""<[a-z][^<>]*?\s(?:id|name)="([^"]+)\"""", out)
        titled = bool(x.sec) or bool(re.search(r"^# .", re.sub(r"^```.*?^```", "", self.text(x.path), flags=re.M | re.S), re.M))
        return ([heads[0][1]] if titled else []) + ids, titled

    def place(self, scans, reserved):
        """gives every anchor its name on the page: its own, or with the name of the document in front when an earlier one has it"""
        taken = {}
        for x, (ids, titled) in zip(self.pieces, scans):
            on = taken.setdefault(x.key, {"main", "menu"} | (reserved if x.key == "gallery" else set()))
            pre = md.slug(self.label(x))
            if not titled:
                ids = [None, *ids]
            for i in dict.fromkeys(ids):
                n = base = i if i and i not in on else f"{pre}-{i}" if i else pre
                k = 1
                while n in on:
                    k += 1
                    n = f"{base}-{k}"
                on.add(n)
                x.ids[i] = n
            x.anchor, x.titled = x.ids[ids[0]], titled
            first = next(y for y in self.pieces if y.key == x.key) is x
            title = next(g["title"] for g in GROUPS if g["key"] == x.key)
            if first and self.label(x) == title:                # the page has this title already
                x.root = False
            x.level = (2 if titled else 3) - (not x.root)

    @staticmethod
    def words(t):
        t = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", t)
        return re.sub(r"\s+", " ", re.sub(r"[`*]|<[^>]+>", "", t)).strip()

    # links

    def github(self, p, frag=""):
        return f"{REPO}/{'tree' if p in self.dirs else 'blob'}/{self.at}/{p}" + ("#" + frag if frag else "")

    def where(self, doc, frag=""):
        """address of a document or of an anchor in it: page of the node#name there"""
        for x in self.of[doc]:
            if frag in x.ids if frag else not x.sec or x is self.of[doc][-1]:
                return x.page + "#" + (x.ids[frag] if frag else x.anchor)
        return self.of[doc][-1].page + "#" + frag              # no such anchor: check.py reports it

    def link(self, href, page, base, doc=None):
        """href of a document in folder base -> address on the page"""
        m = re.match(re.escape(REPO) + r"/(?:blob|tree)/main/([^#]*)(?:#(.*))?$", href)
        g = re.match(r"https?://notcleo\.github\.io/cleo(?:-gallery)?(?:/([^#]*))?(?:#(.*))?$", href)
        if g:
            own = next((d for d in self.of if out_path(d) == g[1]), None)
            return url(self.where(own, g[2] or "") if own else (g[1] or ("gallery/index.html" if g[2] else "index.html")) + ("#" + g[2] if g[2] else ""), page)
        if m:
            path, frag = m[1].rstrip("/"), m[2] or ""
        elif doc and href.startswith("#"):
            return url(self.where(doc, href[1:]), page) if len(href) > 1 else href
        elif re.match(r"[a-z][a-z0-9+.-]*:|//|#", href):
            return href
        else:
            path, _, frag = href.partition("#")
            path = posixpath.normpath(posixpath.join(base, path))
        doc = path if path in self.of else posixpath.normpath(path + "/README.md")
        if doc in self.of and not re.match(r"L\d", frag):
            return url(self.where(doc, frag), page)
        if path.endswith(".pdf") and path in self.files:
            self.used.add(path)
            return url(path, page)
        if path not in self.files and path not in self.dirs:
            self.lost.append((page, href))
            if m and self.tag:   # the gallery is newer than the tag: its link stays on main
                return href
        return self.github(path, frag)

    def image(self, src, base, page):
        if re.match(r"[a-z]+:|//", src):
            return src
        path = posixpath.normpath(posixpath.join(base, src.split("?")[0].split("#")[0]))
        (self.used.add(path) if path in self.files else self.lost.append((page, src)))
        return url(path, page)

    def size(self, src, base):
        p = self.src / posixpath.normpath(posixpath.join(base, src))
        if re.match(r"[a-z]+:|//", src) or not p.is_file():
            return None
        b = p.read_bytes()
        if b[:4] == b"\x89PNG":
            return struct.unpack(">II", b[16:24])
        if b[:2] == b"\xff\xd8":
            i = 2
            while not (0xC0 <= b[i + 1] <= 0xC3):
                i += 2 + struct.unpack(">H", b[i + 2:i + 4])[0]
            return struct.unpack(">HH", b[i + 5:i + 9])[::-1]
        root = re.search(rb"<svg[^>]*>", b)[0].decode()
        w, h = (re.search(rf'\s{k}="([\d.]+)(?:px)?"', root) for k in ("width", "height"))
        if w and h:
            return round(float(w[1])), round(float(h[1]))
        v = re.search(r'viewBox="[\d.-]+[ ,]+[\d.-]+[ ,]+([\d.]+)[ ,]+([\d.]+)"', root)
        return (round(float(v[1])), round(float(v[2]))) if v else None

    # pages

    def shell(self, page, title, body, desc="", cls="", head="", group=None, heads=()):
        r = lambda t: url(t, page)
        items = "".join(f'<li><a href="{r(g["key"] + "/index.html")}"' + (' aria-current="page"' if g["key"] == group else "") + f'>{g["title"]}</a>'
                        + (self.outline(heads) if g["key"] == group else "") + "</li>" for g in GROUPS)
        name = f"{title} · Cleo" if title else "Cleo, a programmable protocol emulator chip"
        return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(name)}</title>
<meta name="description" content="{E(desc)}">
<meta name="color-scheme" content="light dark">
<link rel="icon" href="{r('favicon.svg')}" type="image/svg+xml">
<link rel="preload" href="{r('assets/fonts/plex-sans.woff2')}" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{r('assets/site.css')}">
<script src="{r('assets/theme.js')}"></script>
<noscript><link rel="stylesheet" href="{r('assets/nojs.css')}"></noscript>
{head}</head>
<body class="{cls}">
<a class="skip" href="#main">Skip to the text</a>
<header class="top">
<button class="icon menu" type="button" aria-expanded="false" aria-controls="menu"><svg viewBox="0 0 20 20" aria-hidden="true"><path d="M3 5h14M3 10h14M3 15h14"/></svg><span class="sr">Menu</span></button>
<a class="brand" href="{r('index.html')}">Cleo</a>
<button class="find" type="button" aria-haspopup="dialog"><svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="9" cy="9" r="5.5"/><path d="m13 13 4.5 4.5"/></svg><span>Search</span><kbd aria-hidden="true">/</kbd></button>
<button class="icon theme" type="button"><svg class="sun" viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="3.6"/><path d="M10 1.5v2.4M10 16.1v2.4M1.5 10h2.4M16.1 10h2.4M4 4l1.7 1.7M14.3 14.3 16 16M4 16l1.7-1.7M14.3 5.7 16 4"/></svg><svg class="moon" viewBox="0 0 20 20" aria-hidden="true"><path d="M16.5 12A7 7 0 0 1 8 3.5a7 7 0 1 0 8.500 8.500z"/></svg><span class="sr">Change to the other theme</span></button>
<a class="icon" href="{REPO}"><svg viewBox="0 0 20 20" aria-hidden="true"><path d="m7 5-5 5 5 5M13 5l5 5-5 5"/></svg><span class="sr">Source on GitHub</span></a>
</header>
<nav class="side" id="menu" aria-label="Pages"><ul>{items}</ul></nav>
{body}
<dialog class="search" aria-label="Search"><form method="dialog"><input type="search" placeholder="Search all pages" aria-label="Search all pages" autocomplete="off" spellcheck="false"><button>Close</button></form><p class="state" role="status"></p><ol></ol></dialog>
<script src="{r('assets/site.js')}" defer></script>
</body>
</html>
"""

    @staticmethod
    def outline(heads):
        """the headings of the page for the sidebar, three levels"""
        out, depth = "", 1
        for l, i, t in [h for h in heads if h[0] <= 4]:
            l = min(l, depth + 1)
            out += "<ul>" if l > depth else "</li>" + "</ul></li>" * (depth - l)
            out, depth = out + f'<li><a href="#{E(i)}">{E(t)}</a>', l
        return out + "</li></ul>" * (depth - 1)

    def doc(self, i):
        """one piece as html"""
        self.used, self.lost = set(), []
        x = self.pieces[i]
        base = posixpath.dirname(x.path)
        r = md.Renderer(lambda h: self.link(h, x.page, base, x.path), lambda s: self.image(s, base, x.page), lambda s: self.size(s, base))
        body, heads = r(self.text(x.path), lambda i: x.ids.get(i, i), x.sec, x.moved, x.level, x.root)
        label = self.label(x)
        if x.titled and x.root:
            heads[0] = (2, x.anchor, label)
        elif not x.titled and x.root:
            body, heads = f'<h2 id="{x.anchor}">{E(label)}</h2>\n' + body, [(2, x.anchor, label), *heads]
        else:
            body = f'<span id="{x.anchor}"></span>\n' + body
        return body, heads, self.used, self.lost

    def write(self, page, text):
        f = OUT / page
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)

    def nodes(self, done):
        """the page of every node except Gallery and Downloads -> the documents of the gallery's page"""
        weight = lambda x: ' data-pagefind-weight="0.2"' if x.path.endswith("prompts.md") else ""
        gal = None
        for g in GROUPS:
            mine = [(x, *d) for x, d in zip(self.pieces, done) if x.key == g["key"]]
            text = "".join(f'<article class="md">\n{body}</article>\n' for _, body, *_ in mine)
            heads = [h for m in mine for h in m[2]]
            for x, body, *_ in mine:                            # a small page per document, only for the search index
                f = ROOT / "build" / "index" / out_path(x.path).replace(".html", "~" + x.sec + ".html" if x.sec else ".html")
                f.parent.mkdir(parents=True, exist_ok=True)
                title = "" if x.root else f"<h1>{g['title']}</h1>"
                f.write_text(f'<html lang="en"><body data-pagefind-body{weight(x)}><i data-pagefind-meta="title:{E(self.label(x))}"></i><i data-pagefind-meta="group:{g["title"]}"></i>'
                             f'<i data-pagefind-meta="node:{g["key"]}/"></i><i data-pagefind-meta="at:{E(x.anchor)}"></i>{title}{body}</body></html>')
            if g["key"] == "gallery":
                gal = text, heads
            elif g["key"] == "sim":
                self.simulator(g, text, heads)
            elif g["key"] != "downloads":
                self.plain(g, text, heads)
        return gal

    def simulator(self, g, text, heads):
        """sim/: the static files that JS-PE's web/sim/build.sh makes; the part between its <!-- page --> marks goes into the frame of this site"""
        out = OUT / "sim"
        subprocess.run([self.src / "web/sim/build.sh", "-r", out], check=True, env={**os.environ, "JSPE_COMMIT": self.sha[:7]}, stdout=sys.stderr)
        for f in sorted(out.glob("*.html")):
            part = re.search(r"<!-- page -->\n(.*)<!-- /page -->", f.read_text(), re.S)[1]
            name = re.search(r"<title>(.*?)</title>", f.read_text())[1]
            page = f"sim/{f.name}"
            if f.name == "index.html":
                about = f'<div class="page sim-text"><div>\n{text}</div></div>'
            else:
                about, heads = "", []
                self.extra.append(page)
            self.write(page, self.shell(page, html.unescape(name), part + about, g["text"], "wide", '<link rel="stylesheet" href="sim.css">\n', "sim", heads))

    def plain(self, g, out, heads):
        page, i = g["key"] + "/index.html", GROUPS.index(g)
        pager = "".join(f'<a class="{c}" rel="{c}" href="{url(GROUPS[j]["key"] + "/index.html", page)}"><small>{w}</small>{GROUPS[j]["title"]}</a>'
                        for c, w, j in (("prev", "Previous", i - 1), ("next", "Next", i + 1)) if 0 <= j < len(GROUPS))
        body = (f'<div class="page"><main id="main">\n<div class="md"><h1>{g["title"]}</h1></div>\n{out}'
                f'<nav class="pager" aria-label="Previous and next page">{pager}</nav>\n</main></div>')
        self.write(page, self.shell(page, g["title"], body, g["text"], "doc", "", g["key"], heads))

    def old_pages(self):
        """every document had a page of its own: its address, with every #anchor, leads to the place on the page of the node"""
        moved = {}
        for d in self.of:
            page, main = out_path(d), self.of[d][-1]
            to = {i: url(self.where(d, i), page) for x in self.of[d] for i, n in x.ids.items() if i and (n != i or x is not main)}
            moved[page] = {"": url(main.page + ("#" + main.anchor if main.root else ""), page), **to}
        for page, to in CFG["old"].items():
            moved[page] = {"": url(to, page)}
        for page, to in moved.items():
            base = to[""].split("#")[0]
            self.write(page, f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Cleo</title><meta name="robots" content="noindex">
<script>const to={json.dumps(to, separators=(",", ":")).replace("<", "\\u003c")},h=decodeURIComponent(location.hash.slice(1));location.replace(to[h]||{json.dumps(base)}+"#"+h)</script>
<noscript><meta http-equiv="refresh" content="0; url={E(to[""])}"></noscript></head>
<body><p>This text is now at <a href="{E(to[""])}">another address</a>.</p></body></html>
""")
        return moved

    def downloads(self):
        page, g = "downloads/index.html", next(g for g in GROUPS if g["key"] == "downloads")
        req = urllib.request.Request(REPO.replace("github.com", "api.github.com/repos") + "/releases/" + (f"tags/{self.ref}" if self.tag else "latest"),
                                     headers={"User-Agent": "site-build", "Accept": "application/vnd.github+json"})
        if os.environ.get("GITHUB_TOKEN"):
            req.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
        try:
            rel = json.load(urllib.request.urlopen(req, timeout=20))
        except OSError as e:
            print("warning: no release list from GitHub:", e)
            rel = {"name": "Releases", "tag_name": "", "html_url": REPO + "/releases", "assets": []}
        mb = lambda n: f"{n / 1e6:.1f} MB" if n >= 1e6 else f"{n / 1e3:.0f} kB"
        rows = "".join(f'<tr><td><a href="{E(a["browser_download_url"])}">{E(a["name"])}</a></td><td>{mb(a["size"])}</td></tr>' for a in rel["assets"])
        self.used = {"docs/04_isa_card.pdf"} & self.files
        local = [("ISA card (PDF)", p, self.src / p) for p in self.used]
        local += [(t, p, ROOT / p) for t, p in (("Demo video, 2:30", "video/cleo_demo.mp4"), ("Teaser of the demo video, 20 s", "video/cleo_demo_teaser.mp4"),
                                                ("Project history, 20 s", "video/cleo_history.mp4"), ("Diagrams, one after the other", "video/cleo_diagrams.mp4"))]
        here = "".join(f'<tr><td><a href="{url(p, page)}">{t}</a></td><td>{mb(f.stat().st_size)}</td></tr>' for t, p, f in local)
        t = '<div class="tw"><table><thead><tr><th>File</th><th>Size</th></tr></thead><tbody>'
        h2 = lambda i, s: f'<h2 id="{i}">{s}</h2>'
        out = ('<div class="md">' + h2("release", "Release") + f'<p><a href="{E(rel["html_url"])}">{E(rel["name"])}</a>' + (f', tag <code>{E(rel["tag_name"])}</code>' if rel["tag_name"] else "") + "</p>" +
               (f"{t}{rows}</tbody></table></div>" if rows else "") + h2("card-and-videos", "Card and videos") + f"{t}{here}</tbody></table></div>"
               f'{h2("source", "Source")}{md.code(f"git clone {REPO}" + (f" && cd JS-PE && git checkout {self.ref}" if self.tag else ""), "sh")}'
               f'<p><a href="{REPO}/archive/{self.at}.zip">ZIP of the source at {E(self.ref)}</a>. It has no git history: <code>./cleo.sh check</code> leaves out three of its parts there. The full check needs the git clone above.</p></div>\n')
        self.plain(g, out, [(2, "release", "Release"), (2, "card-and-videos", "Card and videos"), (2, "source", "Source")])
        return self.used

    def cover(self):
        home = CFG["home"]
        # old addresses: every #id of the gallery was on this page, so any # that is not of the cover goes on to gallery/
        jump = '<script>if(location.hash.length>1&&!/^#main$/.test(location.hash))location.replace("gallery/"+location.search+location.hash)</script>\n'
        head = '<link rel="stylesheet" href="assets/cover.css">\n'
        body = f"""<main id="main" class="cover">
<div class="hero"><h1>{E(home["title"])}</h1><p class="motto">{E(home["motto"])}</p><p>{E(home["line"])}</p>
<noscript><p class="nojs">Old links that end in <code>#name</code> need JavaScript. Without it, open the <a href="gallery/">gallery</a> and add the part from the # on to its address: <code>gallery/#name</code>.</p></noscript></div>
<div class="map" role="group" aria-label="Map of the project">{graph.svg(GROUPS, "at")}{graph.svg(GROUPS, "atm")}<div class="tip" hidden></div></div>
</main>"""
        self.write("index.html", self.shell("index.html", "", body, home["line"], "home", head).replace(
            '<meta charset="utf-8">\n', '<meta charset="utf-8">\n' + jump, 1).replace(
            '<script src="assets/site.js" defer>', '<script src="assets/cover.js" defer></script>\n<script src="assets/site.js" defer>'))
        lost = '<main id="main" class="cover"><div class="hero"><h1>No such page</h1><p>Try the <a href="/cleo/">start page</a> or the search.</p></div></main>'
        self.write("404.html", self.shell("404.html", "No such page", lost, "", "home").replace('="assets/', '="/cleo/assets/')
                   .replace('="favicon', '="/cleo/favicon').replace('href="./"', 'href="/cleo/"')
                   .replace('<li><a href="', '<li><a href="/cleo/'))

    def steps(self, html_):
        """the step lists of diagrams/README.md, taken out of its html -> {title: list with its anchor}, the html that is left"""
        found = {}
        titles = {html.unescape(t) for t in re.findall(r'"title": "([^"]+)"', (ROOT / "manifest.json").read_text())}

        def one(m):
            title = html.unescape(re.sub(r"<[^>]+>", "", m[2]))
            if title not in titles or "<details" not in m[3]:
                return m[0]
            found[title] = f'<div class="md steps" id="{m[1]}">{re.sub(r"<picture>.*?</picture>", "", m[3], flags=re.S)}</div>'
            return ""
        left = re.sub(r'<h4 id="([^"]+)">(.*?)<a class="perma".*?</h4>\n(.*?)(?=<h[1-4] |</article>)', one, html_, flags=re.S)
        return found, left

    def gallery_ids(self):
        self.used, self.lost = set(), []
        return set(re.findall(r'\sid="([^"]+)"', gallery.build(ROOT, lambda u: u, {})[0]))

    def gallery(self, text, heads):
        page = "gallery/index.html"
        self.used, self.lost = set(), []
        root = lambda u: self.link(u, page, "") if u.startswith("http") else u if u.startswith("#") else "../" + u
        steps, text = self.steps(text)
        n = len(steps)
        body, records, top = gallery.build(ROOT, root, steps)
        if steps:
            sys.exit(f"steps without a picture in the gallery: {list(steps)}")
        print(f"{n} step lists put below their pictures")
        heads = [h for h in heads if f'<h{h[0]} id="{h[1]}"' in text]
        self.write(page, self.shell(page, "Gallery", f'<div class="page"><main id="main">{body}{text}</main></div>', next(g["text"] for g in GROUPS if g["key"] == "gallery"),
                                    "gal", '<link rel="stylesheet" href="../assets/gallery.css">\n<script src="../assets/gallery.js" defer></script>\n', "gallery", top + heads))
        return records


def copy(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(src, dst)
    except OSError:
        shutil.copyfile(src, dst)


def index(records):
    """search index: the documents (written by nodes()), and one small page per gallery entry; each carries its real address"""
    tmp = ROOT / "build" / "index"
    for i, title, text in records:
        f = tmp / "gallery" / f"{i}.html"
        f.parent.mkdir(exist_ok=True)
        f.write_text(f'<html lang="en"><body data-pagefind-body><h1>{E(title)}</h1><p>{E(text)}</p><i data-pagefind-meta="url:gallery/#{E(i)}"></i><i data-pagefind-meta="group:Gallery"></i></body></html>')
    r = subprocess.run([sys.executable, "-m", "pagefind", "--site", str(tmp), "--output-path", str(OUT / "pagefind")], capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stdout + r.stderr)


def main():
    ref = sys.argv[1] if len(sys.argv) > 1 else (SITE / "REF").read_text().strip()
    site = Site(ref)
    shutil.rmtree(OUT, ignore_errors=True)
    # every file of the old site stays at its address; its index.html is now gallery/
    for f in git("ls-files", cwd=ROOT).splitlines():
        if f != "index.html" and not f.startswith(("site/", ".git")) and (ROOT / f).is_file():
            copy(ROOT / f, OUT / f)
    shutil.copytree(SITE / "assets", OUT / "assets")
    shutil.rmtree(ROOT / "build" / "index", ignore_errors=True)
    for g in GROUPS:
        g["text"] = g["nav_summary"][0].upper() + g["nav_summary"][1:]
    global SITE_
    SITE_ = site
    todo, ctx = range(len(site.pieces)), multiprocessing.get_context("fork")
    with ctx.Pool(min(8, os.cpu_count() or 2)) as pool:
        scans = pool.map(run_scan, todo, chunksize=2)
    site.place(scans, site.gallery_ids())
    with ctx.Pool(min(8, os.cpu_count() or 2)) as pool:         # a second pool: its processes know the new names
        done = pool.map(run_doc, todo, chunksize=2)
    used, lost = set(site.downloads()), []
    for x, (_, _, u, l) in zip(site.pieces, done):
        used |= u
        lost += l
    moved = site.old_pages()
    site.cover()
    records = site.gallery(*site.nodes(done))
    lost += site.lost
    for u in used:
        copy(site.src / u, OUT / u)
    if "docs/04_isa_card.pdf" in used:
        copy(site.src / "docs/04_isa_card.pdf", OUT / "docs/isa_card.pdf")    # its address until January 2027
    index(records)
    pages = [g["key"] + "/index.html" for g in GROUPS] + site.extra
    (OUT / "build.json").write_text(json.dumps({"ref": site.ref, "commit": site.sha, "pages": pages, "moved": moved}, indent=1))
    for page, href in lost:
        print(f"warning: {page} links to {href}, which is not in JS-PE")
    print(f"{len(done)} documents on {len(GROUPS)} pages, cover; {len(records)} gallery entries; {len(moved)} old pages that lead on; JS-PE {site.ref} {site.sha[:7]}")


def run_scan(i):
    return SITE_.scan(i)


def run_doc(i):
    return SITE_.doc(i)


if __name__ == "__main__":
    main()
