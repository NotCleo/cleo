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
