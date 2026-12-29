"""GitHub-flavoured Markdown to HTML: the anchors, tables, alerts and task lists of GitHub, links rewritten by the caller."""
import html
import re
import unicodedata

from markdown_it import MarkdownIt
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

    def __call__(self, text):
        """-> html, headings [(level, slug, text)]"""
        toks, slugs, heads = self.md.parse(text), Slugs(), []
        self.alerts(toks)
        for i, t in enumerate(toks):
            if t.type == "heading_open":
                title = plain(toks[i + 1]).strip()
                t.attrs["id"] = slugs(title)
                heads.append((int(t.tag[1]), t.attrs["id"], title))
            elif t.type == "heading_close":
                t.meta["perma"] = heads[-1]
            for k in t.children or []:
                if k.type == "link_open":
                    k.attrs["href"] = self.link(k.attrs["href"])
        self.md.renderer.rules["heading_close"] = lambda ts, i, *a: \
            f'<a class="perma" href="#{ts[i].meta["perma"][1]}" aria-label="Link to this section" data-pagefind-ignore>#</a></{ts[i].tag}>\n'
        out = self.md.renderer.render(toks, self.md.options, {})
        for _, s, _ in heads:                                   # an <a id> written above a heading of the same name
            out = out.replace(f'<a id="{s}"></a>', "")
        return out, heads
