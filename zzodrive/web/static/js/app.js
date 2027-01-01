let currentFolder = '';
// ============ zzoDrive Frontend ============

const $ = (sel) => document.querySelector(sel);

// ---------- Toast ----------
let toastTimer;
function toast(msg, kind = "success") {
  const el = $("#toast");
  if (!el) return;
  el.textContent = msg;
  el.className = `toast ${kind} show`;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove("show"), 3000);
}

// ---------- Modal helpers ----------
function showUpload() {
  $("#upload-modal")?.classList.add("open");
  updateUploadDestination();
}

function closeUpload() {
  if (uploadRunning) {
    toast(I18N.upload_progress || "Upload in progress", "info");
    return;
  }
  $("#upload-modal")?.classList.remove("open");
  // Finished/failed items are only useful while the dialog is open.
  if (uploadQueue.length && uploadQueue.every((it) => it.status === "done" || it.status === "error")) {
    uploadQueue = [];
    uploadPaused = false;
    renderUploadQueue();
    showUploadActions();
    const summary = document.getElementById("upload-status-summary");
    if (summary) { summary.style.display = "none"; summary.innerHTML = ""; }
  } else if (!uploadQueue.length) {
    const summary = document.getElementById("upload-status-summary");
    if (summary) { summary.style.display = "none"; summary.innerHTML = ""; }
  }
}

function closeSettings() {
  $("#settings-modal")?.classList.remove("open");
}

// close modal on backdrop click
document.addEventListener("click", (e) => {
  if (!e.target.classList?.contains("modal")) return;
  if (e.target.id === "upload-modal") {
    closeUpload();
    return;
  }
  e.target.classList.remove("open");
});

// ---------- Files list ----------
async function loadFiles(q = "") {
  const container = $("#files-container");
  if (!container) return;

  // Skeleton loading (5 rows)
  const skeletonHTML = `
    <div class="skeleton-list">
      ${Array.from({length: 5}).map(() => `
        <div class="skeleton-row">
          <div class="skeleton-box check"></div>
          <div class="skeleton-box icon"></div>
          <div class="skeleton-box name"></div>
          <div class="skeleton-box size"></div>
          <div class="skeleton-box date"></div>
          <div class="skeleton-box actions"></div>
        </div>
      `).join("")}
    </div>
  `;
  if (!container.querySelector(".tile")) container.innerHTML = skeletonHTML;

  const searchInput = $("#search");
  const query = q || (searchInput ? searchInput.value : "");
  const sortEl = $("#sort-select");
  const sort = sortEl ? sortEl.value : "name-asc";

  try {
    const params = new URLSearchParams({
      q: query,
      sort: sort,
      folder: currentFolder,
    });
    const res = await fetch(`/api/files?${params.toString()}`);
    const data = await res.json();
    renderBreadcrumb(data.current_folder || "");
    updateBackButton();
    renderFiles(data.files, data.folders || []);
  } catch (e) {
    container.innerHTML = `<div class="empty">${e.message}</div>`;
  }
}


function renderBreadcrumb(folder) {
  const el = document.getElementById("breadcrumb");
  if (!el) return;
  const svg = d => `<svg class="fi" viewBox="0 0 24 24" aria-hidden="true"><path d="${d}"/></svg>`;
  const crumb = (path, label, d) => `<a href="#" data-folder="${escapeHtml(path)}">${svg(d)}<bdi>${escapeHtml(label)}</bdi></a>`;
  let html = crumb("", I18N.home || "Home", "M4 11l8-7 8 7v9H4zM10 20v-6h4v6");
  let path = "";
  for (const p of folder ? folder.split("/") : []) {
    path = path ? path + "/" + p : p;
    html += `<span class="bc-sep">${svg("M9 6l6 6-6 6")}</span>` + crumb(path, p, "M3 6h6l2 2h10v11H3z");
  }
  el.innerHTML = html;
  el.querySelectorAll("a[data-folder]").forEach(a => {
    a.addEventListener("click", (e) => {
      e.preventDefault();
      goToFolder(a.dataset.folder || "");
    });
  });
}


function goToFolder(path) {
  currentFolder = path || "";
  // Clear selection when changing folder
  selectedFiles.clear();
  const searchInput = $("#search");
  if (searchInput) searchInput.value = "";
  updateBackButton();
  loadFiles();
}


async function newFolder() {
  const name = prompt(I18N.new_folder_prompt || "Folder name:");
  if (!name || !name.trim()) return;
  try {
    const res = await fetch("/api/folders/create", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ parent: currentFolder, name: name.trim() }),
    });
    const data = await res.json();
    if (!data.ok) throw new Error(data.error || "failed");
    toast(I18N.folder_created || "Folder created", "success");
    loadFiles();
  } catch (e) {
    toast("Error: " + e.message, "error");
  }
}


async function renameFolder(path) {
  const name = prompt(I18N.rename_folder_prompt || "New folder name:", path.split("/").pop());
  if (!name || !name.trim()) return;
  try {
    const res = await fetch("/api/folders/rename", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ old: path, new_name: name.trim() }),
    });
    const data = await res.json();
    if (!data.ok) throw new Error(data.error || "failed");
    toast(I18N.folder_renamed || "Folder renamed", "success");
    loadFiles();
  } catch (e) {
    toast("Error: " + e.message, "error");
  }
}


async function deleteFolder(path) {
  if (!confirm((I18N.confirm_delete_folder || "Delete this folder and ALL its files?") + "\n\n" + path)) return;
  try {
    const res = await fetch("/api/folders/delete", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ path: path }),
    });
    const data = await res.json();
    if (!data.ok) throw new Error(data.error || "failed");
    toast(I18N.folder_deleted || "Folder deleted", "success");
    loadFiles();
  } catch (e) {
    toast("Error: " + e.message, "error");
  }
}

function renderFiles(files, folderItems) {
  const container = $("#files-container");
  if (!container) return;

  folderItems = folderItems || [];

  if (!files.length && !folderItems.length) {
    container.innerHTML = `<div class="empty">${I18N.no_files || "No files yet"}</div>`;
    return;
  }

  // selection bar
  const selectionBar = `
    <div id="selection-bar" class="selection-bar" style="display:none;">
      <div><strong id="selected-count">0</strong> ${I18N.selected || "selected"}</div>
      <div class="selection-actions">
        <button class="btn btn-glass" onclick="bulkDownload()">${I18N.download_all || "Download"}</button>
        <button class="btn btn-glass" onclick="bulkMove()">${I18N.move || "Move"}</button>
        <button class="btn btn-danger" onclick="bulkDelete()">${I18N.delete_all || "Delete"}</button>
        <button class="btn btn-ghost" onclick="clearSelection()">${I18N.clear || "Clear"}</button>
      </div>
    </div>`;

  // header row — با sort کلیک‌پذیر
  const curSort = ($("#sort-select")?.value) || "name-asc";
  const sortField = curSort.split("-")[0];   // name, size, date
  const sortDir = curSort.split("-")[1];     // asc, desc

  function sortIcon(field) {
    if (sortField !== field) return '<span class="sort-icon">↕</span>';
    return sortDir === "asc"
      ? '<span class="sort-icon active">↑</span>'
      : '<span class="sort-icon active">↓</span>';
  }

  const header = `
    <div class="file-row header">
      <div></div>
      <div></div>
      <div class="sortable" onclick="sortBy('name')">
        ${I18N.name || "Name"} ${sortIcon("name")}
      </div>
      <div class="sortable" onclick="sortBy('size')">
        ${I18N.size || "Size"} ${sortIcon("size")}
      </div>
      <div class="sortable" onclick="sortBy('date')">
        ${I18N.modified || "Modified"} ${sortIcon("date")}
      </div>
      <div></div>
    </div>`;

  // folder rows
  const folderRows = folderItems.map(f => {
    return `
      <div class="file-row folder-row" data-action="goto-folder" data-path="${escapeHtml(f.path)}">
        <div class="file-checkbox"></div>
        <div class="file-icon-wrap folder">${icon("folder", "icon-sm")}</div>
        <div class="file-info">
          <div class="file-name">${escapeHtml(f.name)}</div>
          <div class="file-path">${I18N.folder || "Folder"}</div>
        </div>
        <div class="file-meta-cell">—</div>
        <div class="file-meta-cell">—</div>
        <div class="row-actions">
          <button class="row-btn" title="Rename" data-action="rename-folder" data-path="${escapeHtml(f.path)}" onclick="event.stopPropagation()">${icon("settings", "icon-sm")}</button>
          <button class="row-btn danger" title="Delete" data-action="delete-folder" data-path="${escapeHtml(f.path)}" onclick="event.stopPropagation()">${icon("trash", "icon-sm")}</button>
        </div>
      </div>`;
  }).join("");

  // file rows
  const fileRows = files.map(f => {
    const iconName = iconFor(f.name);
    const cls = pickIconClass(f.name);
    const dateStr = f.uploaded_at ? new Date(f.uploaded_at * 1000).toLocaleDateString() : "—";
    const encBadge = f.encrypted ? `<span class="file-enc-badge">${I18N.encrypted_badge || "Encrypted"}</span>` : "";
    return `
      <div class="file-row">
        <label class="file-checkbox">
          <input type="checkbox" class="file-check" data-id="${f.id}" ${selectedFiles.has(f.id) ? "checked" : ""}>
        </label>
        <div class="${cls}" ${canPreview(f.name) ? `data-action="preview" data-id="${f.id}" data-name="${escapeHtml(f.name)}" style="cursor:pointer;"` : ""}>${icon(iconName, "icon-sm")}</div>
        <div class="file-info">
          <div class="file-name" title="${escapeHtml(f.path || f.name)}">${escapeHtml(f.name)}</div>
          ${f.encrypted ? `<div class="file-path">${encBadge}</div>` : ""}
        </div>
        <div class="file-meta-cell">${f.size_human}</div>
        <div class="file-meta-cell">${dateStr}</div>
        <div class="row-actions">
          ${canPreview(f.name) ? `<button class="row-btn" title="Preview" data-action="preview" data-id="${f.id}" data-name="${escapeHtml(f.name)}">${icon("eye", "icon-sm")}</button>` : ""}
          <button class="row-btn" title="Download" data-action="download" data-id="${f.id}">${icon("download", "icon-sm")}</button>
          <button class="row-btn danger" title="Delete" data-action="delete" data-id="${f.id}">${icon("trash", "icon-sm")}</button>
        </div>
      </div>`;
  }).join("");

  container.innerHTML = selectionBar + header + folderRows + fileRows;
  updateSelectionBar();
  renderRecent(files);
}


function pickIconClass(name) {
  const n = (name || "").toLowerCase();
  if (n.match(/\.(jpg|jpeg|png|gif|webp|bmp|svg)$/)) return "file-icon-wrap image";
  if (n.match(/\.(mp4|webm|mkv|mov|avi)$/)) return "file-icon-wrap video";
  if (n.match(/\.(txt|md|log|doc|docx|pdf)$/)) return "file-icon-wrap text";
  if (n.match(/\.(zip|rar|7z|tar|gz)$/)) return "file-icon-wrap archive";
  return "file-icon-wrap";
}


