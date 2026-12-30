#!/usr/bin/env python3
"""Build the whole site into _site/.   build.py [REF]   REF = branch, tag or commit of JS-PE (default: the word in site/REF)

Pages come from JS-PE's Markdown at REF, the gallery from the files of this repository. Run it through ../site.sh, which also checks the result.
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
    d, f = posixpath.split(p)
    return "readme.html" if p == "README.md" else posixpath.join(d, "index.html") if f == "README.md" else p[:-3] + ".html"


def url(target, page):
    """relative address of a site file, seen from another one; folder/index.html is written folder/"""
    path, _, frag = target.partition("#")
    r = posixpath.relpath(path, posixpath.dirname(page) or ".")
    if posixpath.basename(r) == "index.html":
        r = r[:-10] or "./"
    return r + ("#" + frag if frag else "")


class Site:
    def __init__(self, ref):
        self.src, self.sha, self.tag = source(ref)
        self.ref, self.at = ref, ref if self.tag else self.sha     # a branch moves on: its links name the commit
        files = [str(p.relative_to(self.src)) for p in self.src.rglob("*") if p.is_file()]
        self.files = set(files)
        self.dirs = {posixpath.dirname(f) for f in files} | {str(d) for f in files for d in Path(f).parents}
        self.docs = sorted(f for f in files if f.endswith(".md") and not f.startswith(tuple(CFG["skip"])))
        self.arrange()
        self.summaries()

    def arrange(self):
        named = {p for g in GROUPS for _, ps in g["sections"] for p in ps}
        left = [d for d in self.docs if d not in named]
        self.menu = {}
        for g in GROUPS:
            self.menu[g["key"]] = secs = []
            for head, pats in g["sections"]:
                pages = []
                for p in pats:
                    hit = [d for d in left if d.startswith(p[:-1])] if p.endswith("*") else [p] if p in self.docs else []
                    if not hit:
                        print(f"warning: nav.toml names {p}, which is not in JS-PE at {self.ref}")
                    left = [d for d in left if d not in hit]
                    pages += hit
                secs.append((head, pages))
        if left:
            print("warning: not in nav.toml, put at the end of Overview:", *left)
            self.menu["overview"].append(("More", left))
        self.order = [(g["key"], p) for g in GROUPS for _, ps in self.menu[g["key"]] for p in ps]
        self.group = {p: k for k, p in self.order}

    def text(self, p):
        return (self.src / p).read_text()

    def label(self, p):
        h = re.search(r"^# (.+)$", self.text(p), re.M)
        return CFG["labels"].get(p) or re.sub(r"[`*]", "", h[1] if h else p)

    def summaries(self):
        """what the index tables of JS-PE say about a page, else its first sentence"""
        self.about = {}
        for table in ("docs/README.md", "docs/spec/README.md", "files/README.md", "docs/history/README.md", "template/README.md"):
            for row in re.findall(r"^\|(.+)\|$", self.text(table) if table in self.files else "", re.M):
                cells = [c.strip() for c in row.split("|")]
                m = re.match(r"\[[^\]]+\]\(([^)#]+)\)$", cells[0])
                p = m and posixpath.normpath(posixpath.join(posixpath.dirname(table), m[1]))
                if m and p in self.docs:
                    self.about.setdefault(p, self.words(cells[1]))
        for p in self.docs:
            if p not in self.about:
                body = re.sub(r"^(```.*?^```|<!--.*?-->|\|.*?$|#.*?$|\[!.*?$|\[Root README.*?$)", "", self.text(p), flags=re.M | re.S)
                first = next((x for x in (self.words(re.sub(r"^\s*([-*]|\d+\.) ", "", l)) for l in body.splitlines()) if len(x) > 25), "")
                s = re.split(r"(?<=[.:]) ", first)[0].rstrip(":.")
                self.about[p] = s if len(s) < 170 else s[:160].rsplit(" ", 1)[0] + " …"
        for g in GROUPS:
            t = g["nav_summary"]
            g["text"] = t[0].upper() + t[1:]

    @staticmethod
    def words(t):
        t = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", t)
        return re.sub(r"\s+", " ", re.sub(r"[`*]|<[^>]+>", "", t)).strip()

    # links

    def github(self, p, frag=""):
        return f"{REPO}/{'tree' if p in self.dirs else 'blob'}/{self.at}/{p}" + ("#" + frag if frag else "")

    def link(self, href, page, base):
        """href of a document in folder base -> address on the page"""
        m = re.match(re.escape(REPO) + r"/(?:blob|tree)/main/([^#]*)(?:#(.*))?$", href)
        g = re.match(r"https?://notcleo\.github\.io/cleo-gallery/?([^#]*)(?:#(.*))?$", href)
        if g:
            return url((g[1] or "gallery/index.html") + ("#" + g[2] if g[2] else ""), page)
        if m:
            path, frag = m[1].rstrip("/"), m[2] or ""
        elif re.match(r"[a-z][a-z0-9+.-]*:|//|#", href):
            return href
        else:
            path, _, frag = href.partition("#")
            path = posixpath.normpath(posixpath.join(base, path))
        doc = path if path in self.group else posixpath.normpath(path + "/README.md")
        if doc in self.group and not re.match(r"L\d", frag):
            return url(out_path(doc) + ("#" + frag if frag else ""), page)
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

    def shell(self, page, title, body, desc="", cls="", head="", group=None):
        r = lambda t: url(t, page)
        items = "".join(f'<li><a href="{r(g["key"] + "/index.html")}"' + (' aria-current="true"' if g["key"] == group else "") + f'>{g["title"]}</a>'
                        + (self.submenu(g["key"], page) if g["key"] == group else "") + "</li>" for g in GROUPS)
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
<footer class="foot"><p>Built from <a href="{REPO}">NotCleo/JS-PE</a> at {self.stamp()}. Apache-2.0. <a href="{CFG['site_repo']}">How this site is made</a>.</p></footer>
<dialog class="search" aria-label="Search"><form method="dialog"><input type="search" placeholder="Search all pages" aria-label="Search all pages" autocomplete="off" spellcheck="false"><button>Close</button></form><p class="state" role="status"></p><ol></ol></dialog>
<script src="{r('assets/site.js')}" defer></script>
</body>
</html>
"""

    def stamp(self):
        return (f'<a href="{REPO}/tree/{self.ref}"><code>{self.ref}</code></a>' if self.tag else
                f'<a href="{REPO}/tree/{self.sha}"><code>{E(self.ref)}</code> ({self.sha[:7]})</a>')

    def submenu(self, key, page):
        out = ""
        if key == "gallery":
            out = f'<ul><li><a href="{url("gallery/index.html", page)}">Diagrams and waveforms</a></li></ul>'
        for head, pages in self.menu[key]:
            li = "".join(f'<li><a href="{url(out_path(p), page)}"' + (' aria-current="page"' if out_path(p) == page else "") +
                         f">{E(self.label(p))}</a></li>" for p in pages)
            out += (f'<p>{head}</p>' if head else "") + f"<ul>{li}</ul>"
        return out

    def doc(self, i):
        self.used, self.lost = set(), []
        key, p = self.order[i]
        page, base, title = out_path(p), posixpath.dirname(p), self.label(p)
        g = next(g for g in GROUPS if g["key"] == key)
        body, heads = md.Renderer(lambda h: self.link(h, page, base), lambda s: self.image(s, base, page), lambda s: self.size(s, base))(self.text(p))
        if not any(l == 1 for l, _, _ in heads):
            body = f"<h1>{E(title)}</h1>\n" + body
        toc, sub = "", ""
        for l, s, t in [h for h in heads if h[0] in (2, 3)] + [(2, None, "")]:
            a = f'<a href="#{E(s or "")}">{E(t)}</a>'
            if l == 3 and toc:
                sub += f"<li>{a}</li>"
                continue
            toc += (f"<ul>{sub}</ul>" if sub else "") + ("</li>" if toc else "") + (f"<li>{a}" if s else "")
            sub = ""
        n = len([h for h in heads if h[0] in (2, 3)])
        tocs = (f'<aside class="toc" aria-label="On this page"><p>On this page</p><ul>{toc}</ul></aside>',
                f'<details class="toc-small"><summary>On this page</summary><ul>{toc}</ul></details>') if n > 1 else ("", "")
        near = [("prev", "Previous", i - 1), ("next", "Next", i + 1)]
        pager = "".join(f'<a class="{c}" rel="{c}" href="{url(out_path(self.order[j][1]), page)}"><small>{w}</small>{E(self.label(self.order[j][1]))}</a>'
                        for c, w, j in near if 0 <= j < len(self.order))
        weight = ' data-pagefind-weight="0.2"' if p.endswith("prompts.md") else ""
        full = f"""<div class="page"><main id="main">
<p class="crumb"><a href="{url(key + '/index.html', page)}">{g['title']}</a><span>Source: <a href="{self.github(p)}">{p}</a> at {self.stamp()}</span></p>
{tocs[1]}
<article class="md" data-pagefind-body{weight}>
{body}</article>
<nav class="pager" aria-label="Previous and next page">{pager}</nav>
</main>{tocs[0]}</div>"""
        self.write(page, self.shell(page, title, full, self.about[p], "doc", f'<meta data-pagefind-meta="group[content]" content="{g["title"]}">\n', key))
        ids = [s for _, s, _ in heads]
        return page, self.used, self.lost, ids

    def write(self, page, text):
        f = OUT / page
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)

    def groups(self):
        for g in GROUPS:
            key = g["key"]
            if key in ("gallery", "downloads"):
                continue
            page, out = key + "/index.html", ""
            card = lambda p: f'<li><a href="{url(out_path(p), page)}">{E(self.label(p))}</a><span>{E(self.about[p][:1].upper() + self.about[p][1:])}</span></li>'
            if g.get("links"):
                out += '<ul class="steps">' + "".join(f'<li><a href="{self.link(t, page, "")}">{E(n)}</a></li>' for t, n in g["links"]) + "</ul>"
            for head, pages in self.menu[key]:
                out += (f"<h2>{head}</h2>" if head else "") + '<ul class="cards">' + "".join(map(card, pages)) + "</ul>"
            main = self.menu[key][0][1][0]
            secs = [h for h in md.Renderer(lambda h: h, lambda s: s, lambda s: None)(self.text(main))[1] if h[0] == 2]
            if len(secs) > 3 and not g.get("links"):
                out += f"<h2>Sections of {E(self.label(main))}</h2><ul class=\"secs\">" + "".join(
                    f'<li><a href="{url(out_path(main) + "#" + s, page)}">{E(t)}</a></li>' for _, s, t in secs[:40]) + "</ul>"
            self.plain(page, g, out)

    def plain(self, page, g, out):
        near = "".join(f'<li>{w}: ' + ", ".join(f'<a href="{url(k + "/index.html", page)}">{graph.title(GROUPS, k)}</a>' for k in ks) + "</li>" for w, ks in
                       (("Comes from", [x["key"] for x in GROUPS if g["key"] in x["to"]]), ("Leads to", g["to"])) if ks)
        body = f'<div class="page"><main id="main"><div class="md group"><h1>{g["title"]}</h1><p class="lead">{E(g["text"])}.</p>{out}<ul class="near">{near}</ul></div></main></div>'
        self.write(page, self.shell(page, g["title"], body, g["text"], "doc", "", g["key"]))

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
        self.used = {"docs/isa_card.pdf"} & self.files
        local = [("ISA card (PDF)", p, self.src / p) for p in self.used]
        local += [(t, p, ROOT / p) for t, p in (("Demo video, 2:30", "video/cleo_demo.mp4"), ("Teaser of the demo video, 20 s", "video/cleo_demo_teaser.mp4"),
                                                ("Project history, 20 s", "video/cleo_history.mp4"), ("Diagrams, one after the other", "video/cleo_diagrams.mp4"))]
        here = "".join(f'<tr><td><a href="{url(p, page)}">{t}</a></td><td>{mb(f.stat().st_size)}</td></tr>' for t, p, f in local)
        t = '<div class="tw"><table><thead><tr><th>File</th><th>Size</th></tr></thead><tbody>'
        out = (f'<h2>Release</h2><p><a href="{E(rel["html_url"])}">{E(rel["name"])}</a>' + (f', tag <code>{E(rel["tag_name"])}</code>' if rel["tag_name"] else "") + "</p>" +
               (f"{t}{rows}</tbody></table></div>" if rows else "") + f"<h2>Card and videos</h2>{t}{here}</tbody></table></div>"
               f'<h2>Source</h2>{md.code(f"git clone {REPO}" + (f" && cd JS-PE && git checkout {self.ref}" if self.tag else ""), "sh")}'
               f'<p><a href="{REPO}/archive/{self.at}.zip">ZIP of the source at {E(self.ref)}</a></p>')
        self.plain(page, g, out)
        return self.used

    def tagline(self):
        """the bold line under the README's title and motto, else the first paragraph of its intro section"""
        t = self.text("README.md")
        m = (re.search(r"^# .+\n+(?:\*[^*\n]+\*\n+)?\*\*([^\n]+)\*\*$", t, re.M) or
             re.search(r"^## (?:What it is|1\. .*)\n+([A-Za-z][^\n]*(?:\n[^\n]+)*)", t, re.M))
        if not m:
            sys.exit(f"README.md at {self.ref} has no bold line under its title and no intro section with a paragraph: see tagline() in build.py")
        return m[1]

    def cover(self):
        lead = self.tagline()
        lst = "".join(f'<li><a href="{g["key"]}/">{g["title"]}</a><span>{E(g["text"])}</span></li>' for g in GROUPS)
        # old addresses: every #id of the gallery was on this page, so any # that is not of the cover goes on to gallery/
        jump = '<script>if(location.hash.length>1&&!/^#(main|c-)/.test(location.hash))location.replace("gallery/"+location.search+location.hash)</script>\n'
        head = '<link rel="stylesheet" href="assets/cover.css">\n'
        body = f"""<main id="main" class="cover">
<div class="hero"><h1>Cleo</h1><p>{E(self.words(lead))}</p>
<noscript><p class="nojs">Old links that end in <code>#name</code> need JavaScript. Without it, open the <a href="gallery/">gallery</a> and add the part from the # on to its address: <code>gallery/#name</code>.</p></noscript></div>
<div class="map" role="group" aria-label="Map of the project">{graph.svg(GROUPS, "at")}{graph.svg(GROUPS, "atm")}<div class="tip" hidden></div></div>
<section class="list" aria-labelledby="c-pages"><h2 id="c-pages">All pages</h2><ul>{lst}</ul></section>
</main>"""
        self.write("index.html", self.shell("index.html", "", body, self.words(lead), "home", head).replace(
            '<meta charset="utf-8">\n', '<meta charset="utf-8">\n' + jump, 1).replace(
            '<script src="assets/site.js" defer>', '<script src="assets/cover.js" defer></script>\n<script src="assets/site.js" defer>'))
        lost = '<main id="main" class="cover"><div class="hero"><h1>No such page</h1><p>Try the <a href="/cleo-gallery/">start page</a> or the search.</p></div></main>'
        self.write("404.html", self.shell("404.html", "No such page", lost, "", "home").replace('="assets/', '="/cleo-gallery/assets/')
                   .replace('="favicon', '="/cleo-gallery/favicon').replace('href="./"', 'href="/cleo-gallery/"')
                   .replace('<li><a href="', '<li><a href="/cleo-gallery/'))

    def gallery(self):
        page = "gallery/index.html"
        self.used, self.lost = set(), []
        root = lambda u: self.link(u, page, "") if u.startswith("http") else u if u.startswith("#") else "../" + u
        body, records = gallery.build(ROOT, root)
        self.write(page, self.shell(page, "Gallery", f'<div id="main">{body}</div>', self.words(GROUPS[[g["key"] for g in GROUPS].index("gallery")]["text"]),
                                    "gal", '<link rel="stylesheet" href="../assets/gallery.css">\n<script src="../assets/gallery.js" defer></script>\n', "gallery"))
        return records


