(() => {
  const chat = document.querySelector("[data-chat]");
  const feed = chat.querySelector(".chat-feed");
  const status = chat.querySelector("#chat-status");
  const unread = chat.querySelector(".chat-unread");
  const form = chat.querySelector(".chat-form");
  const past = chat.dataset.past === "yes";
  const url = new URL(location.href);
  url.searchParams.set("messages", "1");
  let latest = feed.querySelector(".chat-window").dataset.latest;
  let refreshing = false;
  let queued = false;
  let jump = false;
  let left = false;

  const scrollToEnd = () => { feed.scrollTop = feed.scrollHeight; };
  const atEnd = () => feed.scrollHeight - feed.clientHeight - feed.scrollTop < 36;

  if (!past) scrollToEnd();

  function exitChat() {
    left = true;
    chat.replaceChildren();
    location.replace(chat.dataset.exit);
  }

  async function refresh(goToEnd = false) {
    jump ||= goToEnd;
    if (refreshing) {
      queued = true;
      return;
    }
    refreshing = true;
    try {
      const response = await fetch(url, {cache: "no-store"});
      if (left) return;
      if (response.redirected || response.status === 404 || response.status === 403) {
        exitChat();
        return;
      }
      if (!response.ok) throw new Error("Unable to load messages");
      const doc = new DOMParser().parseFromString(await response.text(), "text/html");
      const next = doc.querySelector(".chat-window");
      if (!next) throw new Error("Missing message list");
      if (left) return;
      if (jump || atEnd()) {
        feed.replaceChildren(next);
        latest = next.dataset.latest;
        unread.hidden = true;
        scrollToEnd();
        status.textContent = "Sohbet güncellendi.";
      } else if (next.dataset.latest !== latest) {
        unread.hidden = false;
        status.textContent = "Yeni ekip mesajları var.";
      }
    } catch {
      status.textContent = "Sohbet güncellenemedi. Bağlantı tekrar denenecek.";
      if (jump) unread.hidden = false;
    } finally {
      refreshing = false;
      if (queued && !left) {
        queued = false;
        refresh();
      } else {
        jump = false;
      }
    }
  }

  chat.addEventListener("chat-update", (event) => {
    const state = event.detail;
    if (state === null) {
      exitChat();
      return;
    }
    if (past || !state) return;
    form.hidden = !state.can_write;
    chat.querySelector(".chat-readonly").hidden = state.can_write;
    if (!state.can_write) chat.querySelector(".chat-error").hidden = true;
    if (state.latest !== latest) {
      if (atEnd()) refresh();
      else unread.hidden = false;
    }
  });
  unread?.addEventListener("click", () => refresh(true));
  if (!past) feed.addEventListener("scroll", () => {
    if (!unread.hidden && atEnd()) refresh(true);
  }, {passive: true});

  form?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const input = form.elements.body;
    const error = chat.querySelector(".chat-error");
    const button = form.querySelector("button");
    if (button.disabled) return;
    const draft = input.value;
    error.hidden = true;
    button.disabled = true;
    try {
      const response = await fetch(form.action, {
        method: "POST",
        body: new FormData(form),
        headers: {"X-Requested-With": "XMLHttpRequest"},
      });
      if (left) return;
      if (response.redirected || response.status === 404) {
        exitChat();
        return;
      }
      if (response.status === 403) throw new Error("Mesaj gönderilemedi. Oturumunu ve ekip rolünü kontrol et.");
      if (response.status === 400) throw new Error(await response.text());
      if (response.status !== 204) throw new Error("Mesaj gönderilemedi. Tekrar dene.");
      if (input.value === draft) input.value = "";
      await refresh(true);
    } catch (failure) {
      error.textContent = failure instanceof TypeError ? "Bağlantı kurulamadı. Mesaj taslağın duruyor." : failure.message;
      error.hidden = false;
    } finally {
      button.disabled = false;
    }
  });
})();
