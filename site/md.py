"""GitHub-flavoured Markdown to HTML: the anchors, tables, alerts and task lists of GitHub, links rewritten by the caller."""
import html
import re
import unicodedata

from markdown_it import MarkdownIt
from markdown_it.token import Token
from mdit_py_plugins.tasklists import tasklists_plugin
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexer import RegexLexer
from pygments.lexers import get_lexer_by_name
from pygments.token import Comment, Keyword, Name, Number, Operator, Punctuation, Text
from pygments.util import ClassNotFound

# HTML that GitHub keeps; any other <word> in the docs is a placeholder such as <id> and is shown as text
TAGS = set("a b br code dd del details div dl dt em h1 h2 h3 h4 h5 h6 hr i img ins kbd li ol p picture pre q s samp small source span "
           "strong sub summary sup table tbody td tfoot th thead tr tt ul var".split())
VOID = {"br", "hr", "img", "source"}
ATTRS = {"id", "name", "href", "src", "srcset", "media", "alt", "title", "width", "height", "align", "colspan", "rowspan", "open", "start"}


class CleoAsm(RegexLexer):
    name, aliases = "Cleo assembler", ["cleo"]
    tokens = {"root": [
        (r";.*", Comment.Single), (r"\s+", Text), (r"^\s*[\w.]+:(?=\s|$)", Name.Label), (r"@\w+", Keyword.Declaration),
        (r"\.\w+", Keyword.Namespace), (r"0x[0-9a-fA-F]+|0b[01]+|\d+", Number), (r"<-|[-+*/%&|^~<>=!#$]+", Operator),
        (r"\b(?:p[0-3]|r[0-7]|out|in|T|P)\b", Name.Variable), (r"[a-z]\w*", Name.Function), (r"\w+", Name), (r".", Punctuation)]}


def slug(text):
    keep = ("L", "M", "Nd", "Pc")                               # letters, marks, digits, underscore: GitHub's rule, a bit unlike Python's \\w
    return "".join(c for c in text.strip().lower() if c in "- " or unicodedata.category(c).startswith(keep)).replace(" ", "-")


class Slugs:
    def __init__(self):
        self.seen = {}

    def __call__(self, text):
        s = base = slug(text)
        while s in self.seen:
            self.seen[base] += 1
            s = f"{base}-{self.seen[base]}"
        self.seen[s] = 0
        return s


def plain(inline):
    return "".join(t.content if t.type in ("text", "code_inline") else " " if t.type == "softbreak" else "" for t in inline.children or [])


def code(text, lang):
    try:
        lexer = CleoAsm() if lang == "asm" else get_lexer_by_name(lang, stripnl=False) if lang and lang != "text" else None
    except ClassNotFound:
        lexer = None
    body = highlight(text, lexer, HtmlFormatter(nowrap=True)) if lexer else html.escape(text, quote=False)
    wrap = " wrap" if max(map(len, text.splitlines() or [""])) > 150 else ""   # prose in a code block (the prompts)
    if lang in ("sh", "bash", "powershell", "python", "yaml", "asm", "verilog"):
        wrap += " can-copy"
    return f'<div class="code{wrap}"><pre><code>{body}</code></pre></div>\n'


