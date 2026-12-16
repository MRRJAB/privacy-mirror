const demo = await (await fetch("demo.json")).json();
const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...children) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
};
const NAMES = { IBAN: "IBAN", API_KEY: "API key", EMAIL: "E-mail address", PHONE: "Phone number" };
const name = (c) => NAMES[c] ?? c[0] + c.slice(1).toLowerCase().replaceAll("_", " ");
const color = (severity) => `var(--${severity.toLowerCase()})`;

$("date").textContent = demo.recorded;
const pages = location.hostname.match(/^([^.]+)\.github\.io$/);
if (pages) {
  $("repo").href = `https://github.com/${pages[1]}/${location.pathname.split("/")[1]}`;
  $("repo").hidden = false;
}

function compare(s) {
  const root = el("div", { className: "compare" });
  root.dir = "ltr";
  root.style.setProperty("--at", "45%");
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", `0 0 ${s.width} ${s.height}`);
  svg.setAttribute("class", "boxes");
  for (const d of s.detections) {
    const r = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    ["x", "y", "width", "height"].forEach((k, i) => r.setAttribute(k, d.box[i]));
    r.setAttribute("rx", 2);
    r.setAttribute("style", `fill:${color(d.severity)};fill-opacity:.16;stroke:${color(d.severity)};stroke-width:1.6`);
    svg.append(r);
  }
  const slider = el("input", { type: "range", min: 0, max: 100, value: 45, ariaLabel: "Compare the original and the protected picture" });
  slider.addEventListener("input", () => root.style.setProperty("--at", `${slider.value}%`));
  root.append(el("img", { src: `media/${s.id}-after.png`, alt: "Protected picture", width: s.width, height: s.height, style: "height:auto" }),
    el("img", { src: `media/${s.id}-before.png`, alt: "Original synthetic picture", className: "before" }), svg, el("i"), slider);
  return [el("header", {}, el("span", {}, "Original on the left, protected on the right"), el("span", { className: "muted" }, "Drag to compare")), root];
}

function toggled(labels, render) {
  const body = el("div");
  const buttons = labels.map((label, i) => {
    const b = el("button", { className: "button", type: "button", textContent: label });
    b.addEventListener("click", () => show(i));
    return b;
  });
  const show = (i) => {
    buttons.forEach((b, j) => b.setAttribute("aria-pressed", String(i === j)));
    body.replaceChildren(render(i));
  };
  show(0);
  return [el("header", {}, el("span", { className: "actions" }, buttons[0], " ", buttons[1])), body];
}

const video = (s) => toggled(["Original", "Protected"], (i) =>
  el("video", { src: `media/${s.id}-${i ? "after" : "before"}.mp4`, controls: true, muted: true, loop: true, autoplay: !matchMedia("(prefers-reduced-motion: reduce)").matches, playsInline: true }));

const prompt = (s) => toggled(["Original", "Protected"], (i) => {
  if (i) return el("pre", { textContent: s.protected });
  const chars = Array.from(s.text); // ranges are counted in code points
  const pre = el("pre");
  let at = 0;
  for (const d of [...s.detections].sort((a, b) => a.range[0] - b.range[0])) {
    const m = el("mark", { textContent: chars.slice(...d.range).join("") });
    m.style.setProperty("--c", color(d.severity));
    pre.append(chars.slice(at, d.range[0]).join(""), m);
    at = d.range[1];
  }
  pre.append(chars.slice(at).join(""));
  return pre;
});

function show(index) {
  const s = demo.scenes[index];
  [...$("tabs").children].forEach((b, i) => { b.ariaSelected = String(i === index); b.tabIndex = i === index ? 0 : -1; });
  const score = el("div", { className: "score" }, el("div", {}, el("b", { textContent: s.before }), el("span", { textContent: "exposure before" })));
  if (s.after !== undefined) score.append(el("div", {}, el("b", { textContent: s.after }), el("span", { textContent: "after masking" })));
  else score.append(el("div", {}, el("b", { textContent: s.frames }), el("span", { textContent: "frames checked" })));
  const groups = Object.values(Object.groupBy(s.detections, (d) => d.category + d.severity));
  const list = el("ul", { className: "list" }, ...groups.map((g) => {
    const [d] = g;
    const li = el("li", {}, g.length > 1 ? `${name(d.category)} × ${g.length}` : name(d.category), el("small", { textContent: name(d.severity) }), el("em", { textContent: d.explanation }));
    li.style.setProperty("--c", color(d.severity));
    return li;
  }), ...s.checks.map((c) => el("li", {}, `${c.status === "pass" ? "✓" : "!"} ${c.detail}`)));
  const main = el("div", { className: "panel" }, ...{ image: compare, video, text: prompt }[s.type](s));
  $("scene").replaceChildren(el("h2", { textContent: s.title }), el("p", { className: "muted", textContent: `${s.story} Policy: ${s.policy}.` }),
    el("div", { className: "grid" }, main, el("aside", { className: "panel" }, score, list)));
}
demo.scenes.forEach((s, i) => {
  const b = el("button", { type: "button", role: "tab", textContent: { developer: "Developer", bank: "Bank employee", payroll: "Payroll", recording: "Screen recording", prompt: "AI prompt" }[s.id] });
  b.setAttribute("role", "tab");
  b.addEventListener("click", () => show(i));
  b.addEventListener("keydown", (e) => {
    const next = { ArrowRight: i + 1, ArrowLeft: i - 1 }[e.key];
    if (next === undefined) return;
    const n = (next + demo.scenes.length) % demo.scenes.length;
    show(n);
    $("tabs").children[n].focus();
  });
  $("tabs").append(b);
});
show(0);

const { environment: env, modes } = demo.benchmark;
const first = Object.values(modes)[0];
$("bench-note").textContent = `${first.images} synthetic pictures with ${first.entities} annotated values, ${env.split} split, measured on ${env.date} on a laptop (${env.cpu}, no GPU). Real screenshots are more varied: expect lower results on them.`;
const pct = (v) => `${(v * 100).toFixed(1)} %`;
$("bench").append(
  el("thead", {}, el("tr", {}, ...["Analysis", "Precision", "Recall", "F1", "Credentials fully hidden", "Harmless pictures with an alert", "Median time"].map((h) => el("th", { textContent: h, scope: "col" })))),
  el("tbody", {}, ...Object.values(modes).map((m) => el("tr", {}, el("th", { textContent: m.label, scope: "row" }),
    ...[pct(m.precision), pct(m.recall), pct(m.f1), pct(m.critical_fully_hidden), `${m.negative_images_with_alert} of ${m.negative_images}`, `${(m.latency_ms.median / 1000).toFixed(2)} s`].map((v) => el("td", { textContent: v }))))));