def copy(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(src, dst)
    except OSError:
        shutil.copyfile(src, dst)


def index(site, records):
    """search index: the documents, and one small page per gallery entry that carries its real address"""
    tmp = ROOT / "build" / "index"
    shutil.rmtree(tmp, ignore_errors=True)
    for _, p in site.order:
        copy(OUT / out_path(p), tmp / out_path(p))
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
    global DOC
    DOC = site.doc
    with multiprocessing.get_context("fork").Pool(min(8, os.cpu_count() or 2)) as pool:
        done = pool.map(run_doc, range(len(site.order)), chunksize=2)
    used, lost = set(site.downloads()), []
    for _, u, l, _ in done:
        used |= u
        lost += l
    site.groups()
    site.cover()
    records = site.gallery()
    lost += site.lost
    for u in used:
        copy(site.src / u, OUT / u)
    index(site, records)
    (OUT / "build.json").write_text(json.dumps({"ref": site.ref, "commit": site.sha, "pages": sorted(d[0] for d in done)}, indent=1))
    for page, href in lost:
        print(f"warning: {page} links to {href}, which is not in JS-PE")
    print(f"{len(done)} documents, {len(GROUPS)} group pages, cover; {len(records)} gallery entries; JS-PE {site.ref} {site.sha[:7]}")


def run_doc(i):
    return DOC(i)


if __name__ == "__main__":
    main()
