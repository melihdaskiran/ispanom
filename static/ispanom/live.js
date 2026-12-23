(() => {
  const bell = document.querySelector("[data-events]");
  const badge = document.querySelector("#badge");
  const url = new URL(bell.dataset.events, location.href);
  const board = document.querySelector("[data-board]");
  if (board) url.searchParams.set("board", board.dataset.board);
  const space = document.querySelector("[data-space]");
  if (space) url.searchParams.set("space", space.dataset.space);
  const inbox = document.querySelector("#inbox");
  const chat = document.querySelector("[data-chat]");
  if (chat) url.searchParams.set("chat", chat.dataset.chat);
  let inboxKey;
  let stream, timer, watchdog;
  let lastState, refreshing = false;

  async function pageAt(url) {
    const response = await fetch(url, {cache: "no-store"});
    if (!response.ok || response.redirected) return null;
    return new DOMParser().parseFromString(await response.text(), "text/html");
  }

  async function refreshMembers(page) {
    const panel = editor.querySelector("[data-team-panel]");
    const editing = () => editor.hasAttribute("aria-busy") || panel.querySelector(".manage[open]");
    if (!panel || panel.dataset.teamRevision === page.querySelector("[data-board]").dataset.teamRevision || editing()) return;
    const result = await pageAt(panel.dataset.teamPanel);
    const updated = result?.querySelector("[data-team-panel]");
    if (!updated || !panel.isConnected || editing()) return;
    if (panel.dataset.admin !== updated.dataset.admin || !panel.querySelector("#members")) {
      panel.replaceWith(updated);
    } else {
      // Preserve an invitation being typed while another user accepts theirs.
      panel.querySelector("#members").replaceWith(updated.querySelector("#members"));
      panel.dataset.teamRevision = updated.dataset.teamRevision;
    }
  }

  async function refresh(state) {
    lastState = state;
    badge.textContent = state.count;
    badge.hidden = !state.count;
    if (chat) chat.dispatchEvent(new CustomEvent("chat-update", {detail: state.chat}));
    if (refreshing) return;
    refreshing = true;
    try {
      if (inbox) {
        const key = JSON.stringify(state);
        if (key !== inboxKey) {
          const fresh = await pageAt(location.href);
          if (fresh?.querySelector("#inbox")) {
            document.querySelector("#main").replaceChildren(...fresh.querySelector("#main").children);
            inboxKey = key;
          }
        }
      }
      if (space && Number(space.dataset.revision) !== state.space) {
        if (state.space === null) return location.replace(document.querySelector(".brand").href);
        if (space.querySelector(".manage[open]")) return;
        const fresh = await pageAt(location.href);
        const grid = fresh?.querySelector("[data-space]");
        if (!grid) return;
        if (grid.dataset.admin !== space.dataset.admin) return location.reload();
        for (const id of ["#members", "#space-boards"]) {
          space.querySelector(id).replaceWith(grid.querySelector(id));
        }
        space.dataset.revision = grid.dataset.revision;
      }
      if (!board) return;
      if (state.revision === null) {
        location.replace(document.querySelector(".brand").href);
        return;
      }
      if (Number(document.querySelector("[data-board]").dataset.revision) === state.revision) {
        await refreshMembers(document);
        return;
      }
      const fresh = await pageAt(location.href);
      if (!fresh?.querySelector("[data-board]")) return;
      await refreshMembers(fresh);
      const discussion = editor.querySelector("[data-thread]");
      if (discussion) {
        const card = await pageAt(discussion.dataset.thread);
        if (!card || !card.querySelector(".thread-list")) {
          if (discussion.isConnected) editor.close();
        } else if (discussion.isConnected) {
          if (card.querySelector(".read-card") && editor.querySelector(".read-card")) {
            editor.querySelector(".read-card").replaceWith(card.querySelector(".read-card"));
          }
          // Replace only the history. Never overwrite a draft in the editor.
          discussion.querySelector(".thread-list").replaceWith(card.querySelector(".thread-list"));
        }
      }
      document.dispatchEvent(new CustomEvent("board-refresh", {detail: fresh}));
    } catch {
      // Retry on reconnect, keeping the last rendered state usable.
    } finally {
      refreshing = false;
      if (lastState !== state) refresh(lastState);
    }
  }

  function stop() {
    stream?.close();
    clearTimeout(timer);
    clearTimeout(watchdog);
  }

  async function poll() {
    stop();
    const once = new URL(url);
    once.searchParams.set("once", "1");
    try {
      const result = await fetch(once, {cache: "no-store"});
      if (result.status === 403) return location.replace(document.querySelector(".brand").href);
      if (result.ok) await refresh(await result.json());
    } catch {
      // Try again when connectivity returns.
    } finally {
      timer = setTimeout(poll, 3500);
    }
  }

  function connect() {
    stop();
    if (!window.EventSource) return poll();
    stream = new EventSource(url);
    // Some reverse proxies buffer streams. Fall back to ordinary requests.
    watchdog = setTimeout(poll, 5000);
    let received = false;
    stream.onmessage = (event) => {
      received = true;
      clearTimeout(watchdog);
      refresh(JSON.parse(event.data));
    };
    stream.onerror = () => {
      stop();
      timer = setTimeout(received ? connect : poll, 1000);
    };
  }
  window.addEventListener("pagehide", stop);
  window.addEventListener("pageshow", connect);
  document.addEventListener("toggle", (event) => {
    if (event.target.matches("#main details, #editor .manage") && !event.target.open && lastState) refresh(lastState);
  }, true);

  document.addEventListener("change", (event) => {
    if (!event.target.matches(".file-pick input")) return;
    const file = event.target.files[0];
    event.target.previousElementSibling.textContent = file?.name || "Dosya ekle · 5 MB";
  });
  document.addEventListener("submit", async (event) => {
    const form = event.target;
    if (!form.matches(".composer")) return;
    event.preventDefault();
    const button = form.querySelector("button");
    const error = form.querySelector("[role=alert]");
    if (button.disabled) return;
    button.disabled = true;
    error.textContent = "";
    try {
      const result = await fetch(form.action, {
        method: "POST", body: new FormData(form), headers: {"X-Requested-With": "XMLHttpRequest"},
      });
      if (result.status === 400 && result.headers.get("content-type")?.startsWith("text/plain")) {
        error.textContent = await result.text();
        return;
      }
      if (!result.ok || result.redirected) throw new Error();
      const page = new DOMParser().parseFromString(await result.text(), "text/html");
      form.nextElementSibling.replaceWith(page.querySelector(".thread-list"));
      form.reset();
      form.querySelector(".file-pick span").textContent = "Dosya ekle · 5 MB";
    } catch {
      error.textContent = "Gönderilemedi. Erişimini ve bağlantını kontrol et.";
    } finally {
      button.disabled = false;
    }
  });
})();