function icon(name, cls) {
  const sizeMap = {
    "icon-sm": 15,
    "icon-lg": 22,
    "icon-xl": 36,
  };
  let size = 18;
  if (cls) {
    for (const k in sizeMap) {
      if (cls.includes(k)) size = sizeMap[k];
    }
  }
  const style = `width:${size}px;height:${size}px;min-width:${size}px;min-height:${size}px;max-width:${size}px;max-height:${size}px;display:inline-block;vertical-align:middle;flex-shrink:0;fill:none;color:inherit;`;
  return `<svg class="icon ${cls || ""}" width="${size}" height="${size}" style="${style}" aria-hidden="true"><use href="#i-${name}"/></svg>`;
}


function iconFor(filename) {
  const n = (filename || "").toLowerCase();
  if (n.match(/\.(jpg|jpeg|png|gif|webp|bmp|svg)$/)) return "file-image";
  if (n.match(/\.(mp4|webm|mkv|mov|avi)$/)) return "file-video";
  if (n.match(/\.(mp3|ogg|wav|flac|m4a)$/)) return "file-audio";
  if (n.match(/\.pdf$/)) return "file";
  if (n.match(/\.(zip|rar|7z|tar|gz)$/)) return "file-archive";
  if (n.match(/\.(doc|docx)$/)) return "file";
  if (n.match(/\.(xls|xlsx|csv)$/)) return "file";
  if (n.match(/\.(py|js|ts|go|rs|java|cpp|c|h)$/)) return "file-code";
  return "file";
}


function renderRecent(files) {
  const el = document.getElementById("recent-list");
  if (!el) return;
  const recent = [...files].sort((a, b) => (b.uploaded_at || 0) - (a.uploaded_at || 0)).slice(0, 5);
  if (!recent.length) {
    el.innerHTML = `<div class="muted" style="font-size:0.85rem;text-align:center;padding:16px;">—</div>`;
    return;
  }
  el.innerHTML = recent.map(f => {
    const iconName = iconFor(f.name);
    return `
      <div class="recent-item">
        <div class="recent-icon">${icon(iconName, "icon-sm")}</div>
        <div class="recent-info">
          <div class="recent-name">${escapeHtml(f.name)}</div>
          <div class="recent-meta">${f.size_human}</div>
        </div>
      </div>`;
  }).join("");
}



function escapeHtml(s) {
  return String(s).replace(/[&<>"'\/`]/g, c => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
    "/": "&#x2F;",
    "`": "&#x60;",
  })[c]);
}


