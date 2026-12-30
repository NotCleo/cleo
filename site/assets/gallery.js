// Waveforms are loaded when they come near the screen; the names stay on the left while a panel scrolls.
const load = new IntersectionObserver(es => es.filter(e => e.isIntersecting).forEach(({ target }) => {
  load.unobserve(target);
  fetch(target.dataset.src).then(r => { if (!r.ok) throw new Error(r.status); return r.text(); })
    .then(t => target.insertAdjacentHTML("beforeend", t))
    .catch(x => target.append(Object.assign(document.createElement("p"), { className: "note", textContent: `Could not load the waveform (${x.message}).` })));
}), { rootMargin: "800px 0px" });
document.querySelectorAll(".strip > div").forEach(d => load.observe(d));

// a click opens the picture in the theme of the page
const fit = () => document.querySelectorAll("a.pic").forEach(a => { a.href = cleoTheme.now() === "dark" ? a.dataset.dark : a.dataset.light; });
fit();
addEventListener("themechange", fit);

// index: folded on small screens, marks the entry on the screen
const idx = document.getElementById("idx"), narrow = matchMedia("(max-width: 860px)");
const fold = () => { idx.open = !narrow.matches; };
fold();
narrow.addEventListener("change", fold);
idx.addEventListener("click", e => { if (e.target.closest("a") && narrow.matches) idx.open = false; });
document.getElementById("gallery").addEventListener("click", e => { if (e.target.closest("a.back")) idx.open = true; });
const links = new Map([...idx.querySelectorAll("li a")].map(a => [a.hash.slice(1), a])), figs = [...document.querySelectorAll("figure")], seen = new Set();
const io = new IntersectionObserver(es => {
  for (const e of es) e.isIntersecting ? seen.add(e.target.id) : seen.delete(e.target.id);
  const first = figs.find(f => seen.has(f.id));
  links.forEach((a, id) => a.classList.toggle("on", !!first && id === first.id));
}, { rootMargin: "-10% 0px -60% 0px" });
figs.forEach(f => io.observe(f));
