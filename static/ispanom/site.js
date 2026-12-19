const editor = document.querySelector("#editor");
const help = document.querySelector("#help");
const query = document.querySelector("#query");
const notice = document.querySelector("#notice");
let noticeTimer;

function notify(message, error = false) {
  clearTimeout(noticeTimer);
  notice.textContent = message;
  notice.classList.toggle("error", error);
  noticeTimer = setTimeout(() => { notice.textContent = ""; }, error ? 6500 : 2200);
}

if (notice.textContent) notify(notice.textContent);

function readPreference(key) {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

function savePreference(key, value) {
  try {
    localStorage.setItem(key, value);
  } catch {
    // Browser storage can be disabled. The control still works on the current page.
  }
}

function normalizeQuery(value) {
  return value.toLocaleLowerCase("tr").normalize("NFD").replace(/\p{M}/gu, "").replaceAll("ı", "i").trim();
}

if (query) {
  if (/Mac|iPhone|iPad/.test(navigator.platform)) {
    document.querySelector(".search-box kbd").textContent = "⌘ K";
  }
  const tiles = document.querySelectorAll(".board-grid li");
  if (tiles.length) {
    query.addEventListener("input", () => {
      const term = normalizeQuery(query.value);
      tiles.forEach((item) => { item.hidden = !normalizeQuery(item.textContent).includes(term); });
      document.querySelector("#index-empty").hidden = [...tiles].some((item) => !item.hidden);
    });
  }
}

function closeMenus(except) {
  document.querySelectorAll("details.dropdown").forEach((menu) => {
    if (menu !== except) menu.open = false;
  });
}

document.addEventListener("keydown", (event) => {
  if (document.querySelector("dialog[open]")) return;
  if (event.key === "Escape") {
    document.querySelector("details[open] summary")?.focus();
    closeMenus();
  }
  if (query && (event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
    event.preventDefault();
    closeMenus();
    query.select();
    query.focus();
  }
  if (event.target.matches("input,textarea,select") || event.metaKey || event.ctrlKey || event.altKey) return;
  if (event.key.toLowerCase() === "n") document.querySelector("#new-card")?.click();
});

document.addEventListener("toggle", (event) => {
  const menu = event.target;
  if (!menu.matches("details.dropdown")) return;
  if (!menu.open) return;
  closeMenus(menu);
  const panel = menu.querySelector(".menu");
  panel.style.translate = "";
  const { left, right } = panel.getBoundingClientRect();
  const shift = Math.max(12 - left, Math.min(0, document.documentElement.clientWidth - 12 - right));
  panel.style.translate = shift + "px";
}, true);
document.addEventListener("click", (event) => closeMenus(event.target.closest(".dropdown")));
document.addEventListener("focusin", (event) => closeMenus(event.target.closest(".dropdown")));
document.querySelector("#open-help").addEventListener("click", () => help.showModal());
document.querySelectorAll("[data-show-password]").forEach((button) => {
  button.addEventListener("click", () => {
    const input = button.previousElementSibling;
    const show = input.type === "password";
    input.type = show ? "text" : "password";
    button.setAttribute("aria-pressed", show);
    button.setAttribute("aria-label", show ? "Parolayı gizle" : "Parolayı göster");
  });
});

// Keep the underlying text field usable when JavaScript is disabled.
function enhanceChecklist(root) {
  const field = root.querySelector("#id_checklist");
  if (!field) return;
  field.hidden = true;
  const steps = document.createElement("div");
  steps.className = "steps";
  const add = document.createElement("button");
  add.type = "button";
  add.className = "add-step";
  add.textContent = "+ Adım ekle";
  field.after(steps, add);
  const label = field.labels[0];
  label.removeAttribute("for");
  label.id = "steps-title";
  steps.setAttribute("role", "group");
  steps.setAttribute("aria-labelledby", label.id);

  function sync() {
    field.value = [...steps.children].map((row) => {
      const title = row.querySelector('input[type="text"]').value.trim();
      if (!title) return "";
      return (row.firstElementChild.checked ? "[x] " : "") + title;
    }).filter(Boolean).join("\n");
  }

  function addStep(line = "") {
    const row = document.createElement("div");
    row.className = "step";
    const done = document.createElement("input");
    done.type = "checkbox";
    done.checked = line.startsWith("[x] ");

    const title = document.createElement("input");
    title.type = "text";
    title.placeholder = "Adım yaz…";
    title.setAttribute("aria-label", "Adım");
    title.value = done.checked ? line.slice(4) : line;
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "icon-btn";
    remove.textContent = "×";
    const updateLabels = () => {
      done.setAttribute("aria-label", (title.value || "Adım") + " tamamlandı");
      remove.setAttribute("aria-label", (title.value || "Adım") + " adımını kaldır");
    };
    updateLabels();
    title.addEventListener("input", updateLabels);
    row.append(done, title, remove);
    steps.append(row);
    remove.addEventListener("click", () => {
      row.remove();
      sync();
      add.focus();
    });
    title.addEventListener("keydown", (event) => {
      if (event.key !== "Enter") return;
      event.preventDefault();
      if (title.value.trim()) addStep().focus();
    });
    return title;
  }
  field.value.split("\n").filter(Boolean).forEach(addStep);
  steps.addEventListener("input", sync);
  add.addEventListener("click", () => addStep().focus());
  field.form.addEventListener("submit", sync);
}

enhanceChecklist(document);
let pendingEditor;

async function openEditor(url, options = {}) {
  pendingEditor?.abort();
  const controller = new AbortController();
  pendingEditor = controller;
  try {
    const response = await fetch(url, {...options, signal: controller.signal});
    const page = new DOMParser().parseFromString(await response.text(), "text/html");
    const panel = page.querySelector("main .panel");
    if (!response.ok || !panel || !panel.querySelector("#editor-title")) {
      notify("Bu öğe açılamadı. Panoyu yenileyip tekrar dene.", true);
      return;
    }
    editor.replaceChildren(panel);
    editor.removeAttribute("data-modified");
    enhanceChecklist(editor);
    if (!editor.open) editor.showModal();
    editor.scrollTop = 0;
    const title = editor.querySelector("#id_title");
    if (title && !title.value) title.focus({preventScroll: true});
    else (editor.querySelector('[aria-invalid="true"]') || editor.querySelector("[data-close]"))?.focus({preventScroll: true});
  } catch (error) {
    if (error.name !== "AbortError") notify("Bağlantı kurulamadı. Tekrar dene.", true);
  }
}

document.addEventListener("click", (event) => {
  const link = event.target.closest("a[data-dialog]");
  if (document.querySelector("main #editor-title")) return;
  if (!link || event.defaultPrevented || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
  event.preventDefault();
  closeMenus();
  openEditor(link.href);
});
editor.addEventListener("input", () => { editor.dataset.modified = "true"; });
editor.addEventListener("submit", async (event) => {
  const form = event.target;
  if (!form.closest("[data-team-panel]") || form.closest(".leave-team")) return;
  event.preventDefault();
  if (editor.hasAttribute("aria-busy")) return;
  const body = new FormData(form, event.submitter);
  editor.setAttribute("aria-busy", "true");
  form.querySelectorAll("button").forEach(button => { button.disabled = true; });
  try {
    await openEditor(form.getAttribute("action"), {method: "POST", body});
  } finally {
    editor.removeAttribute("aria-busy");
    form.querySelectorAll("button").forEach(button => { button.disabled = false; });
  }
});
for (const panel of [help, editor]) {
  panel.addEventListener("click", (event) => {
    if (event.target.closest("[data-close]")) {
      event.preventDefault();
      panel.close();
    } else if (event.target === panel && !panel.dataset.modified) {
      const rect = panel.getBoundingClientRect();
      if (event.clientX < rect.left || event.clientX > rect.right ||
          event.clientY < rect.top || event.clientY > rect.bottom) panel.close();
    }
  });
}
editor.addEventListener("close", () => {
  pendingEditor?.abort();
  editor.replaceChildren();
});