// Escape for embedding in JS strings inside onclick="..." attributes
function escapeJs(s) {
  return String(s)
    .replace(/\\/g, "\\\\")
    .replace(/'/g, "\\'")
    .replace(/"/g, '\\"')
    .replace(/\n/g, "\\n")
    .replace(/\r/g, "\\r")
    .replace(/</g, "\\x3C");
}

// ---------- Download ----------
async function downloadFile(id) {
  // open modal
  const modal = document.getElementById("download-modal");
  const bar = document.getElementById("dl-progress-bar");
  const percent = document.getElementById("dl-percent");
  const speed = document.getElementById("dl-speed");
  const text = document.getElementById("dl-progress-text");
  const status = document.getElementById("dl-status");
  const nameEl = document.getElementById("dl-file-name");

  if (bar) bar.style.width = "0%";
  if (percent) percent.textContent = "0%";
  if (speed) speed.textContent = "—";
  if (text) text.textContent = "—";
  if (status) status.textContent = I18N.dl_preparing;
  if (nameEl) nameEl.textContent = "—";
  modal?.classList.add("open");

  try {
    // start download
    const res = await fetch(`/api/download/start/${id}`, { method: "POST" });
    const data = await res.json();
    if (!data.ok) throw new Error(data.error || "start failed");

    const taskId = data.task_id;
    if (nameEl) nameEl.textContent = data.name;

    // poll progress
    await new Promise((resolve, reject) => {
      const timer = setInterval(async () => {
        try {
          const r = await fetch(`/api/progress/${taskId}`);
          if (!r.ok) return;
          const p = await r.json();
          if (bar) bar.style.width = (p.percent || 0).toFixed(1) + "%";
          if (percent) percent.textContent = (p.percent || 0).toFixed(1) + "%";
          if (speed) speed.textContent = p.speed_human || "—";
          if (text) text.textContent = `${p.current_human || "—"} / ${p.total_human || "—"}`;
          if (status) status.textContent = p.status === "running" ? I18N.status_uploading : "";
          if (p.status === "done" || p.status === "error") {
            clearInterval(timer);
            if (p.status === "error") return reject(new Error(p.error || "failed"));
            resolve();
          }
        } catch (e) { /* ignore */ }
      }, 400);
    });

    // fetch the finished file
    if (status) status.textContent = I18N.dl_done;
    if (bar) bar.style.width = "100%";
    if (percent) percent.textContent = "100%";

    // trigger browser download
    const dl = document.createElement("a");
    dl.href = `/api/download/finish/${taskId}`;
    dl.download = data.name;
    document.body.appendChild(dl);
    dl.click();
    document.body.removeChild(dl);

    setTimeout(() => closeDownload(), 1200);
  } catch (e) {
    if (status) status.textContent = (I18N.dl_error || "error") + ": " + e.message;
    if (bar) bar.style.background = "#ef4444";
    setTimeout(() => closeDownload(), 2500);
  }
}

function closeDownload() {
  document.getElementById("download-modal")?.classList.remove("open");
  const bar = document.getElementById("dl-progress-bar");
  if (bar) bar.style.background = "";  // reset
}

// ---------- Delete ----------
async function deleteFile(id) {
  if (!confirm(I18N.confirm_delete)) return;
  try {
    const res = await fetch(`/api/delete/${id}`, { method: "POST" });
    const data = await res.json();
    if (data.ok) {
      toast(I18N.toast_file_deleted, "success");
      loadFiles($("#search")?.value || "");
    } else {
      toast(data.error || "Delete failed", "error");
    }
  } catch (e) {
    toast(`Error: ${e.message}`, "error");
  }
}

// ---------- Upload ----------
let uploadQueue = [];
let uploadRunning = false;
let uploadPaused = false;

function uploadFormatSize(n) {
  n = Number(n) || 0;
  const units = ["B", "KB", "MB", "GB", "TB"];
  let i = 0;
  while (n >= 1024 && i < units.length - 1) { n /= 1024; i++; }
  const digits = i === 0 ? 0 : (n >= 100 ? 0 : n >= 10 ? 1 : 2);
  return `${n.toFixed(digits)} ${units[i]}`;
}

function uploadFileMeta(name) {
  const base = String(name || "").split("/").pop() || "";
  const ext = base.includes(".") ? (base.split(".").pop() || "").toLowerCase() : "";
  const groups = {
    img: ["png", "jpg", "jpeg", "gif", "webp", "heic", "heif", "bmp", "svg", "tiff", "avif"],
    vid: ["mp4", "mkv", "mov", "webm", "m4v", "avi", "flv", "wmv"],
    aud: ["mp3", "m4a", "wav", "ogg", "opus", "flac", "aac"],
    arc: ["zip", "rar", "7z", "tar", "gz", "bz2", "xz", "iso", "dmg"],
    doc: ["pdf", "doc", "docx", "txt", "md", "rtf", "xls", "xlsx", "csv", "ppt", "pptx", "pages", "numbers"],
    code: ["js", "ts", "py", "html", "css", "json", "xml", "yml", "yaml", "sh", "swift", "java", "c", "cpp", "go", "rs", "php", "sql"],
  };
  const icons = { img: "i-file-image", vid: "i-file-video", aud: "i-file-audio", arc: "i-file-archive", doc: "i-file", code: "i-file-code" };
  for (const [cls, exts] of Object.entries(groups)) {
    if (exts.includes(ext)) return { cls, icon: icons[cls], label: (ext || "file").toUpperCase() };
  }
  return { cls: "doc", icon: "i-file", label: (ext || "FILE").toUpperCase() };
}

function updateUploadDestination() {
  const el = document.getElementById("upload-dest-name");
  if (!el) return;
  el.textContent = currentFolder ? currentFolder.split("/").pop() : (I18N.my_drive || "My Drive");
  el.title = currentFolder || "";
}

function initUpload() {
  const dz = $("#dropzone");
  const fi = $("#file-input");
  const folderInput = $("#folder-input");
  const modal = $("#upload-modal");
  if (!dz || !fi) return;

  const dropTitle = document.getElementById("upload-drop-title");
  const defaultDropTitle = dropTitle ? dropTitle.textContent : "";
  let dragDepth = 0;

  const setDropActive = (active) => {
    dz.classList.toggle("dragover", active);
    if (dropTitle) dropTitle.textContent = active ? (I18N.drop_active || defaultDropTitle) : defaultDropTitle;
  };

  dz.addEventListener("click", (e) => {
    if (uploadRunning) return;
    if (e.target.closest("button") || e.target.tagName === "INPUT") return;
    fi.click();
  });

  dz.addEventListener("keydown", (e) => {
    if (uploadRunning || e.target !== dz) return;
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      fi.click();
    }
  });

  fi.addEventListener("change", () => {
    handleFiles([...fi.files]);
    fi.value = "";
  });

  if (folderInput) {
    folderInput.addEventListener("change", () => {
      handleFiles([...folderInput.files]);
      folderInput.value = "";
    });
  }

  dz.addEventListener("dragenter", (e) => {
    e.preventDefault();
    dragDepth += 1;
    setDropActive(true);
  });
  dz.addEventListener("dragover", (e) => {
    e.preventDefault();
    if (e.dataTransfer) e.dataTransfer.dropEffect = "copy";
    setDropActive(true);
  });
  dz.addEventListener("dragleave", (e) => {
    e.preventDefault();
    dragDepth = Math.max(0, dragDepth - 1);
    if (dragDepth === 0) setDropActive(false);
  });

  dz.addEventListener("drop", async (e) => {
    e.preventDefault();
    e.stopPropagation();
    dragDepth = 0;
    setDropActive(false);
    if (uploadRunning) {
      toast(I18N.upload_progress || "Upload in progress", "info");
      return;
    }

    const files = [];
    if (e.dataTransfer.items && e.dataTransfer.items.length) {
      const tasks = [];
      for (const item of e.dataTransfer.items) {
        if (item.kind !== "file") continue;
        const entry = item.webkitGetAsEntry ? item.webkitGetAsEntry() : null;
        if (entry) {
          tasks.push(walkEntry(entry, "", files));
        } else if (item.getAsFile) {
          const f = item.getAsFile();
          if (f) files.push({ file: f, path: f.webkitRelativePath || f.name });
        }
      }
      await Promise.all(tasks);
    }
    if (!files.length && e.dataTransfer.files && e.dataTransfer.files.length) {
      for (const f of e.dataTransfer.files) {
        files.push({ file: f, path: f.webkitRelativePath || f.name });
      }
    }
    if (!files.length) {
      console.warn("[zzoDrive] No files in drop event");
      return;
    }
    handleFiles(files);
  });

  // Backdrop click: don't lose an upload in progress.
  if (modal) {
    modal.addEventListener("click", (e) => {
      if (e.target !== modal) return;
      if (uploadRunning) {
        toast(I18N.upload_progress || "Upload in progress", "info");
        e.stopPropagation();
        return;
      }
      closeUpload();
    });
  }
}

// Recursively read a FileSystemEntry (folder or file)
async function walkEntry(entry, prefix, out) {
  if (entry.isFile) {
    try {
      const file = await new Promise((resolve, reject) => entry.file(resolve, reject));
      if (file) {
        const name = file.name;
        const path = prefix ? (prefix + "/" + name) : name;
        out.push({ file: file, path: path });
      }
    } catch (err) {
      console.warn("[zzoDrive] Failed to read file entry:", err);
    }
  } else if (entry.isDirectory) {
    const reader = entry.createReader();
    const newPrefix = prefix ? (prefix + "/" + entry.name) : entry.name;
    while (true) {
      const entries = await new Promise((resolve, reject) => reader.readEntries(resolve, reject));
      if (!entries.length) break;
      for (const e of entries) {
        await walkEntry(e, newPrefix, out);
      }
    }
  }
}

function isJunkUploadName(path) {
  const name = String(path || "").split("/").pop();
  return name === ".DS_Store" || name === "Thumbs.db" || name === "desktop.ini" || name.startsWith("._");
}

function handleFiles(files) {
  if (!files || !files.length) return;
  if (uploadRunning) {
    toast(I18N.upload_progress || "Upload in progress", "info");
    return;
  }

  const normalized = files.map((f) => {
    if (f instanceof File) return { file: f, path: f.webkitRelativePath || f.name };
    return f;
  }).filter((f) => f && f.file && !isJunkUploadName(f.path || f.file.name));

  if (!normalized.length) return;

  // Starting a new selection clears finished/error items from the previous run.
  uploadQueue = uploadQueue.filter((it) => it.status === "waiting");
  for (const item of normalized) {
    const file = item.file;
    uploadQueue.push({
      file,
      path: item.path || file.name || "unnamed",
      status: "waiting",
      percent: 0,
      loaded: 0,
      total: file.size || 0,
      current_human: "",
      total_human: "",
      speed_human: "",
      error: "",
    });
  }
  const summary = document.getElementById("upload-status-summary");
  if (summary) { summary.style.display = "none"; summary.innerHTML = ""; }
  renderUploadQueue();
  showUploadActions();
}

function uploadItemHtml(item, i) {
  const name = item.path || item.file?.name || "unknown";
  const meta = uploadFileMeta(name);
  const statusLabels = {
    waiting: I18N.status_waiting || "waiting…",
    uploading: I18N.status_uploading || "uploading…",
    done: I18N.status_done || "done",
    error: I18N.status_failed || "failed",
  };
  const pct = Math.max(0, Math.min(100, Number(item.percent) || 0));
  const removeBtn = item.status === "waiting"
    ? `<button type="button" class="upload-remove" onclick="removeUploadItem(${i})" title="${escapeHtml(I18N.remove_from_queue || "Remove")}" aria-label="${escapeHtml(I18N.remove_from_queue || "Remove")}">×</button>`
    : "";
  return `
    <div class="upload-item is-${item.status}" data-idx="${i}">
      <span class="upload-type ${meta.cls}"><svg class="icon"><use href="#${meta.icon}"/></svg></span>
      <div class="upload-item-body">
        <div class="upload-item-head">
          <span class="upload-name" title="${escapeHtml(name)}">${escapeHtml(name)}</span>
          <span class="upload-badge ${item.status}" data-role="badge">${escapeHtml(item.status === "error" && item.error ? item.error : statusLabels[item.status] || "")}</span>
          ${removeBtn}
        </div>
        <div class="upload-sub"><span>${escapeHtml(uploadFormatSize(item.total))}</span><span class="upload-sub-sep">·</span><span>${escapeHtml(meta.label)}</span></div>
        <div class="upload-progress-row">
          <div class="up-progress"><div class="up-progress-bar" data-role="bar" style="width:${pct}%"></div></div>
          <span class="upload-percent" data-role="percent">${Math.round(pct)}%</span>
        </div>
        <div class="up-meta">
          <span class="up-meta-left" data-role="loaded">${item.status === "waiting" ? escapeHtml(uploadFormatSize(item.total)) : "—"}</span>
          <span class="up-meta-right" data-role="speed"></span>
        </div>
      </div>
    </div>`;
}

function renderUploadQueue() {
  const list = $("#upload-list");
  if (!list) return;
  list.innerHTML = uploadQueue.map((item, i) => uploadItemHtml(item, i)).join("");
  updateUploadOverall();
}

function updateUploadItem(i) {
  const item = uploadQueue[i];
  if (!item) return;
  const el = document.querySelector(`.upload-item[data-idx="${i}"]`);
  if (!el) return;
  el.classList.remove("is-waiting", "is-uploading", "is-done", "is-error");
  el.classList.add(`is-${item.status}`);

  const badge = el.querySelector('[data-role="badge"]');
  if (badge) {
    const labels = {
      waiting: I18N.status_waiting || "waiting…",
      uploading: I18N.status_uploading || "uploading…",
      done: I18N.status_done || "done",
      error: I18N.status_failed || "failed",
    };
    badge.textContent = item.status === "error" && item.error ? item.error : labels[item.status] || "";
    badge.className = `upload-badge ${item.status}`;
  }
  const removeBtn = el.querySelector(".upload-remove");
  if (removeBtn && item.status !== "waiting") removeBtn.remove();

  const pct = Math.max(0, Math.min(100, Number(item.percent) || 0));
  const bar = el.querySelector('[data-role="bar"]');
  if (bar) bar.style.width = `${pct}%`;
  const pctEl = el.querySelector('[data-role="percent"]');
  if (pctEl) pctEl.textContent = `${Math.round(pct)}%`;
  const loaded = el.querySelector('[data-role="loaded"]');
  if (loaded) {
    if (item.current_human && item.total_human) loaded.textContent = `${item.current_human} / ${item.total_human}`;
    else if (item.status === "done") loaded.textContent = uploadFormatSize(item.total);
    else if (item.status === "error") loaded.textContent = item.error || "";
    else loaded.textContent = "—";
  }
  const speed = el.querySelector('[data-role="speed"]');
  if (speed) speed.textContent = item.status === "uploading" ? (item.speed_human || "—") : "";
  updateUploadOverall();
}

function removeUploadItem(i) {
  if (uploadRunning) return;
  uploadQueue.splice(i, 1);
  renderUploadQueue();
  showUploadActions();
}

function updateUploadOverall() {
  const box = document.getElementById("upload-overall");
  if (!box) return;
  const items = uploadQueue;
  const totalCount = items.length;
  if (!uploadRunning || !totalCount) {
    box.hidden = true;
    return;
  }
  box.hidden = false;
  const totalBytes = items.reduce((sum, it) => sum + (it.total || 0), 0);
  const doneBytes = items.reduce((sum, it) => {
    if (it.status === "done") return sum + (it.total || 0);
    return sum + (it.total || 0) * ((Number(it.percent) || 0) / 100);
  }, 0);
  const pct = totalBytes > 0 ? Math.min(100, doneBytes / totalBytes * 100)
                             : (items.filter((it) => it.status === "done").length / totalCount * 100);
  const doneCount = items.filter((it) => it.status === "done").length;
  const text = document.getElementById("upload-overall-text");
  if (text) text.textContent = `${I18N.upload_progress || "Uploading"} · ${doneCount}/${totalCount}`;
  const pctEl = document.getElementById("upload-overall-percent");
  if (pctEl) pctEl.textContent = `${Math.round(pct)}%`;
  const bar = document.getElementById("upload-overall-progress");
  if (bar) bar.style.width = `${pct}%`;
}

function updatePauseUI() {
  const btn = document.getElementById("pause-btn");
  if (!btn) return;
  const label = btn.querySelector("span");
  const icon = document.getElementById("pause-icon");
  if (label) label.textContent = uploadPaused ? (btn.dataset.resume || "Resume") : (btn.dataset.pause || "Pause");
  if (icon) icon.setAttribute("href", uploadPaused ? "#i-play" : "#i-pause");
  btn.classList.toggle("paused", uploadPaused);
}

function togglePause(btn) {
  if (!uploadRunning) return;
  uploadPaused = !uploadPaused;
  updatePauseUI();
}

function pollUploadProgress(i) {
  const item = uploadQueue[i];
  return new Promise((resolve, reject) => {
    const timer = setInterval(async () => {
      try {
        const r = await fetch(`/api/progress/${item.taskId}`);
        if (!r.ok) return;
        const p = await r.json();
        if (p.status === "error") {
          clearInterval(timer);
          reject(new Error(p.error || I18N.status_failed || "failed"));
          return;
        }
        item.percent = Math.max(Number(item.percent) || 0, Number(p.percent) || 0);
        item.current_human = p.current_human || "";
        item.total_human = p.total_human || "";
        item.speed_human = p.speed_human || "";
        if (p.status === "done") {
          clearInterval(timer);
          item.percent = 100;
          updateUploadItem(i);
          resolve();
          return;
        }
        updateUploadItem(i);
      } catch (e) { /* transient poll error — keep trying */ }
    }, 350);
  });
}

async function uploadAll() {
  const enc = $("#encrypt-toggle")?.checked ? "1" : "0";
  let success = 0;
  let failed = 0;

  for (let i = 0; i < uploadQueue.length; i++) {
    const item = uploadQueue[i];
    if (item.status === "done") continue;
    if (item.status === "error") item.status = "waiting";
    item.error = "";
    while (uploadPaused) await new Promise((r) => setTimeout(r, 250));

    const file = item.file;
    if (!(file instanceof File) && !(file instanceof Blob)) {
      item.status = "error";
      item.error = "invalid file";
      failed++;
      updateUploadItem(i);
      showUploadActions();
      continue;
    }

    item.status = "uploading";
    item.percent = 0;
    item.current_human = "";
    item.total_human = "";
    item.speed_human = "";
    updateUploadItem(i);
    showUploadActions();

    const fd = new FormData();
    fd.append("file", file, file.name || "unnamed");
    fd.append("encrypt", enc);
    fd.append("path", item.path || file.name || "unnamed");
    fd.append("folder", currentFolder || "");

    try {
      const res = await fetch("/api/upload", { method: "POST", body: fd });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || !data.ok) throw new Error(data.error || `Upload failed (${res.status})`);
      item.taskId = data.task_id;
      await pollUploadProgress(i);
      item.status = "done";
      item.percent = 100;
      success++;
      updateUploadItem(i);
      showUploadActions();
    } catch (e) {
      item.status = "error";
      item.error = e && e.message ? e.message : String(e);
      failed++;
      updateUploadItem(i);
      showUploadActions();
    }
  }
  return { success, failed, total: success + failed };
}

function updateQueueMeta() {
  const meta = document.getElementById("upload-queue-meta");
  if (!meta) return;
  const total = uploadQueue.length;
  const bytes = uploadQueue.reduce((sum, it) => sum + (it.total || 0), 0);
  const fileWord = I18N.queue_files || "files";
  meta.textContent = total ? ` · ${total} ${fileWord} · ${uploadFormatSize(bytes)}` : "";
}

