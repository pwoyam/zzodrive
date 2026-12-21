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
function tile(art, name, onClick, onOpen, menu) {
  const b = document.createElement("button");
  b.className = "tile"; b.title = name;
  b.innerHTML = `<span class="art">${art}</span><span class="label">${escapeHtml(name)}</span>`;
  const select = () => { document.querySelectorAll(".tile.sel").forEach(t => t.classList.remove("sel")); b.classList.add("sel"); };
  const touch = () => matchMedia("(hover: none)").matches;
  b.onclick = (e) => { e.stopPropagation(); select(); if (touch() || onClick === onOpen || e.detail === 0) onClick(); };
  b.ondblclick = onOpen;
  b.oncontextmenu = (e) => { e.preventDefault(); select(); showMenu(e, menu); };
  if (touch()) { let timer; b.ontouchstart = (e) => { const p = e.touches[0]; timer = setTimeout(() => showMenu(p, menu), 550); }; b.ontouchend = b.ontouchmove = () => clearTimeout(timer); }
  return b;
}
function showMenu(pos, items) {
  document.querySelector(".menu")?.remove();
  const m = document.createElement("div");
  m.className = "menu";
  for (const [label, run] of items) {
    const b = document.createElement("button");
    b.textContent = label; b.onclick = () => { m.remove(); run(); };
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
  showMenu(e, [...sorts, [tr("Setup", "راه‌اندازی"), () => (location.href = "/setup")], [tr("About", "درباره"), showAbout]]);
}
function remember(id) {
  try { const ids = JSON.parse(localStorage.getItem("downloads") || "[]"); localStorage.setItem("downloads", JSON.stringify([...new Set([id, ...ids])].slice(0, 100))); } catch {}
}
renderFiles = function (files, folderItems) {
  const box = document.getElementById("files-container");
  if (!box) return;
  box.replaceChildren();
  for (const f of folderItems || []) {
    const open = () => navigate(f.path);
    box.append(tile(folderSvg, f.name, open, open, [[tr("Open", "باز کردن"), open], [tr("Rename", "تغییر نام"), () => renameFolder(f.path)], [tr("Delete", "حذف"), () => deleteFolder(f.path)]]));
  }
  for (const f of files) {
    const download = () => { remember(f.id); downloadFile(f.id); };
    const open = () => (canPreview(f.name) && !f.encrypted ? showPreview(f.id, f.name) : download());
    const menu = [[tr("Open", "باز کردن"), open], [tr("Download", "دانلود"), download],
      [tr("Move to…", "انتقال به…"), () => { selectedFiles.clear(); selectedFiles.add(f.id); bulkMove(); }],
      [tr("Delete", "حذف"), () => deleteFile(f.id)]];
    box.append(tile(fileSvg(f.name), f.name, () => open(), open, menu));
  }
  if (!box.children.length) box.innerHTML = `<div class="empty">${tr("No files here", "فایلی اینجا نیست")}</div>`;
};
const baseLoad = loadFiles;
loadFiles = async function (q = "") {
  if (!view) { await baseLoad(q); return updateNav(); }
  let ids = "";
  try { ids = JSON.parse(localStorage.getItem("downloads") || "[]").join(","); } catch {}
  const sort = view === "recent" ? "date-desc" : $("#sort-select").value;
  const data = await (await fetch("/api/files?" + new URLSearchParams({ view, q, ids, sort }))).json();
  renderFiles(data.files, []);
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
