// The map: a node shows its summary and lights its connections. Without this file the nodes are plain links.
const map = document.querySelector(".map"), tip = map.querySelector(".tip");
const names = Object.fromEntries([...map.querySelectorAll(".at .node")].map(n => [n.dataset.k, n.textContent]));
let current = null;
const show = node => {
  if (node === current) return;
  hide();
  current = node;
  const svg = node.ownerSVGElement, k = node.dataset.k, out = [], from = [];
  svg.classList.add("lit");
  node.classList.add("on");
  for (const w of svg.querySelectorAll(".wire")) {
    const { a, b } = w.dataset;
    if (a !== k && b !== k) continue;
    w.classList.add(a === k ? "out" : "in");
    (a === k ? out : from).push(names[a === k ? b : a]);
    svg.querySelector(`.node[data-k=${a === k ? b : a}]`).classList.add("near");
  }
  tip.replaceChildren(Object.assign(document.createElement("p"), { textContent: node.dataset.t }));
  for (const [c, word, list] of [["in", "Comes from", from], ["out", "Leads to", out]])
    if (list.length) tip.append(Object.assign(document.createElement("p"), { className: c, textContent: `${word} ${list.join(", ")}` }));
  tip.hidden = false;
};
const hide = () => {
  current = null;
  tip.hidden = true;
  map.querySelectorAll(".lit, .on, .near, .in, .out").forEach(e => e.classList.remove("lit", "on", "near", "in", "out"));
};
for (const n of map.querySelectorAll(".node")) {
  n.addEventListener("pointerenter", e => { if (e.pointerType !== "touch") show(n); });
  n.addEventListener("pointerleave", () => { if (document.activeElement !== n) hide(); });
  n.addEventListener("focus", () => { if (n.matches(":focus-visible")) show(n); });
  n.addEventListener("blur", hide);
}
document.addEventListener("keydown", e => { if (e.key === "Escape") hide(); });