// ============ Upload queue actions ============
function showUploadActions() {
  const section = document.getElementById("upload-queue-section");
  const actions = document.getElementById("upload-actions");
  const count = document.getElementById("upload-queue-count");
  const confirmBtn = document.getElementById("upload-confirm-btn");
  const clearBtn = document.getElementById("upload-clear-btn");
  const pauseBtn = document.getElementById("pause-btn");

  const total = uploadQueue.length;
  const waiting = uploadQueue.filter((it) => it.status === "waiting").length;
  if (section) section.hidden = total === 0;
  if (actions) actions.style.display = (total > 0 && (waiting > 0 || uploadRunning)) ? "flex" : "none";
  if (count) count.textContent = String(waiting);
  if (confirmBtn) confirmBtn.disabled = uploadRunning || waiting === 0;
  if (clearBtn) clearBtn.disabled = uploadRunning;
  if (pauseBtn) pauseBtn.style.display = uploadRunning ? "inline-flex" : "none";
  updateQueueMeta();
  updateUploadOverall();
}

function clearUploadQueue() {
  if (uploadRunning) {
    toast(I18N.upload_progress || "Upload in progress", "info");
    return;
  }
  if (!uploadQueue.length) return;
  if (!confirm(I18N.confirm_clear_queue || "Clear all files from the queue?")) return;
  uploadQueue = [];
  uploadPaused = false;
  renderUploadQueue();
  showUploadActions();
  const summary = document.getElementById("upload-status-summary");
  if (summary) { summary.style.display = "none"; summary.innerHTML = ""; }
  toast(I18N.queue_cleared || "Queue cleared", "success");
}

async function startUpload() {
  if (uploadRunning) return;
  if (!uploadQueue.some((it) => it.status === "waiting")) {
    toast(I18N.no_files_to_upload || "No files to upload", "error");
    return;
  }

  const summary = document.getElementById("upload-status-summary");
  if (summary) { summary.style.display = "none"; summary.innerHTML = ""; }

  uploadPaused = false;
  uploadRunning = true;
  updatePauseUI();
  showUploadActions();

  const result = await uploadAll();
  uploadRunning = false;
  showUploadActions();

  if (summary) {
    if (result.failed === 0) {
      summary.innerHTML = `<svg class="icon"><use href="#i-check"/></svg><span>${escapeHtml(I18N.upload_all_done || I18N.toast_upload_done || "Upload complete")}</span>`;
      summary.className = "upload-status-summary success";
    } else {
      summary.innerHTML = `<svg class="icon"><use href="#i-info"/></svg><span>${escapeHtml(I18N.upload_partial || "Finished with some errors")} (${result.success}/${result.total})</span>`;
      summary.className = "upload-status-summary error";
    }
    summary.style.display = "flex";
  }

  if (result.success > 0) {
    toast(I18N.toast_upload_done || "Upload complete", result.failed ? "error" : "success");
    loadFiles($("#search")?.value || "");
  }
}


// ============================================================
// Back button — ناوبری به پوشه‌ی والد
// ============================================================
function updateBackButton() {
  const btn = document.getElementById("back-btn");
  const titleEl = document.getElementById("page-title");
  if (!btn) return;

  if (currentFolder && currentFolder.length > 0) {
    // داخل پوشه‌ایم
    btn.style.display = "inline-flex";
    if (titleEl) {
      const parts = currentFolder.split("/");
      const folderName = parts[parts.length - 1];
      titleEl.textContent = folderName;
    }
  } else {
    // در root هستیم
    btn.style.display = "none";
    if (titleEl) {
      titleEl.textContent = (I18N.my_drive || "My Drive");
    }
  }
}

function goBack() {
  if (!currentFolder) return;
  const parts = currentFolder.split("/");
  parts.pop();
  const parent = parts.join("/");
  goToFolder(parent);
}


// ---------- Init ----------
document.addEventListener("DOMContentLoaded", () => {
  initUpload();

  const search = $("#search");
  if (search) {
    let t;
    search.addEventListener("input", () => {
      clearTimeout(t);
      t = setTimeout(() => loadFiles(search.value), 250);
    });
    loadFiles();
  }
});


// ============ Multi-select ============
let selectedFiles = new Set();


// ============ Share ============


// ============ About ============
function showAbout() {
  document.getElementById("about-modal")?.classList.add("open");
}

function closeAbout() {
  document.getElementById("about-modal")?.classList.remove("open");
}




// ============================================================
// Sort by clicking on header
// ============================================================
function sortBy(field) {
  const sel = document.getElementById("sort-select");
  if (!sel) return;

  const current = sel.value;
  const [curField, curDir] = current.split("-");

  let newDir;
  if (curField === field) {
    // toggle direction
    newDir = curDir === "asc" ? "desc" : "asc";
  } else {
    // default direction per field
    newDir = field === "name" ? "asc" : "desc";
  }

  sel.value = `${field}-${newDir}`;
  loadFiles();
}


