#!/usr/bin/env python3
"""Check _site/: every internal link, #anchor, image and script; links to files on GitHub; every old address of the gallery and of the documents. No network.

Old addresses: the links to the gallery in JS-PE (its whole history of links: the built commit), anchors.txt, and every file the old site served.
"""
import html
import html.parser
import json
import multiprocessing
import os
import posixpath
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "_site"
JSPE = Path(os.environ.get("JSPE", ROOT / "JS-PE"))
VOID = "area base br col embed hr img input link meta source track wbr".split()


class Page(html.parser.HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.ids, self.twice, self.links, self.bad, self.stack = set(), [], [], [], []
        self.feed(text)
        self.bad += [f"<{t}> is not closed" for t in self.stack]

    def handle_starttag(self, tag, attrs):
        at = dict(attrs)
        for k in {at.get("id"), at.get("name") if tag == "a" else None} - {None}:
            if k in self.ids:
                self.twice.append(k)
            self.ids.add(k)
        self.links += [at[k] for k in ("href", "src", "poster", "srcset", "data-src", "data-light", "data-dark") if at.get(k) is not None]
        if tag == "img" and "alt" not in at:
            self.bad.append(f"image without alt: {at.get('src')}")
        if tag not in VOID and tag not in ("p", "li", "path", "circle", "rect"):
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if self.stack and self.stack[-1] == tag:
            self.stack.pop()

    def handle_endtag(self, tag):
        if tag in ("p", "li", "path", "circle", "rect"):
            return
        if not self.stack or self.stack[-1] != tag:
            self.bad.append(f"</{tag}> closes {self.stack[-1:] or 'nothing'}")
        if tag in self.stack:
            while self.stack.pop() != tag:
                pass


def read(p):
    pg = Page((OUT / p).read_text())
    return p, pg.ids, pg.twice, pg.links, pg.bad


def git(cwd, *a):
    return subprocess.run(["git", "-C", str(cwd), *a], check=True, capture_output=True, text=True).stdout


def main():
    info = json.loads((OUT / "build.json").read_text())
    pages = [str(p.relative_to(OUT)) for p in OUT.rglob("*.html") if not str(p.relative_to(OUT)).startswith(("pagefind/", "video/"))]
    with multiprocessing.Pool(min(8, os.cpu_count() or 2)) as pool:
        got = {r[0]: r[1:] for r in pool.map(read, pages, chunksize=4)}
    ids = {p: g[0] for p, g in got.items()}
    tree = set(git(JSPE, "ls-tree", "-r", "-t", "--name-only", info["commit"]).splitlines()) | {""}
    err, n, hub, outside = [], 0, 0, set()

    def target(page, link):
        u = urlsplit(link)
        path = u.path.removeprefix("/cleo-gallery/") if u.path.startswith("/cleo-gallery/") else posixpath.join(posixpath.dirname(page), unquote(u.path)) if u.path else page
        path = posixpath.normpath(path) if path else "."
        if (OUT / path).is_dir():
            path = posixpath.normpath(posixpath.join(path, "index.html"))
        if path.startswith("..") or not (OUT / path).is_file():
            return "no such file"
        if u.fragment and path in ids and unquote(u.fragment) not in ids[path]:
            return "no such anchor"

    for page, (_, twice, links, bad) in got.items():
        err += [f"{page}: id {i} is used twice" for i in twice] + [f"{page}: {b}" for b in bad]
        for l in links:
            m = re.match(r"https://github\.com/NotCleo/JS-PE/(?:blob|tree)/([^/#]+)/?([^#?]*)", l)
            if m and m[1] in (info["ref"], info["commit"]):
                hub += 1
                if unquote(m[2]).rstrip("/") not in tree:
                    err.append(f"{page}: {l}: not in JS-PE")
            elif re.match(r"[a-z][a-z0-9+.-]*:", l):
                outside.add(l)
            else:
                n += 1
                why = target(page, l)
                if why:
                    err.append(f"{page}: {l}: {why}")
    for page in info["pages"]:
        if page not in got:
            err.append(f"{page} was not written")
            continue
        text = (OUT / page).read_text()
        side = re.search(r'<nav class="side".*?</nav>', text, re.S)[0]
        err += [f"{page}: the sidebar names {i}, which is not on the page" for i in re.findall(r'href="#([^"]+)"', side) if html.unescape(i) not in ids[page]]
        if side.count("aria-current") != 1:
            err.append(f"{page}: the sidebar does not mark the page")
    # a page is made of the nodes and nothing else: every other .html leads on, or is the cover or the error page
    err += [f"{p}: not a page of the map" for p in got if p not in info["pages"] and p not in info["moved"] and p not in ("index.html", "404.html")]
    for page, to in info["moved"].items():
        for name, t in to.items():
            why = target(page, t)
            if why:
                err.append(f"old page {page}#{name} leads to {t}: {why}")
    for page in got:
        for old_text in (r"Built from <a", r"Source: <a[^>]*>docs/[^<]*</a> at ", r"How this site is made", r"One small chip that becomes"):
            if page != "ai/index.html" and re.search(old_text, (OUT / page).read_text()):    # ai/ has the prompts as they were typed
                err.append(f"{page} has the text: {old_text}")

    # old addresses
    old = set(re.findall(r"cleo-gallery/?([^\s\"'<>)`|\]]*)", "\n".join(re.findall(r"https?://notcleo\.github\.io/cleo-gallery[^\s\"'<>)`|\]]*",
              git(JSPE, "grep", "-hIE", r"notcleo\.github\.io/cleo-gallery", info["commit"])))))
    jspe = {o.rstrip(".,;:") for o in old if not o.endswith("-")}   # "-": the start of an address in a script
    listed = {"#" + l.split("\t")[0] for l in (ROOT / "anchors.txt").read_text().splitlines() if l and not l.startswith("#")}
    cover, miss = ids["index.html"], []
    for o in jspe | listed:
        path, _, frag = o.partition("#")
        if path in info["moved"]:
            ok = target(path, info["moved"][path].get(frag) or info["moved"][path][""].split("#")[0] + "#" + frag) is None
        elif path:
            ok = target("index.html", o) is None
        else:
            ok = not frag or frag in ids["gallery/index.html"] and frag not in cover
        if not ok:
            miss.append(o)
    served = [f for f in git(ROOT, "ls-files").splitlines() if not f.startswith(("site/", ".git", "site.sh"))]
    gone = [f for f in served if not (OUT / f).is_file()]
    err += [f"old address /{m} does not work" for m in miss] + [f"old file /{f} is gone" for f in gone]

    print(f"{len(pages)} pages; {n} internal links, {hub} links to files of JS-PE, {len(outside)} other addresses (not opened)")
    print(f"old addresses: {len(jspe)} used by JS-PE, {len(listed)} in anchors.txt, {len(served)} files: {len(miss) + len(gone)} fail")
    print("\n".join(err[:60]) + f"\n{len(err)} errors" if err else "no errors")
    (ROOT / "build" / "outside.txt").write_text("\n".join(sorted(outside)))
    sys.exit(bool(err))


if __name__ == "__main__":
    main()
