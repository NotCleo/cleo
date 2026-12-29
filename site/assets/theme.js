// Runs before the page is drawn. The theme is the system's, unless the reader chose the other one.
(() => {
  const sys = matchMedia("(prefers-color-scheme: dark)"), KEY = "cleo-theme", root = document.documentElement;
  const saved = () => { try { return localStorage.getItem(KEY); } catch { return null; } };
  const now = () => saved() || (sys.matches ? "dark" : "light");
  // <picture> asks the system, so its dark source is switched by hand
  const pictures = (scope = document) => scope.querySelectorAll("source[media*=prefers-color-scheme], source[data-dark]").forEach(s => {
    s.dataset.dark = 1;
    const m = now() === "dark" ? "all" : "not all";
    if (s.media !== m) s.media = m;
  });
  const apply = () => { root.dataset.theme = now(); pictures(); dispatchEvent(new CustomEvent("themechange", { detail: now() })); };
  root.dataset.theme = now();
  sys.addEventListener("change", apply);
  addEventListener("storage", e => { if (e.key === KEY) apply(); });
  // sources are set while the page is still being read, so that no picture is loaded twice
  const mo = new MutationObserver(ms => { if (ms.some(m => [...m.addedNodes].some(n => n.nodeType === 1))) pictures(); });
  mo.observe(root, { childList: true, subtree: true });
  addEventListener("DOMContentLoaded", () => { mo.disconnect(); pictures(); });
  window.cleoTheme = { now, flip() {
    const next = now() === "dark" ? "light" : "dark";
    try { next === (sys.matches ? "dark" : "light") ? localStorage.removeItem(KEY) : localStorage.setItem(KEY, next); } catch { /* private window */ }
    apply();
  } };
})();