// ============ Preview ============
const TEXT_PREVIEW_RE = /\.(txt|text|log|md|markdown|rst|csv|tsv|json|xml|ya?ml|toml|ini|cfg|conf|py|m?js|cjs|tsx?|jsx|css|scss|less|html?|vue|svelte|sh|bash|zsh|fish|ps1|bat|c|h|cc|cpp|hpp|java|kt|go|rs|rb|php|sql|lua|swift|dart|r)$/i;
function isTextPreview(name) {
  const base = (name || "").toLowerCase().split("/").pop();
  return TEXT_PREVIEW_RE.test(base) || ["makefile", "dockerfile", "readme", "license", "changelog"].includes(base);
}
function canPreview(name) {
  const n = (name || "").toLowerCase();
  return (
    n.endsWith(".jpg") || n.endsWith(".jpeg") || n.endsWith(".png") ||
    n.endsWith(".gif") || n.endsWith(".webp") || n.endsWith(".bmp") || n.endsWith(".mp4") || n.endsWith(".webm") ||
    n.endsWith(".mp3") || n.endsWith(".ogg") || n.endsWith(".wav") ||
    n.endsWith(".pdf") || isTextPreview(n)
  );
}
function mdEscape(s) {
  return String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function renderMarkdown(text) {
  const blocks = [];
  let s = mdEscape(text || "");
  s = s.replace(/```([\w+-]*)\n([\s\S]*?)```/g, (m, lang, code) => {
    blocks.push(`<pre><code>${code}</code></pre>`);
    return `\u0000${blocks.length - 1}\u0000`;
  });
  s = s.replace(/^###### (.*)$/gm, "<h6>$1</h6>")
       .replace(/^##### (.*)$/gm, "<h5>$1</h5>")
       .replace(/^#### (.*)$/gm, "<h4>$1</h4>")
       .replace(/^### (.*)$/gm, "<h3>$1</h3>")
       .replace(/^## (.*)$/gm, "<h2>$1</h2>")
       .replace(/^# (.*)$/gm, "<h1>$1</h1>")
       .replace(/^&gt; (.*)$/gm, "<blockquote>$1</blockquote>")
       .replace(/`([^`\n]+)`/g, "<code>$1</code>")
       .replace(/\*\*([^*\n]+)\*\*/g, "<strong>$1</strong>")
       .replace(/\*([^*\n]+)\*/g, "<em>$1</em>")
       .replace(/\[([^\]\n]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
  s = s.split(/\n{2,}/).map(part => {
    const trimmed = part.trim();
    if (!trimmed) return "";
    if (/^<(h[1-6]|pre|blockquote)/.test(trimmed) || /^\u0000\d+\u0000$/.test(trimmed)) return trimmed.replace(/\n/g, "<br>");
    return `<p>${trimmed.replace(/\n/g, "<br>")}</p>`;
  }).join("\n");
  s = s.replace(/\u0000(\d+)\u0000/g, (m, i) => blocks[+i] || "");
  return s;
}

function showPreview(msgId, name) {
  const modal = document.getElementById("preview-modal");
  const title = document.getElementById("preview-title");
  const content = document.getElementById("preview-content");
  if (!modal || !content) return;

  title.textContent = name;

  const n = (name || "").toLowerCase();
  const isVideo = /\.(mp4|webm|mkv|mov|m4v)$/.test(n);
  const isAudio = /\.(mp3|m4a|ogg|wav|opus)$/.test(n);
  const isImage = /\.(jpg|jpeg|png|gif|webp|bmp)$/.test(n);
  const isPdf = /\.pdf$/.test(n);
  const isText = isTextPreview(n);

  content.innerHTML = `
    <div style="text-align:center;padding:40px 20px;">
      <div class="preview-spinner"></div>
      <div style="margin-top:16px;color:var(--text-muted);font-size:0.95rem;">
        ${I18N.preview_loading || "Loading..."}
      </div>
    </div>`;

  modal.classList.add("open");

  let html = "";
  const streamUrl = `/api/stream/${msgId}`;
  const previewUrl = `/api/preview/${msgId}`;

  if (isText) {
    setTimeout(() => {
      fetch(`/api/preview/text/${msgId}`)
        .then(r => r.json().then(data => ({ ok: r.ok, data })))
        .then(({ ok, data }) => {
          if (!ok || data.error) {
            content.innerHTML = `<div style="padding:30px;color:var(--mu);">${escapeHtml(data.error || I18N.preview_failed || "Preview failed")}</div>`;
            return;
          }
          const body = data.kind === "markdown"
            ? `<div class="md-preview">${renderMarkdown(data.text)}</div>`
            : `<pre class="text-preview">${escapeHtml(data.text)}</pre>`;
          content.innerHTML = body + (data.truncated ? `<div class="preview-truncated">${escapeHtml(I18N.text_truncated || "Preview truncated")}</div>` : "");
        })
        .catch(e => {
          content.innerHTML = `<div style="padding:30px;color:var(--mu);">${escapeHtml(e.message)}</div>`;
        });
    }, 50);
    return;
  }

  if (isVideo) {
    html = `<video src="${streamUrl}" controls autoplay preload="metadata"
                  style="max-width:85vw;max-height:75vh;border-radius:10px;background:#000;">
            </video>`;
  } else if (isAudio) {
    html = `<audio src="${streamUrl}" controls autoplay
                  style="width:80%;margin-top:20px;"></audio>`;
  } else if (isImage) {
    html = `<img src="${previewUrl}" alt="${escapeHtml(name)}"
                 style="max-width:85vw;max-height:75vh;border-radius:10px;">`;
  } else if (isPdf) {
    html = `<iframe src="${previewUrl}"
                    style="width:85vw;height:75vh;border:none;border-radius:10px;"></iframe>`;
  } else {
    html = `<div style="padding:40px;color:var(--text-muted);">
              Preview not supported for this file type.
            </div>`;
  }

  // Small delay for smoother UX
  setTimeout(() => { content.innerHTML = html; }, 100);
}

function closePreview() {
  const modal = document.getElementById("preview-modal");
  if (!modal) return;
  modal.classList.remove("open");
  document.getElementById("preview-content").innerHTML = "";
}


// ============ Multi-select functions ============
function toggleSelect(id, checked) {
  if (checked) selectedFiles.add(id);
  else selectedFiles.delete(id);
  updateSelectionBar();
}

function updateSelectionBar() {
  const bar = document.getElementById("selection-bar");
  const count = document.getElementById("selected-count");
  if (!bar) return;
  if (selectedFiles.size === 0) {
    bar.style.display = "none";
  } else {
    bar.style.display = "flex";
    if (count) count.textContent = selectedFiles.size;
  }
}

function clearSelection() {
  selectedFiles.clear();
  document.querySelectorAll(".tile.sel").forEach(t => t.classList.remove("sel"));
  updateSelectionBar();
}

async function bulkDelete() {
  if (selectedFiles.size === 0) return;
  if (!confirm((I18N.confirm_delete_all || "Delete selected files?") + ` (${selectedFiles.size})`)) return;

  const ids = [...selectedFiles];
  let ok = 0, fail = 0;
  for (const id of ids) {
    try {
      const res = await fetch(`/api/delete/${id}`, { method: "POST" });
      const data = await res.json();
      if (data.ok) ok++;
      else fail++;
    } catch (e) { fail++; }
  }
  toast(`Deleted: ${ok}, failed: ${fail}`, ok > 0 ? "success" : "error");
  selectedFiles.clear();
  loadFiles();
}

async function bulkDownload() {
  if (selectedFiles.size === 0) return;
  const ids = [...selectedFiles];
  toast(`${I18N.download_starting || "Starting downloads"}: ${ids.length}...`, "success");
  // Download one by one with a small delay
  for (let i = 0; i < ids.length; i++) {
    await downloadFile(ids[i], true);
    await new Promise(r => setTimeout(r, 1000));
  }
}


// ============ Move files ============
let moveFoldersAll = [];

async function bulkMove() {
  if (selectedFiles.size === 0) return;
  document.getElementById("move-modal")?.classList.add("open");
  document.getElementById("move-search").value = "";
  document.getElementById("move-new-folder").value = "";

  try {
    const res = await fetch("/api/folders/list");
    const data = await res.json();
    moveFoldersAll = data.folders || [];
  } catch (e) {
    moveFoldersAll = [];
  }
  renderMoveFolders("");
}


function renderMoveFolders(filter) {
  const container = document.getElementById("move-folders");
  if (!container) return;
  const q = (filter || "").toLowerCase();

  const items = [
    { path: "", label: "" + (I18N.home || "Home") },
    ...moveFoldersAll
      .filter(f => !q || f.toLowerCase().includes(q))
      .map(f => ({ path: f, label: "" + f })),
  ];

  container.innerHTML = items.map(it => `
    <div class="move-folder-item" data-path="${escapeHtml(it.path)}">
      ${escapeHtml(it.label)}
    </div>
  `).join("");
  container.querySelectorAll(".move-folder-item").forEach(div => {
    div.addEventListener("click", () => doMove(div.dataset.path || ""));
  });
}


function filterMoveFolders() {
  const q = document.getElementById("move-search").value;
  renderMoveFolders(q);
}


async function doMove(dest) {
  const ids = [...selectedFiles];
  if (!ids.length) return;
  try {
    const res = await fetch("/api/files/move", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ids: ids, dest: dest }),
    });
    const data = await res.json();
    if (!data.ok) throw new Error(data.error || "failed");
    toast(`${I18N.moved || "Moved"}: ${data.moved}`, "success");
    selectedFiles.clear();
    closeMove();
    loadFiles();
  } catch (e) {
    toast("Error: " + e.message, "error");
  }
}


async function moveToNew() {
  const name = document.getElementById("move-new-folder").value.trim();
  if (!name) return;
  // create folder first
  try {
    const res = await fetch("/api/folders/create", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ parent: "", name: name }),
    });
    const data = await res.json();
    if (!data.ok) throw new Error(data.error || "failed");
    await doMove(data.path);
  } catch (e) {
    toast("Error: " + e.message, "error");
  }
}


function closeMove() {
  document.getElementById("move-modal")?.classList.remove("open");
}


// ============================================================
// Settings + Proxy functions (restored)
// ============================================================

// ---------- Settings ----------
function showSettings() {
  const modal = document.getElementById("settings-modal");
  if (!modal) return;
  modal.classList.add("open");
  loadSettings();
}

function closeSettings() {
  document.getElementById("settings-modal")?.classList.remove("open");
}

async function loadSettings() {
  loadLanStatus();
  loadBackups();
  try {
    const res = await fetch("/api/settings");
    const data = await res.json();
    const input = document.getElementById("pwd-input");
    if (input) {
      input.placeholder = data.password_set
        ? (I18N.settings_pwd_set || "(set)") + " " + (I18N.settings_pwd_placeholder || "")
        : (I18N.settings_pwd_placeholder || "Enter new password");
      input.value = "";
    }
    const ownerInput = document.getElementById("owner-input");
    const ownerStatus = document.getElementById("owner-status");
    if (ownerInput) ownerInput.value = data.owner_id || "";
    if (ownerStatus) {
      ownerStatus.textContent = data.owner_id
        ? "" + data.owner_id
        : "Not set";
    }
    const apiIdInput = document.getElementById("api-id-input");
    const apiHashInput = document.getElementById("api-hash-input");
    const apiStatus = document.getElementById("api-credentials-status");
    if (apiIdInput) apiIdInput.value = data.api_id || "";
    if (apiHashInput) apiHashInput.value = data.api_hash || "";
    if (apiStatus) {
      apiStatus.textContent = data.api_id_set
        ? "Custom API credentials"
        : "Using default Telegram Desktop key (2040)";
    }
    const encNames = document.getElementById("encrypt-names-toggle");
    if (encNames) encNames.checked = data.encrypt_names !== false;
    const kc = document.getElementById("keychain-status");
    if (kc) kc.textContent = data.keychain ? (I18N.keychain_on || "") : (I18N.keychain_off || "");
    loadTrash();
    loadShares();
    loadSyncStatus();
  } catch (e) {
    console.warn("[zzoDrive] loadSettings failed:", e);
  }
}

async function savePassword() {
  const pwd = document.getElementById("pwd-input")?.value || "";
  if (!pwd) {
    toast("Enter a password first", "error");
    return;
  }
  try {
    const res = await fetch("/api/settings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ password: pwd }),
    });
    const data = await res.json();
    if (!res.ok || data.error) throw new Error(data.error || "failed");
    toast(I18N.toast_pwd_saved || "Password saved", "success");
    const input = document.getElementById("pwd-input");
    if (input) input.value = "";
    loadSettings();
  } catch (e) {
    toast("Error: " + e.message, "error");
  }
}

async function saveOwner() {
  const input = document.getElementById("owner-input");
  const raw = (input?.value || "").trim();
  if (raw && !/^[0-9]+$/.test(raw)) {
    toast("Owner ID must be numeric", "error");
    return;
  }
  try {
    const res = await fetch("/api/settings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ owner_id: raw }),
    });
    const data = await res.json();
    if (!res.ok || data.error) throw new Error(data.error || "failed");
    toast(raw ? "Owner ID saved" : "Owner ID cleared", "success");
    loadSettings();
  } catch (e) {
    toast("Error: " + e.message, "error");
  }
}


async function saveApiCredentials() {
  const idVal = (document.getElementById("api-id-input")?.value || "").trim();
  const hashVal = (document.getElementById("api-hash-input")?.value || "").trim();
  if (idVal && !/^[0-9]+$/.test(idVal)) {
    toast("API ID must be numeric", "error");
    return;
  }
  if (hashVal && !/^[0-9a-fA-F]{32}$/.test(hashVal)) {
    toast("API Hash must be 32 hex chars", "error");
    return;
  }
  try {
    const res = await fetch("/api/settings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ api_id: idVal, api_hash: hashVal }),
    });
    const data = await res.json();
    if (!res.ok || data.error) throw new Error(data.error || "failed");
    toast(idVal ? "API credentials saved" : "API credentials cleared", "success");
    loadSettings();
  } catch (e) {
    toast("Error: " + e.message, "error");
  }
}

async function clearPassword() {
  if (!confirm(I18N.confirm_clear_pwd || "Clear encryption password?")) return;
  try {
    const res = await fetch("/api/settings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ password: "" }),
    });
    const data = await res.json();
    if (!res.ok || data.error) throw new Error(data.error || "failed");
    toast(I18N.toast_pwd_cleared || "Password cleared", "success");
    loadSettings();
  } catch (e) {
    toast("Error: " + e.message, "error");
  }
}

async function resetIndex() {
  if (!confirm(I18N.confirm_reset || "Reset local index? Files on Telegram will NOT be deleted.")) return;
  try {
    const res = await fetch("/api/reset", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ confirm: true }),
    });
    const data = await res.json();
    if (!res.ok || data.error) throw new Error(data.error || "failed");
    toast(I18N.toast_index_reset || "Index reset", "success");
    loadFiles();
    loadBackups();
  } catch (e) {
    toast("Error: " + e.message, "error");
  }
}


// ---------- Backup & restore ----------

function fmtBackupSize(n) {
  if (n < 1024) return n + " B";
  if (n < 1024 * 1024) return (n / 1024).toFixed(1) + " KB";
  return (n / (1024 * 1024)).toFixed(1) + " MB";
}

async function loadBackups() {
  const box = document.getElementById("backup-list");
  if (!box) return;
  try {
    const res = await fetch("/api/backups");
    const data = await res.json();
    const items = data.backups || [];
    if (!items.length) {
      box.textContent = I18N.backup_none || "No backups yet";
      return;
    }
    box.replaceChildren();
    box.dir = "ltr";
    items.slice(0, 8).forEach(function (b) {
      const row = document.createElement("div");
      row.style.cssText = "display:flex;justify-content:space-between;gap:10px;padding:4px 0;border-bottom:1px solid rgba(127,127,127,.15);";
      const name = document.createElement("span");
      name.textContent = b.name;
      name.style.cssText = "overflow-wrap:anywhere;";
      const meta = document.createElement("span");
      meta.textContent = fmtBackupSize(b.size || 0);
      meta.style.whiteSpace = "nowrap";
      row.append(name, meta);
      box.append(row);
    });
  } catch (e) {
    console.warn("[zzoDrive] loadBackups failed:", e);
  }
}

async function createBackup() {
  try {
    const res = await fetch("/api/backups", { method: "POST" });
    const data = await res.json();
    if (!res.ok || data.error) throw new Error(data.error || "failed");
    toast(I18N.backup_created || "Backup created", "success");
    loadBackups();
  } catch (e) {
    toast("Error: " + e.message, "error");
  }
}

function exportIndex() {
  window.location.href = "/api/index/export";
}

async function importIndex(mode) {
  const input = document.getElementById("import-file");
  const file = input && input.files && input.files[0];
  if (!file) {
    toast(I18N.backup_pick_file || "Choose a JSON file first", "error");
    return;
  }
  if (mode === "replace" && !confirm(I18N.backup_import_confirm || "Replace the current index with this file?")) return;
  try {
    let parsed;
    try {
      parsed = JSON.parse(await file.text());
    } catch (e) {
      throw new Error(I18N.backup_import_failed || "Import failed");
    }
    const res = await fetch("/api/index/import", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mode: mode, data: parsed }),
    });
    const data = await res.json();
    if (!res.ok || data.error) throw new Error(data.error || "failed");
    toast((I18N.backup_imported || "Imported") + ": " + data.imported, "success");
    if (input) input.value = "";
    loadFiles();
    loadBackups();
  } catch (e) {
    toast("Error: " + e.message, "error");
  }
}


// ---------- Proxy ----------

function closeProxy() {
  document.getElementById("proxy-modal")?.classList.remove("open");
}

async function saveProxy() {
  const proxy = document.getElementById("proxy-input")?.value.trim() || "";
  const enabled = document.getElementById("proxy-enabled-toggle")?.checked ?? true;

  try {
    const res = await fetch("/api/proxy", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ proxy: proxy, enabled: enabled }),
    });
    const data = await res.json();
    if (!res.ok || !data.ok) throw new Error(data.error || "failed");
    toast(I18N.toast_proxy_saved || "Proxy saved", "success");
    setTimeout(() => window.location.reload(), 800);
  } catch (e) {
    toast((I18N.toast_proxy_test_fail || "Failed") + ": " + e.message, "error");
  }
}

async function testProxy() {
  const proxy = document.getElementById("proxy-input")?.value.trim() || "";
  toast(I18N.status_uploading || "Testing...", "success");
  try {
    const res = await fetch("/api/proxy/test", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ proxy: proxy }),
    });
    const data = await res.json();
    if (!res.ok || !data.ok) throw new Error(data.error || "failed");
    toast(I18N.toast_proxy_test_ok || "Connection OK", "success");
  } catch (e) {
    toast((I18N.toast_proxy_test_fail || "Failed") + ": " + e.message, "error");
  }
}

async function toggleProxyEnabled() {
  const enabled = document.getElementById("proxy-enabled-toggle")?.checked ?? false;
  try {
    const res = await fetch("/api/proxy/toggle", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ enabled: enabled }),
    });
    const data = await res.json();
    if (!res.ok || !data.ok) throw new Error(data.error || "failed");
    toast(enabled ? "Proxy ON" : "Proxy OFF", "success");
  } catch (e) {
    toast("Error: " + e.message, "error");
  }
}

async function clearProxy() {
  if (!confirm(I18N.confirm_clear_proxy || "Remove proxy?")) return;
  try {
    const res = await fetch("/api/proxy", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ proxy: "" }),
    });
    const data = await res.json();
    if (!res.ok || !data.ok) throw new Error(data.error || "failed");
    toast(I18N.toast_proxy_cleared || "Proxy removed", "success");
    setTimeout(() => window.location.reload(), 800);
  } catch (e) {
    toast("Error: " + e.message, "error");
  }
}


// ---------- generic close-on-backdrop ----------
document.addEventListener("click", (e) => {
  if (!e.target.classList?.contains("modal")) return;
  if (e.target.id === "upload-modal") {
    closeUpload();
    return;
  }
  e.target.classList.remove("open");
});


// ---------- Event delegation for file actions (safer than inline onclick) ----------
document.addEventListener("change", (e) => {
  if (e.target.matches(".file-check")) {
    const id = parseInt(e.target.dataset.id, 10);
    toggleSelect(id, e.target.checked);
  }
});

document.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-action]");
  if (!btn) return;
  const action = btn.dataset.action;
  const id = parseInt(btn.dataset.id, 10);
  const name = btn.dataset.name || "";

  if (action === "preview") {
    e.preventDefault();
    showPreview(id, name);
  } else if (action === "download") {
    e.preventDefault();
    downloadFile(id);
  } else if (action === "delete") {
    e.preventDefault();
    deleteFile(id);
  } else if (action === "rename-folder") {
    e.preventDefault();
    renameFolder(btn.dataset.path || "");
  } else if (action === "delete-folder") {
    e.preventDefault();
    deleteFolder(btn.dataset.path || "");
  } else if (action === "goto-folder") {
    e.preventDefault();
    goToFolder(btn.dataset.path || "");
  }
});


// ============ LAN mode ============
async function loadLanStatus() {
  try {
    const res = await fetch("/api/lan/token");
    const data = await res.json();
    const statusEl = document.getElementById("lan-status");
    const tokenBox = document.getElementById("lan-token-box");
    if (!statusEl) return;

    if (data.enabled) {
      statusEl.innerHTML = `<span style="color:var(--success);font-weight:600;">● ${I18N.lan_active || "LAN access is ON"}</span>`;
      if (tokenBox) {
        tokenBox.style.display = "block";
        tokenBox.textContent = data.token || "";
      }
      document.getElementById("lan-enable-btn").style.display = "none";
      document.getElementById("lan-regen-btn").style.display = "";
      document.getElementById("lan-disable-btn").style.display = "";
    } else {
      statusEl.innerHTML = `<span style="color:var(--text-muted);">○ ${I18N.lan_off || "LAN access is OFF (local only)"}</span>`;
      if (tokenBox) tokenBox.style.display = "none";
      document.getElementById("lan-enable-btn").style.display = "";
      document.getElementById("lan-regen-btn").style.display = "none";
      document.getElementById("lan-disable-btn").style.display = "none";
    }
  } catch (e) {
    console.warn("[zzoDrive] loadLanStatus:", e);
  }
}

async function enableLan() {
  try {
    const res = await fetch("/api/lan/enable", { method: "POST" });
    const data = await res.json();
    if (!data.ok) throw new Error(data.error || "failed");
    toast(I18N.lan_enabled || "LAN access enabled", "success");
    loadLanStatus();
  } catch (e) {
    toast("Error: " + e.message, "error");
  }
}

async function regenLan() {
  if (!confirm(I18N.lan_regen_confirm || "Regenerate token? Old links will stop working.")) return;
  try {
    const res = await fetch("/api/lan/token", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action: "regenerate" }),
    });
    const data = await res.json();
    if (!data.ok) throw new Error(data.error || "failed");
    toast(I18N.lan_regen_done || "New token generated", "success");
    loadLanStatus();
  } catch (e) {
    toast("Error: " + e.message, "error");
  }
}

async function disableLan() {
  if (!confirm(I18N.lan_disable_confirm || "Disable LAN access?")) return;
  try {
    const res = await fetch("/api/lan/token", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action: "disable" }),
    });
    const data = await res.json();
    if (!data.ok) throw new Error(data.error || "failed");
    toast(I18N.lan_disabled || "LAN access disabled", "success");
    loadLanStatus();
  } catch (e) {
    toast("Error: " + e.message, "error");
  }
}

// ============================================================
// Proxy display: mask + copy
// ============================================================
function maskProxy(url) {
  if (!url || url === "—" || url.length < 20) return url || "—";
  const head = url.slice(0, 20);
  const tail = url.slice(-8);
  const stars = "•".repeat(Math.min(12, Math.max(4, url.length - 30)));
  return head + "  " + stars + "  " + tail;
}

function copyProxy() {
  const el = document.getElementById("proxy-current");
  if (!el) return;
  const real = el.dataset.full || el.textContent.trim();
  if (!real || real === "—") return;
  navigator.clipboard.writeText(real).then(
    () => toast(I18N.copied || "Copied!", "success"),
    () => toast("Copy failed", "error")
  );
}

// Override showProxy to display masked

// ============================================================
// Power Save Mode
// ============================================================


// ============================================================
// Saved proxies (multi-proxy manager)
// ============================================================

function maskProxyShort(url) {
  if (!url || url.length < 24) return url || "";
  return url.slice(0, 22) + "…" + url.slice(-6);
}

async function loadProxyList() {
  const list = document.getElementById("proxy-list");
  if (!list) return;

  try {
    const [proxiesRes, toggleRes] = await Promise.all([
      fetch("/api/proxies"),
      fetch("/api/proxy"),
    ]);
    const data = await proxiesRes.json();
    const toggleData = await toggleRes.json();

    // update master toggle
    const toggleEl = document.getElementById("proxy-enabled-toggle");
    if (toggleEl) toggleEl.checked = toggleData.enabled !== false;

    const items = data.proxies || [];
    if (!items.length) {
      list.innerHTML = `<div class="loading-small">${I18N.no_proxies || "No saved proxies yet"}</div>`;
      return;
    }

    list.innerHTML = items.map(p => `
      <div class="proxy-item ${p.active ? "active" : ""}" data-id="${p.id}"
           onclick="activateProxy('${p.id}')">
        <div class="proxy-radio"></div>
        <div class="proxy-info">
          <div class="proxy-name">
            ${escapeHtml(p.name)}
            ${p.active ? `<span class="proxy-badge">${I18N.active || "Active"}</span>` : ""}
          </div>
          <div class="proxy-url-mask" title="${escapeHtml(p.url)}">${escapeHtml(maskProxyShort(p.url))}</div>
        </div>
        <div class="proxy-actions">
          <button class="proxy-delete" title="${I18N.delete_all || "Delete"}"
                  onclick="event.stopPropagation(); deleteProxy('${p.id}')">
            <svg><use href="#i-trash"/></svg>
          </button>
        </div>
      </div>
    `).join("");
  } catch (e) {
    list.innerHTML = `<div class="loading-small">Error: ${e.message}</div>`;
  }
}

async function addProxy() {
  const nameEl = document.getElementById("new-proxy-name");
  const urlEl = document.getElementById("new-proxy-url");
  const name = nameEl ? nameEl.value.trim() : "";
  const url = urlEl ? urlEl.value.trim() : "";

  if (!url) {
    toast(I18N.proxy_url_required || "Proxy URL is required", "error");
    return;
  }

  try {
    const res = await fetch("/api/proxies", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: name || "Proxy", url: url }),
    });
    const data = await res.json();
    if (!data.ok) throw new Error(data.error || "failed");

    if (nameEl) nameEl.value = "";
    if (urlEl) urlEl.value = "";
    toast(I18N.proxy_saved_short || "Proxy saved", "success");
    loadProxyList();
  } catch (e) {
    toast("Error: " + e.message, "error");
  }
}

async function activateProxy(id) {
  try {
    const res = await fetch(`/api/proxies/${id}/activate`, { method: "POST" });
    const data = await res.json();
    if (data.ok) {
      toast(I18N.proxy_activated || "Proxy activated", "success");
      loadProxyList();
    } else {
      toast((I18N.proxy_test_fail || "Failed") + ": " + (data.error || "?"), "error");
      loadProxyList();
    }
  } catch (e) {
    toast("Error: " + e.message, "error");
  }
}

async function deleteProxy(id) {
  if (!confirm(I18N.confirm_delete_proxy || "Delete this proxy?")) return;
  try {
    await fetch(`/api/proxies/${id}`, { method: "DELETE" });
    toast(I18N.proxy_deleted || "Proxy deleted", "success");
    loadProxyList();
  } catch (e) {
    toast("Error: " + e.message, "error");
  }
}

async function testCurrentProxyInput() {
  const urlEl = document.getElementById("new-proxy-url");
  const url = urlEl ? urlEl.value.trim() : "";
  if (!url) {
    toast(I18N.proxy_url_required || "Proxy URL is required", "error");
    return;
  }
  toast(I18N.testing || "Testing...", "success");
  try {
    const res = await fetch("/api/proxy/test", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ proxy: url }),
    });
    const data = await res.json();
    if (data.ok) {
      toast(I18N.proxy_test_ok || "Connection OK", "success");
    } else {
      toast((I18N.proxy_test_fail || "Failed") + ": " + (data.error || "?"), "error");
    }
  } catch (e) {
    toast("Error: " + e.message, "error");
  }
}

// override showProxy
async function showProxy() {
  const modal = document.getElementById("proxy-modal");
  if (!modal) return;
  modal.classList.add("open");
  loadProxyList();
}

// ============================================================
// Auto-refresh when files change (sync from Telegram)
// ============================================================
let _lastFileSignature = "";
let _autoRefreshTimer = null;

async function checkForNewFiles() {
  if (document.hidden) return; // no polling in background tabs
  // don't refresh while user is typing in search
  const searchEl = document.getElementById("search");
  if (searchEl && document.activeElement === searchEl) return;

  // don't refresh if a modal is open
  if (document.querySelector(".modal.open")) return;

  try {
    const res = await fetch("/api/stats");
    if (!res.ok) return;
    const data = await res.json();
    const sig = `${data.count}|${data.total_size}`;

    if (_lastFileSignature && sig !== _lastFileSignature) {
      console.log("[sync] Files changed:", _lastFileSignature, "→", sig);
      // reload the file list
      if (typeof loadFiles === "function") {
        loadFiles(searchEl ? searchEl.value : "");
      }
      if (typeof toast === "function") {
        toast("New file detected", "success");
      }
    }
    _lastFileSignature = sig;
  } catch (e) {
    // silent fail
  }
}

function startAutoRefresh() {
  if (_autoRefreshTimer) return;
  // initial signature
  checkForNewFiles();
  // poll every 8 seconds
  _autoRefreshTimer = setInterval(checkForNewFiles, 8000);
  console.log("[sync] Auto-refresh started (8s)");
}

// hook into DOMContentLoaded (append, not replace)
if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", () => {
    setTimeout(startAutoRefresh, 1500);
  });
} else {
  setTimeout(startAutoRefresh, 1500);
}

// ===== Apple-style settings tabs =====
function settingsTab(tab) {
  document.querySelectorAll('.settings-tab').forEach(function (t) {
    t.classList.toggle('active', t.dataset.tab === tab);
  });
  document.querySelectorAll('.settings-pane').forEach(function (p) {
    p.classList.toggle('active', p.dataset.pane === tab);
  });
}

// ===== Theme (Appearance) =====
function applyTheme(mode) {
  var html = document.documentElement;
  var dark = mode === "dark" || (mode === "auto" && matchMedia("(prefers-color-scheme: dark)").matches);
  html.setAttribute("data-theme", dark ? "dark" : "light");
  try { localStorage.setItem("zzodrive_theme", mode); } catch (e) {}
  document.querySelectorAll(".seg-btn[data-theme]").forEach(function (b) {
    b.classList.toggle("active", b.dataset.theme === mode);
  });
}
function setTheme(mode) {
  applyTheme(mode);
  var label = mode === "dark" ? (window.I18N && I18N.theme_dark) || "Dark" :
              mode === "light" ? (window.I18N && I18N.theme_light) || "Light" :
              (window.I18N && I18N.theme_auto) || "Auto";
  if (typeof toast === "function") toast(label, "success");
}
document.addEventListener("DOMContentLoaded", function () {
  var t = "auto";
  try { t = localStorage.getItem("zzodrive_theme") || "auto"; } catch (e) {}
  document.querySelectorAll(".seg-btn[data-theme]").forEach(function (b) {
    b.classList.toggle("active", b.dataset.theme === t);
  });
});

// follow the system theme live while in auto mode
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", function () {
  var t = "auto";
  try { t = localStorage.getItem("zzodrive_theme") || "auto"; } catch (e) {}
  if (t === "auto") applyTheme("auto");
});


// ============================================================
// Trash, shares, versions, local sync, maintenance (new)
// ============================================================
function showTrash() {
  showSettings();
  settingsTab("trash");
  loadTrash();
}

async function loadTrash() {
  const box = document.getElementById("trash-list");
  if (!box) return;
  try {
    const res = await fetch("/api/trash");
    const data = await res.json();
    const note = document.getElementById("trash-retention-note");
    if (note) note.textContent = (window.LANG === "fa" ? "نگهداری " : "Retention: ") + (data.retention_days || 30) + (window.LANG === "fa" ? " روز" : " days");
    if (!data.files || !data.files.length) {
      box.innerHTML = `<div class="muted">${escapeHtml(I18N.trash_empty || "Trash is empty")}</div>`;
      return;
    }
    box.innerHTML = data.files.map(f => `
      <div class="simple-row">
        <div class="simple-main">
          <strong>${escapeHtml(f.name)}</strong>
          <span class="muted">${escapeHtml(f.remote_path || "")} · ${escapeHtml(f.size_human || "")} · ${escapeHtml(String(f.days_left))} ${escapeHtml(I18N.trash_days_left || "days left")}</span>
        </div>
        <div class="simple-actions">
          <button type="button" class="btn btn-ghost" onclick="restoreTrash(${Number(f.msg_id)})">${escapeHtml(I18N.trash_restore || "Restore")}</button>
          <button type="button" class="btn btn-danger" onclick="purgeTrash(${Number(f.msg_id)})">${escapeHtml(I18N.trash_delete_forever || "Delete forever")}</button>
        </div>
      </div>`).join("");
  } catch (e) {
    box.innerHTML = `<div class="muted">${escapeHtml(e.message)}</div>`;
  }
}

async function restoreTrash(id) {
  try {
    const res = await fetch(`/api/trash/restore/${id}`, { method: "POST" });
    const data = await res.json();
    if (!res.ok) { toast(data.error || "Restore failed", "error"); return; }
    toast(I18N.trash_restored || "Restored", "success");
    loadTrash();
    loadFiles($("#search")?.value || "");
  } catch (e) { toast(e.message, "error"); }
}

async function purgeTrash(id) {
  if (!confirm(I18N.trash_delete_forever || "Delete forever?")) return;
  try {
    const res = await fetch(`/api/trash/${id}`, { method: "DELETE" });
    const data = await res.json();
    if (!res.ok) { toast(data.error || "Delete failed", "error"); return; }
    toast(I18N.trash_purged || "Deleted forever", "success");
    loadTrash();
  } catch (e) { toast(e.message, "error"); }
}

async function emptyTrash() {
  if (!confirm(I18N.trash_empty_confirm || "Empty Trash?")) return;
  try {
    const res = await fetch("/api/trash/empty", { method: "POST" });
    const data = await res.json();
    if (!res.ok) { toast(data.error || "Failed", "error"); return; }
    toast(I18N.trash_purged || "Trash emptied", "success");
    loadTrash();
  } catch (e) { toast(e.message, "error"); }
}

// ---------- Shares ----------
async function loadShares() {
  const box = document.getElementById("shares-list");
  if (!box) return;
  try {
    const res = await fetch("/api/shares");
    const data = await res.json();
    if (!data.shares || !data.shares.length) {
      box.innerHTML = `<div class="muted">${window.LANG === "fa" ? "هنوز پیوند اشتراکی ساخته نشده." : "No share links yet."}</div>`;
      return;
    }
    box.innerHTML = data.shares.map(s => {
      const status = s.expired ? (window.LANG === "fa" ? "منقضی" : "expired")
        : s.exhausted ? (window.LANG === "fa" ? "سقف دانلود" : "limit reached")
        : (window.LANG === "fa" ? "فعال" : "active");
      const dl = s.max_downloads ? `${s.downloads}/${s.max_downloads}` : `${s.downloads}`;
      return `<div class="simple-row">
        <div class="simple-main" style="flex:1;">
          <strong>${escapeHtml(s.name || ("#" + s.msg_id))}</strong>
          <span class="muted">${escapeHtml(status)} · ${escapeHtml(dl)} · ${s.has_code ? (window.LANG === "fa" ? "کددار" : "code") : ""} ${s.expires_at ? " · " + new Date(s.expires_at * 1000).toLocaleString() : ""}</span>
          <input class="share-link" readonly value="${escapeHtml(s.url)}" onclick="this.select()">
        </div>
        <div class="simple-actions">
          <button type="button" class="btn btn-ghost" onclick="copyShareUrl(${JSON.stringify(s.url).replace(/"/g, "&quot;")})">${window.LANG === "fa" ? "کپی" : "Copy"}</button>
          <button type="button" class="btn btn-danger" onclick="deleteShare(${JSON.stringify(s.token).replace(/"/g, "&quot;")})">${window.LANG === "fa" ? "حذف" : "Delete"}</button>
        </div>
      </div>`;
    }).join("");
  } catch (e) { box.innerHTML = `<div class="muted">${escapeHtml(e.message)}</div>`; }
}

let shareMsgId = null;
function showShareDialog(msgId, name) {
  shareMsgId = msgId;
  const modal = document.getElementById("share-modal");
  if (!modal) return;
  document.getElementById("share-file-name").textContent = name || "";
  document.getElementById("share-expires").value = "";
  document.getElementById("share-code").value = "";
  document.getElementById("share-max-downloads").value = "";
  const result = document.getElementById("share-result");
  result.style.display = "none";
  result.innerHTML = "";
  modal.classList.add("open");
}
function closeShareDialog() {
  document.getElementById("share-modal")?.classList.remove("open");
}
async function createShareLink() {
  if (!shareMsgId) return;
  const payload = {
    msg_id: shareMsgId,
    expires_days: document.getElementById("share-expires").value || null,
    code: document.getElementById("share-code").value || null,
    max_downloads: document.getElementById("share-max-downloads").value || null,
  };
  try {
    const res = await fetch("/api/shares", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) { toast(data.error || "Failed", "error"); return; }
    toast(I18N.share_created || "Share link created", "success");
    const result = document.getElementById("share-result");
    result.style.display = "flex";
    result.innerHTML = `<input class="share-link" readonly value="${escapeHtml(data.share.url)}" onclick="this.select()">
      <button type="button" class="btn btn-primary" onclick="copyShareUrl(${JSON.stringify(data.share.url).replace(/"/g, "&quot;")})">${window.LANG === "fa" ? "کپی پیوند" : "Copy link"}</button>`;
    loadShares();
  } catch (e) { toast(e.message, "error"); }
}
async function copyShareUrl(url) {
  try {
    await navigator.clipboard.writeText(url);
    toast(I18N.share_copied || "Link copied", "success");
  } catch (e) {
    window.prompt("Copy link:", url);
  }
}
async function deleteShare(token) {
  if (!confirm(I18N.share_confirm_delete || "Remove share link?")) return;
  try {
    const res = await fetch(`/api/shares/${encodeURIComponent(token)}`, { method: "DELETE" });
    const data = await res.json();
    if (!res.ok) { toast(data.error || "Failed", "error"); return; }
    toast(I18N.share_deleted || "Share link removed", "success");
    loadShares();
  } catch (e) { toast(e.message, "error"); }
}

