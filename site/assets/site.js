const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const ROOT = new URL("..", document.currentScript.src).pathname;

// theme
const themeBtn = $(".theme");
const themeName = () => $(".sr", themeBtn).textContent = cleoTheme.now() === "dark" ? "Use the light theme" : "Use the dark theme";
themeBtn.addEventListener("click", cleoTheme.flip);
addEventListener("themechange", themeName);
themeName();

// menu on small screens
const menuBtn = $(".menu"), menu = $("#menu");
const setMenu = open => { document.body.classList.toggle("menu-open", open); menuBtn.setAttribute("aria-expanded", open); };
menuBtn.addEventListener("click", () => { setMenu(!document.body.classList.contains("menu-open")); });
document.addEventListener("click", e => { if (!e.target.closest("#menu, .menu")) setMenu(false); });
menu.addEventListener("click", e => { if (e.target.closest("a")) setMenu(false); });

// copy buttons, and keyboard scrolling where a table or a code block is wider than the page
$$(".can-copy").forEach(c => {
  const b = document.createElement("button");
  b.type = "button"; b.className = "copy"; b.textContent = "Copy";
  b.addEventListener("click", () => navigator.clipboard.writeText($("code", c).textContent).then(() => { b.textContent = "Copied"; setTimeout(() => b.textContent = "Copy", 1500); }, () => { b.textContent = "Not allowed"; }));
  c.append(b);
});
const wide = () => $$(".tw, .tbl, .code pre, #gallery pre").forEach(e => {
  if (e.scrollWidth > e.clientWidth + 1) { e.tabIndex = 0; e.setAttribute("role", "region"); e.setAttribute("aria-label", e.matches(".tw, .tbl") ? "Table, scrolls sideways" : "Code, scrolls sideways"); }
  else { e.removeAttribute("tabindex"); e.removeAttribute("role"); e.removeAttribute("aria-label"); }
});
wide();
addEventListener("resize", wide);

// a target inside a closed <details> is opened
const reveal = () => {
  const t = location.hash.length > 1 && document.getElementById(decodeURIComponent(location.hash.slice(1)));
  if (!t) return;
  let shut = false;
  for (let d = t.closest("details"); d; d = d.parentElement.closest("details")) if (!d.open) shut = d.open = true;
  if (shut) t.scrollIntoView();
};
reveal();
addEventListener("hashchange", reveal);

// sidebar: mark the section that is being read and open its part of the list
const links = new Map($$("a[href^='#']", menu).map(a => [decodeURIComponent(a.hash.slice(1)), a]));
const heads = [...links.keys()].map(id => document.getElementById(id)).filter(Boolean);
if (heads.length) {
  let on = null, due = false;
  const mark = () => {
    due = false;
    let lo = 0, hi = heads.length;
    while (lo < hi) { const m = (lo + hi) >> 1; heads[m].getBoundingClientRect().top < 120 ? lo = m + 1 : hi = m; }
    const a = lo ? links.get(heads[lo - 1].id) : null;
    if (a === on) return;
    $$(".on, .open", menu).forEach(x => x.classList.remove("on", "open"));
    if ((on = a)) {
      a.classList.add("on");
      for (let li = a.closest("li"); li; li = li.parentElement.closest("li")) li.classList.add("open");
      const r = a.getBoundingClientRect(), t = menu.getBoundingClientRect();
      if (r.top < t.top + 40 || r.bottom > t.bottom - 20) menu.scrollTop += r.top - t.top - t.height / 3;
    }
  };
  addEventListener("scroll", () => { if (!due) { due = true; requestAnimationFrame(mark); } }, { passive: true });
  mark();
}

// search: Pagefind's index, loaded when the box is opened
const box = $("dialog.search"), input = $("input", box), list = $("ol", box), state = $(".state", box);
let engine, turn = 0;
const openSearch = () => {
  if (box.open) return;
  setMenu(false);
  box.showModal(); input.select();
  engine ||= import(ROOT + "pagefind/pagefind.js").then(async p => { await p.options({ baseUrl: ROOT, excerptLength: 22 }); await p.init(); return p; })
    .catch(() => { state.textContent = "The search needs the page to be opened over http."; engine = null; });
};
const row = (href, title, where, html) => {
  const li = document.createElement("li"), a = document.createElement("a"), b = document.createElement("b"), s = document.createElement("small"), p = document.createElement("p");
  a.href = href; b.textContent = title; s.textContent = where; p.innerHTML = html;   // html: Pagefind's excerpt, escaped by it except <mark>
  a.append(b, s, p); li.append(a);
  return li;
};
const search = async () => {
  const q = input.value.trim(), mine = ++turn;
  if (!q) { list.replaceChildren(); state.textContent = ""; return; }
  const p = await engine;
  if (!p) return;
  const r = await p.debouncedSearch(q, {}, 120);
  if (!r || mine !== turn) return;
  const hits = await Promise.all(r.results.slice(0, 12).map(x => x.data()));
  if (mine !== turn) return;
  state.textContent = r.results.length ? `${r.results.length} result${r.results.length > 1 ? "s" : ""}` + (r.results.length > 12 ? ", the best 12 shown" : "") : "Nothing found. Try a shorter word.";
  list.replaceChildren(...hits.flatMap(h => {
    if (h.meta.node) {   // a document on the page of its node: the best two sections, else its start
      const top = h.sub_results.filter(s => s.anchor && s.anchor.id !== h.meta.at).sort((a, b) => b.weighted_locations.length - a.weighted_locations.length).slice(0, 2);
      const where = h.meta.group === h.meta.title ? h.meta.group : `${h.meta.group}, ${h.meta.title}`;
      return top.length ? top.map(s => row(`${ROOT}${h.meta.node}#${encodeURIComponent(s.anchor.id)}`, s.title.replace(/#$/, ""), where, s.excerpt)) : [row(`${ROOT}${h.meta.node}#${encodeURIComponent(h.meta.at)}`, h.meta.title, h.meta.group, h.excerpt)];
    }
    if (h.meta.url) return [row(ROOT + h.meta.url, h.meta.title, h.meta.group, h.excerpt)];
    return [row(h.url, h.meta.title, h.meta.group, h.excerpt)];
  }));
};
$(".find").addEventListener("click", openSearch);
input.addEventListener("input", search);
box.addEventListener("click", e => { if (e.target === box || e.target.closest("ol a")) box.close(); });
box.addEventListener("keydown", e => {
  if (e.key === "Enter" && e.target === input) { e.preventDefault(); $("a", list)?.click(); }
  if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return;
  const all = [input, ...$$("a", list)], i = all.indexOf(document.activeElement) + (e.key === "ArrowDown" ? 1 : -1);
  if (all[i]) { e.preventDefault(); all[i].focus(); }
});
document.addEventListener("keydown", e => {
  if (e.key === "Escape") setMenu(false);
  const typing = e.target.closest?.("input, textarea, select, [contenteditable]");
  if ((e.key === "/" && !typing && !e.ctrlKey && !e.metaKey && !e.altKey) || (e.key === "k" && (e.ctrlKey || e.metaKey))) { e.preventDefault(); openSearch(); }
});
