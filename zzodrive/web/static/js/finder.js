/* Finder-style view layer on top of app.js */
const FA = document.documentElement.lang === "fa";
const tr = (en, fa) => (FA ? fa : en);
let view = "", backStack = [], fwdStack = [];
const folderSvg = `<svg viewBox="0 0 120 96" aria-hidden="true"><path d="M4 14q0-10 10-10h28q5 0 8 4l6 6h50q10 0 10 10v56q0 10-10 10H14q-10 0-10-10z" fill="#2b8fe0"/><rect x="9" y="18" width="102" height="14" rx="4" fill="#fff" opacity=".9"/><rect x="4" y="24" width="112" height="66" rx="10" fill="#54b4f7"/><path d="M14 25h92" stroke="#93d3ff" stroke-width="2"/></svg>`;
function fileSvg(name) {
  const ext = name.includes(".") ? name.split(".").pop().slice(0, 4).toUpperCase() : "FILE";
  const color = { PDF: "#c4302b", MP4: "#7b45c0", MOV: "#7b45c0", JPG: "#1f7a40", JPEG: "#1f7a40", PNG: "#1f7a40", ZIP: "#8f5a0e", RAR: "#8f5a0e" }[ext] || "#555";
  return `<svg viewBox="0 0 120 96" aria-hidden="true"><path d="M28 4h44l20 20v68H28z" fill="#fff" stroke="#c4c4c8" stroke-width="1.5"/><path d="M72 4v20h20" fill="#eee" stroke="#c4c4c8"/><rect x="38" y="56" width="44" height="22" rx="4" fill="${color}"/><text x="60" y="72" text-anchor="middle" font-size="13" font-weight="700" fill="#fff">${escapeHtml(ext)}</text></svg>`;
}
function paintSelection() {
  document.querySelectorAll(".tile[data-id]").forEach(t => t.classList.toggle("sel", selectedFiles.has(+t.dataset.id)));
  updateSelectionBar();
}
function pick(id) {
  // a plainly clicked file joins the selection when a second one is added
  const cur = document.querySelector(".tile.sel[data-id]");
  if (!selectedFiles.size && cur) selectedFiles.add(+cur.dataset.id);
  selectedFiles.has(id) ? selectedFiles.delete(id) : selectedFiles.add(id);
  paintSelection();
}
function tile(art, name, onClick, onOpen, menu, id) {
  const b = document.createElement("button");
  b.className = "tile"; b.title = name;
  if (id !== undefined) b.dataset.id = id;
  let longPressed = false;
  b.innerHTML = `<span class="art">${art}</span><span class="label">${escapeHtml(name)}</span>`;
  const select = () => {
    if (selectedFiles.has(id)) return;
    selectedFiles.clear(); updateSelectionBar();
    document.querySelectorAll(".tile.sel").forEach(t => t.classList.remove("sel")); b.classList.add("sel");
  };
  const touch = () => matchMedia("(hover: none)").matches;
  b.onclick = (e) => { e.stopPropagation();
    if (longPressed) { longPressed = false; return; }
    if (id !== undefined && (e.metaKey || e.ctrlKey || (touch() && selectedFiles.size))) return pick(id);
    select(); if (touch() || onClick === onOpen || e.detail === 0) onClick(); };
  b.ondblclick = onOpen;
  b.oncontextmenu = (e) => { e.preventDefault(); select(); showMenu(e, menu); };
  if (touch()) { let timer; b.ontouchstart = (e) => { const p = e.touches[0]; longPressed = false; timer = setTimeout(() => { longPressed = true; showMenu(p, menu); }, 550); }; b.ontouchend = b.ontouchmove = () => clearTimeout(timer); }
  return b;
}
function showMenu(pos, items) {
  document.querySelector(".menu")?.remove();
  const m = document.createElement("div");
  m.className = "menu";
  for (const [label, run, color] of items) {
    const b = document.createElement("button");
    b.textContent = label;
    if (color) b.style.boxShadow = `inset 4px 0 0 ${color}`; b.onclick = () => { m.remove(); run(); };
    m.append(b);
  }
  document.body.append(m);
  m.style.left = Math.min(pos.clientX, innerWidth - m.offsetWidth - 8) + "px";
  m.style.top = Math.min(pos.clientY, innerHeight - m.offsetHeight - 8) + "px";
}
document.addEventListener("click", () => document.querySelector(".menu")?.remove());
document.addEventListener("keydown", (e) => { if (e.key === "Escape") document.querySelector(".menu")?.remove(); });
function moreMenu(e) {
  e.stopPropagation();
  const sorts = [...document.querySelectorAll("#sort-select option")].map(o => [o.textContent, () => { o.parentNode.value = o.value; loadFiles($("#search")?.value || ""); }]);
  const views = matchMedia("(max-width: 720px)").matches ? [...document.querySelectorAll(".nav-item.extra[data-view]")].map(n => [n.textContent.trim(), () => openView(n.dataset.view, n)]) : [];
  showMenu(e, [...views, ...sorts, [tr("Setup", "راه‌اندازی"), () => (location.href = "/setup")], [tr("About", "درباره"), showAbout]]);
}
renderFiles = function (files, folderItems) {
  const box = document.getElementById("files-container");
  if (!box) return;
  box.replaceChildren();
  shownFiles = files;
  const shown = new Set(files.map(f => f.id));
  selectedFiles.forEach(id => { if (!shown.has(id)) selectedFiles.delete(id); });
  for (const f of folderItems || []) {
    const open = () => navigate(f.path);
    const el = tile(folderSvg, f.name, open, open, [[tr("Open", "باز کردن"), open], [tr("Rename", "تغییر نام"), () => renameFolder(f.path)], [tr("Delete", "حذف"), () => deleteFolder(f.path)]]);
    el.dataset.folder = f.path;
    box.append(el);
  }
  for (const f of files) {
    const download = () => downloadFile(f.id);
    const open = () => (canPreview(f.name) && !f.encrypted ? showPreview(f.id, f.name) : download());
    const menu = [[tr("Open", "باز کردن"), open], [tr("Download", "دانلود"), download],
      [tr("Select", "انتخاب"), () => pick(f.id)],
      [tr("Move to…", "انتقال به…"), () => { if (!selectedFiles.has(f.id)) { selectedFiles.clear(); selectedFiles.add(f.id); paintSelection(); } bulkMove(); }],
      [tr("Delete", "حذف"), () => deleteFile(f.id)],
      ...LABELS.map(([c, en, fa]) => [tr(en, fa), () => setLabel(f.id, c), c])];
    const el = tile(fileSvg(f.name), f.name, () => open(), open, menu, f.id);
    el.draggable = true;
    const color = labels()[f.id];
    if (color) el.querySelector(".label").insertAdjacentHTML("afterbegin", `<i class="dot" style="background:${escapeHtml(color)}"></i>`);
    box.append(el);
  }
  paintSelection();
  if (!box.children.length) box.innerHTML = `<div class="empty">${tr("No files here", "فایلی اینجا نیست")}</div>`;
};
const baseLoad = loadFiles;
let loadSeq = 0;
loadFiles = async function (q = "") {
  if (!view) { await baseLoad(q); return updateNav(); }
  const seq = ++loadSeq;
  q = q || $("#search")?.value || "";
  const sort = view === "recent" ? "date-desc" : $("#sort-select").value;
  try {
    const data = await (await fetch("/api/files?" + new URLSearchParams({ view, q, sort }))).json();
    if (seq === loadSeq) renderFiles(data.files, []); // ignore stale answers
  } catch (e) { toast(e.message, "error"); }
  updateNav();
};
function updateNav() {
  const back = document.getElementById("back-btn"), fwd = document.getElementById("fwd-btn");
  if (back) { back.style.display = "flex"; back.disabled = !backStack.length; fwd.disabled = !fwdStack.length; }
}
const baseGo = goToFolder;
function navigate(path) { backStack.push(currentFolder); fwdStack = []; baseGo(path); }
goToFolder = navigate;
goBack = function () { if (backStack.length) { fwdStack.push(currentFolder); baseGo(backStack.pop()); } };
function goForward() { if (fwdStack.length) { backStack.push(currentFolder); baseGo(fwdStack.pop()); } }
function openView(name, el) {
  view = name; backStack = []; fwdStack = [];
  document.querySelectorAll(".nav-item").forEach(n => n.classList.toggle("active", n === el));
  if (!name) baseGo("");
  else { document.getElementById("page-title").textContent = el.textContent.trim(); document.getElementById("breadcrumb").replaceChildren(); loadFiles(); }
}
updateNav();