// ---------- Versions ----------
let versionsMsgId = null;
function showVersions(msgId, name) {
  versionsMsgId = msgId;
  const modal = document.getElementById("versions-modal");
  if (!modal) return;
  document.getElementById("versions-title").textContent = name || "";
  const box = document.getElementById("versions-list");
  box.innerHTML = `<div class="muted">${escapeHtml(I18N.loading_short || "Loading...")}</div>`;
  modal.classList.add("open");
  loadVersions(msgId);
}
function closeVersions() {
  document.getElementById("versions-modal")?.classList.remove("open");
}
async function loadVersions(msgId) {
  const box = document.getElementById("versions-list");
  if (!box) return;
  try {
    const res = await fetch(`/api/versions/${msgId}`);
    const data = await res.json();
    if (!res.ok) { box.innerHTML = `<div class="muted">${escapeHtml(data.error || "Error")}</div>`; return; }
    const rows = [];
    const cur = data.current;
    rows.push(`<div class="simple-row">
      <div class="simple-main"><strong>${escapeHtml(cur.name)} <span class="muted">(${escapeHtml(I18N.versions_current || "current")})</span></strong>
      <span class="muted">${escapeHtml(cur.size_human || "")} · ${new Date((cur.uploaded_at || 0) * 1000).toLocaleString()}</span></div>
      <div class="simple-actions"><a class="btn btn-ghost" href="/api/download/${Number(cur.msg_id)}">${window.LANG === "fa" ? "دانلود" : "Download"}</a></div>
    </div>`);
    if (!data.versions || !data.versions.length) {
      rows.push(`<div class="muted">${escapeHtml(I18N.versions_empty || "No older versions yet")}</div>`);
    } else {
      for (const v of data.versions) {
        rows.push(`<div class="simple-row">
          <div class="simple-main"><strong>${escapeHtml(v.name)}</strong>
          <span class="muted">${escapeHtml(v.size_human || "")} · ${new Date((v.uploaded_at || 0) * 1000).toLocaleString()}${v.replaced_at ? " · " + new Date(v.replaced_at * 1000).toLocaleString() : ""}</span></div>
          <div class="simple-actions">
            <a class="btn btn-ghost" href="/api/versions/download/${Number(v.version_id)}">${window.LANG === "fa" ? "دانلود" : "Download"}</a>
            <button type="button" class="btn btn-ghost" onclick="restoreVersion(${Number(v.version_id)})">${escapeHtml(I18N.versions_restore || "Restore")}</button>
            <button type="button" class="btn btn-danger" onclick="deleteVersion(${Number(v.version_id)})">${escapeHtml(I18N.versions_delete || "Delete")}</button>
          </div>
        </div>`);
      }
    }
    box.innerHTML = rows.join("");
  } catch (e) { box.innerHTML = `<div class="muted">${escapeHtml(e.message)}</div>`; }
}
async function restoreVersion(vid) {
  if (!confirm(I18N.versions_confirm_restore || "Restore this version?")) return;
  try {
    const res = await fetch(`/api/versions/restore/${vid}`, { method: "POST" });
    const data = await res.json();
    if (!res.ok) { toast(data.error || "Failed", "error"); return; }
    toast(I18N.versions_restored || "Version restored", "success");
    if (versionsMsgId) loadVersions(versionsMsgId);
    loadFiles($("#search")?.value || "");
  } catch (e) { toast(e.message, "error"); }
}
async function deleteVersion(vid) {
  if (!confirm(I18N.versions_confirm_delete || "Delete this version?")) return;
  try {
    const res = await fetch(`/api/versions/${vid}`, { method: "DELETE" });
    const data = await res.json();
    if (!res.ok) { toast(data.error || "Failed", "error"); return; }
    toast(I18N.versions_deleted || "Version deleted", "success");
    if (versionsMsgId) loadVersions(versionsMsgId);
  } catch (e) { toast(e.message, "error"); }
}