class Renderer:
    """link(url) and image(url) return the new address; size(url) the width and height of an image or None."""

    def __init__(self, link, image, size):
        self.link, self.image, self.size = link, image, size
        self.md = MarkdownIt("commonmark", {"html": True, "linkify": True}).enable(["table", "strikethrough", "linkify"]).use(tasklists_plugin)
        self.md.linkify.set({"fuzzy_link": False, "fuzzy_email": False, "fuzzy_ip": False})
        r = self.md.renderer.rules
        r["fence"] = lambda toks, i, *a: code(toks[i].content, toks[i].info.strip().split(" ")[0])
        r["code_block"] = lambda toks, i, *a: code(toks[i].content, "")
        r["table_open"] = lambda *a: '<div class="tw"><table>\n'
        r["table_close"] = lambda *a: "</table></div>\n"
        r["html_block"] = r["html_inline"] = lambda toks, i, *a: self.raw(toks[i].content)
        r["image"] = lambda toks, i, *a: self.img({"src": toks[i].attrs["src"], "alt": plain(toks[i]), "title": toks[i].attrs.get("title")})

    def img(self, at):
        src, at["src"] = at.get("src") or "", self.image(at.get("src") or "")
        wh = self.size(src)
        if wh:
            w = str(at.get("width") or "")
            if w.isdigit():
                wh = (int(w), round(int(w) * wh[1] / wh[0]))
            at.update(width=wh[0], height=wh[1], loading="lazy", decoding="async")
        return "<img" + "".join(f' {k}="{html.escape(str(v))}"' for k, v in at.items() if v is not None) + ">"

    def raw(self, text):
        def tag(m):
            close, name, rest = m[1], m[2].lower(), m[3]
            if name == "input" and "task-list-item-checkbox" in rest:
                done = "checked=" in rest
                return f'<input class="task" type="checkbox" disabled{" checked" if done else ""} aria-label="{"done" if done else "open"}">'
            if name not in TAGS:
                return html.escape(m[0])
            if close:
                return "" if name in VOID else f"</{name}>"
            at = {k.lower(): html.unescape(v1 or v2 or v3 or "") for k, v1, v2, v3 in
                  re.findall(r"""([\w:-]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+)))?""", rest) if k.lower() in ATTRS}
            if name == "img":
                return self.img(at)
            at.update({k: self.name(at[k]) for k in ("id", "name") if at.get(k)})
            if "href" in at:
                at["href"] = self.link(at["href"])
            if "srcset" in at:
                at["srcset"] = self.image(at["srcset"])
            return f"<{name}" + "".join(f' {k}="{html.escape(v)}"' for k, v in at.items()) + ">"
        text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
        return re.sub(r"<(/?)([A-Za-z][\w-]*)((?:[^<>\"']|\"[^\"]*\"|'[^']*')*)>", tag, text)

    def alerts(self, toks):
        for i, t in enumerate(toks):
            if t.type != "blockquote_open" or toks[i + 2].type != "inline":
                continue
            kids = toks[i + 2].children
            m = re.fullmatch(r"\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]", kids[0].content.strip()) if kids else None
            if m:
                t.attrs["class"] = "alert " + m[1].lower()
                del kids[:2]
                kids[:0] = self.md.parseInline(f"**{m[1].capitalize()}**<br>")[0].children

    @staticmethod
    def section(toks, ids, name):
        """first and last + 1 token of the section with this anchor, with the <a id> lines above its heading"""
        def above(i):
            while i and (toks[i - 1].type == "html_block" and re.fullmatch(r"(\s*<a (id|name)=\S+></a>)+\s*", toks[i - 1].content) or
                         toks[i - 1].type == "paragraph_close" and re.fullmatch(r"(\s*<a (id|name)=\S+></a>)+\s*", toks[i - 2].content)):
                i -= 1 if toks[i - 1].type == "html_block" else 3
            return i
        tops = [i for i, t in enumerate(toks) if t.type == "heading_open" and t.level == 0]
        i = next(i for i in tops if ids[i] == name)
        return above(i), i, above(next((j for j in tops if j > i and toks[j].tag <= toks[i].tag), len(toks)))

    def __call__(self, text, name=lambda i: i, take=None, moved={}, level=1, root=True):
        """-> html, headings [(level, id, title)]
        name(id) gives the id on the page. take: only the section with this anchor. moved {anchor: html}: that text stands in place of the section.
        level: heading level of the first heading, the others follow it. root=False leaves the first heading out."""
        self.name = name
        toks, slugs = self.md.parse(text), Slugs()
        self.alerts(toks)
        ids = {i: slugs(plain(toks[i + 1]).strip()) for i, t in enumerate(toks) if t.type == "heading_open"}
        for i, s in ids.items():
            toks[i].attrs["id"] = name(s)
        cut = []
        if take:
            a, _, b = self.section(toks, ids, take)
            cut = [(b, len(toks), None), (0, a, None)]
        for s, instead in moved.items():
            _, h, b = self.section(toks, ids, s)
            cut.append((h + 3, b, instead))
        for a, b, instead in sorted(cut, key=lambda c: c[:2], reverse=True):
            toks[a:b] = [Token("html_block", "", 0, content=instead)] if instead else []
        opens = [i for i, t in enumerate(toks) if t.type == "heading_open"]
        if opens:
            shift = level - int(toks[opens[0]].tag[1])
            if not root:
                del toks[opens[0]:opens[0] + 3]
        heads = []
        for i, t in enumerate(toks):
            if t.type == "heading_open":
                t.tag = f"h{min(6, max(2, int(t.tag[1]) + shift))}"
                heads.append((int(t.tag[1]), t.attrs["id"], plain(toks[i + 1]).strip()))
            elif t.type == "heading_close":
                t.tag, t.meta["perma"] = f"h{heads[-1][0]}", heads[-1]
            for k in t.children or []:
                if k.type == "link_open":
                    k.attrs["href"] = self.link(k.attrs["href"])
        self.md.renderer.rules["heading_close"] = lambda ts, i, *a: \
            f'<a class="perma" href="#{ts[i].meta["perma"][1]}" aria-label="Link to this section" data-pagefind-ignore>#</a></{ts[i].tag}>\n'
        out = self.md.renderer.render(toks, self.md.options, {})
        for _, s, _ in heads:                                   # an <a id> written above a heading of the same name
            out = out.replace(f'<a id="{s}"></a>', "")
        return out, heads