// ---------- color labels (stored in this browser) ----------
var shownFiles = [];
var LABELS = [["#ff453a","Red","قرمز"],["#ff9f0a","Orange","نارنجی"],["#30d158","Green","سبز"],["#0a84ff","Blue","آبی"],["","No label","بدون برچسب"]];
function labels() { try { return JSON.parse(localStorage.getItem("labels") || "{}"); } catch { return {}; } }
function setLabel(id, color) {
  const all = labels();
  color ? (all[id] = color) : delete all[id];
  try { localStorage.setItem("labels", JSON.stringify(all)); } catch {}
  renderFiles(shownFiles, [...document.querySelectorAll(".tile[data-folder]")].map(t => ({ path: t.dataset.folder, name: t.title })));
}

// ---------- drag files onto folders or the path bar ----------
let dragId = null;
document.addEventListener("dragstart", e => { const t = e.target.closest?.(".tile[data-id]"); dragId = t ? +t.dataset.id : null; if (t) e.dataTransfer.setData("text/plain", t.title); });
document.addEventListener("dragend", () => (dragId = null));
document.addEventListener("dragover", e => { if (dragId !== null && e.target.closest("[data-folder]")) e.preventDefault(); });
document.addEventListener("drop", e => {
  const target = e.target.closest("[data-folder]");
  if (dragId === null || !target) return;
  e.preventDefault();
  if (!selectedFiles.has(dragId)) { selectedFiles.clear(); selectedFiles.add(dragId); }
  dragId = null;
  doMove(target.dataset.folder);
});