// ---------- Encryption names / Keychain ----------
async function saveEncryptNames(enabled) {
  try {
    const res = await fetch("/api/settings", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ encrypt_names: !!enabled }),
    });
    const data = await res.json();
    if (!res.ok) { toast(data.error || "Failed", "error"); return; }
    toast(I18N.encrypt_names_saved || "Saved", "success");
  } catch (e) { toast(e.message, "error"); }
}

// ---------- Local folder sync ----------
async function loadSyncStatus() {
  try {
    const res = await fetch("/api/sync/status");
    const data = await res.json();
    const folder = document.getElementById("sync-folder-input");
    const remote = document.getElementById("sync-remote-input");
    if (folder && !folder.value) folder.value = data.folder || "";
    if (remote && !remote.value) remote.value = data.remote_prefix || "";
  } catch (e) { /* ignore */ }
}
async function saveSyncSettings() {
  const folder = document.getElementById("sync-folder-input")?.value || "";
  const remote_prefix = document.getElementById("sync-remote-input")?.value || "";
  try {
    const res = await fetch("/api/sync/settings", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ folder, remote_prefix }),
    });
    const data = await res.json();
    if (!res.ok) { toast(data.error || "Failed", "error"); return; }
    toast(I18N.sync_saved || "Saved", "success");
    await loadSyncStatus();
    return true;
  } catch (e) { toast(e.message, "error"); return false; }
}
function renderSyncReport(r) {
  const box = document.getElementById("sync-report");
  if (!box) return;
  box.style.display = "block";
  const plan = (r.plan || []).slice(0, 80).map(p => {
    let extra = p.reason ? ` — ${escapeHtml(p.reason)}` : "";
    return `<li><b>${escapeHtml(p.action)}</b>: ${escapeHtml(p.path)}${extra}</li>`;
  }).join("");
  const conflicts = (r.conflicts || []).map(c => `<li>${escapeHtml(c.path)} — ${escapeHtml(c.reason || "")}</li>`).join("");
  const errors = (r.errors || []).map(e => `<li>${escapeHtml(e.path)} — ${escapeHtml(e.error || "")}</li>`).join("");
  box.innerHTML = `<div><b>${r.dry_run ? (window.LANG === "fa" ? "پیش‌نمایش" : "Preview") : (window.LANG === "fa" ? "نتیجهٔ همگام‌سازی" : "Sync result")}</b></div>
    <div>${window.LANG === "fa" ? "آپلود" : "uploaded"}: ${r.uploaded || 0} · ${window.LANG === "fa" ? "دانلود" : "downloaded"}: ${r.downloaded || 0} · ${window.LANG === "fa" ? "بدون تغییر" : "unchanged"}: ${r.unchanged || 0} · ${window.LANG === "fa" ? "تداخل" : "conflicts"}: ${(r.conflicts || []).length} · ${window.LANG === "fa" ? "خطا" : "errors"}: ${(r.errors || []).length}</div>
    ${plan ? `<ul class="report-list">${plan}</ul>` : ""}
    ${conflicts ? `<div style="margin-top:8px;"><b>${window.LANG === "fa" ? "تداخل‌ها" : "Conflicts"}</b><ul class="report-list">${conflicts}</ul></div>` : ""}
    ${errors ? `<div style="margin-top:8px;"><b>${window.LANG === "fa" ? "خطاها" : "Errors"}</b><ul class="report-list">${errors}</ul></div>` : ""}`;
}
async function runSync(dryRun) {
  const folder = document.getElementById("sync-folder-input")?.value || "";
  const remote = document.getElementById("sync-remote-input")?.value || "";
  const saved = await saveSyncSettings();
  if (!saved) return;
  if (!folder) { toast(window.LANG === "fa" ? "اول پوشه محلی را وارد کنید" : "Enter a local folder first", "error"); return; }
  const box = document.getElementById("sync-report");
  if (box) { box.style.display = "block"; box.textContent = I18N.sync_running || "Syncing…"; }
  try {
    const res = await fetch("/api/sync/run", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ dry_run: !!dryRun, mirror_deletes: !!document.getElementById("sync-mirror-deletes")?.checked }),
    });
    const data = await res.json();
    if (!res.ok) { toast(data.error || "Sync failed", "error"); if (box) box.textContent = data.error || ""; return; }
    renderSyncReport(data);
    if (!dryRun) { toast(I18N.sync_done || "Sync finished", "success"); loadFiles($("#search")?.value || ""); }
  } catch (e) { toast(e.message, "error"); if (box) box.textContent = e.message; }
}