// ---------- gallery arrows, PDF in new tab, select all ----------
const IMG = /\.(jpe?g|png|gif|webp|bmp)$/i;
let current = null;
const basePreview = showPreview;
showPreview = function (id, name) {
  basePreview(id, name);
  current = id;
  let bar = document.getElementById("preview-tools");
  if (!bar) { bar = document.createElement("span"); bar.id = "preview-tools"; document.getElementById("preview-title").after(bar); }
  bar.replaceChildren();
  const add = (text, run) => { const b = document.createElement("button"); b.type = "button"; b.className = "btn"; b.textContent = text; b.onclick = run; bar.append(b); };
  if (IMG.test(name)) { add("‹", () => step(-1)); add("›", () => step(1)); }
  if (/\.pdf$/i.test(name)) add(tr("Open in new tab", "باز کردن در تب جدید"), () => window.open(`/api/preview/${id}`, "_blank"));
};
function step(d) {
  const list = shownFiles.filter(f => IMG.test(f.name) && !f.encrypted);
  const i = list.findIndex(f => f.id === current);
  if (i < 0) return;
  const next = list[(i + d + list.length) % list.length];
  showPreview(next.id, next.name);
}
document.addEventListener("keydown", e => {
  const open = document.getElementById("preview-modal")?.classList.contains("open");
  if (open && e.key === "ArrowLeft") step(-1);
  if (open && e.key === "ArrowRight") step(1);
  if (open && e.key === "Escape") closePreview();
  if ((e.metaKey || e.ctrlKey) && e.key === "a" && !e.target.matches("input,textarea") && !document.querySelector(".modal.open")) {
    e.preventDefault(); shownFiles.forEach(f => selectedFiles.add(f.id)); paintSelection();
  }
});