// ---------- Maintenance ----------
async function runMaintenance(apply, repair) {
  if (repair && !confirm(window.LANG === "fa" ? "تعمیر کامل ایندکس انجام شود؟ ردیف‌های بدون پیام حذف می‌شوند." : "Run full repair? Index rows without channel messages will be removed.")) return;
  if (apply && !repair && !confirm(window.LANG === "fa" ? "فایل‌های جاافتاده از کانال به ایندکس اضافه شوند؟" : "Add missing channel files to the index?")) return;
  const box = document.getElementById("maintenance-report");
  if (box) { box.style.display = "block"; box.textContent = I18N.maintenance_running || "Scanning channel…"; }
  try {
    const res = await fetch("/api/maintenance/scan", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ apply: !!apply, repair: !!repair }),
    });
    const data = await res.json();
    if (!res.ok) { toast(data.error || I18N.maintenance_error || "Failed", "error"); if (box) box.textContent = data.error || ""; return; }
    const fa = window.LANG === "fa";
    const missing = (data.missing_sample || []).map(m => `<li>${escapeHtml(m.remote_path || m.name)}</li>`).join("");
    const orphans = (data.orphans_sample || []).map(o => `<li>${escapeHtml(o.remote_path || o.name)} (#${o.msg_id})</li>`).join("");
    box.innerHTML = `<div><b>${fa ? "گزارش اسکن" : "Scan report"}</b></div>
      <div>${fa ? "فایل‌های اسکن‌شده" : "Scanned files"}: ${data.scanned_files} · ${fa ? "ایندکس" : "Index"}: ${data.index_count}</div>
      <div>${fa ? "جاافتاده" : "Missing"}: ${data.missing_count} · ${fa ? "بی‌پیام" : "Orphans"}: ${data.orphan_count} · ${fa ? "چانک ناقص" : "Broken chunks"}: ${data.broken_count} · ${fa ? "تکراری" : "Duplicates"}: ${data.duplicate_count}</div>
      ${data.applied ? `<div>${fa ? "اعمال شد" : "Applied"}: +${data.added} / -${data.removed}</div>` : ""}
      ${missing ? `<div style="margin-top:6px;"><b>${fa ? "نمونهٔ جاافتاده‌ها" : "Missing sample"}</b><ul class="report-list">${missing}</ul></div>` : ""}
      ${orphans ? `<div style="margin-top:6px;"><b>${fa ? "نمونهٔ بی‌پیام‌ها" : "Orphan sample"}</b><ul class="report-list">${orphans}</ul></div>` : ""}`;
    toast(I18N.maintenance_done || "Done", "success");
    if (data.applied) loadFiles($("#search")?.value || "");
  } catch (e) { toast(e.message, "error"); if (box) box.textContent = e.message; }
}
