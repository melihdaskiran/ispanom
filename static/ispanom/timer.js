(() => {
  const dialog = document.querySelector("#timer");
  const dock = document.querySelector(".timer-dock");
  const find = selector => dialog.querySelector(selector);
  const modes = [...dialog.querySelectorAll("[data-mode]")];
  const digits = find('[role="timer"]');
  const message = find("#timer-message");
  const channel = window.BroadcastChannel ? new BroadcastChannel("ispanom-timer") : null;
  let active = null;
  let report = null;
  let completed = null;
  let mode = "focus";
  let syncedAt = 0;
  let retryAt = 0;
  let writing = false;
  let serial = 0;
  let interval;
  document.documentElement.classList.add("has-timer");

  function format(seconds) {
    const units = [Math.floor(seconds / 60) % 60, seconds % 60];
    if (seconds >= 3600) units.unshift(Math.floor(seconds / 3600));
    return units.map(unit => String(unit).padStart(2, "0")).join(":");
  }

  function duration() {
    if (!active) return 0;
    const ms = active.elapsed + (active.paused ? 0 : Math.max(0, Date.now() - syncedAt));
    return active.limit ? Math.min(ms, active.limit) : ms;
  }

  function display(ms, limit) {
    return limit ? format(Math.ceil((limit - ms) / 1000)) : format(Math.floor(ms / 1000));
  }

  function tick() {
    const elapsed = duration();
    if (active) {
      const value = display(elapsed, active.limit);
      const counter = dock.querySelector("b");
      if (counter.textContent !== value) counter.textContent = value;
    }
    if (dialog.open && report) {
      const mine = active?.card === report.card;
      const ms = mine ? elapsed : 0;
      const limit = mine ? active.limit : Number(find('[data-mode="' + mode + '"]').dataset.limit || 0);
      digits.textContent = display(ms, limit);
      digits.classList.toggle("long", digits.textContent.length > 5);
      const fraction = limit ? 1 - ms / limit : (ms % 60000) / 60000;
      dialog.style.setProperty("--arc", (fraction * 100) + "%");
      const total = report.total + (mode === "break" ? 0 : ms);
      find("#timer-total").textContent = format(Math.floor(total / 1000));
    }
    if (active?.limit && elapsed >= active.limit && Date.now() >= retryAt && !writing) {
      retryAt = Date.now() + 4000;
      request(active.card, "expire");
    }
  }

  function paint() {
    dock.hidden = !active && !completed;
    if (completed) {
      dock.querySelector("strong").textContent = completed.title;
      dock.querySelector("small").textContent = completed.mode === "focus" ? "Pomodoro tamamlandı" : "Mola bitti";
      dock.querySelector("b").textContent = completed.mode === "focus" ? "Mola →" : "Odaklan →";
    }
    if (active) {
      dock.querySelector("strong").textContent = active.title;
      dock.querySelector("small").textContent = active.label + (active.paused ? " · Duraklatıldı" : "");
    }
    clearInterval(interval);
    if (active && !active.paused) interval = setInterval(tick, 500);
    if (dialog.open && report) {
      const mine = active?.card === report.card;
      if (mine) mode = active.mode;
      dialog.dataset.mode = mode;
      find("#timer-title").textContent = report.title;
      find("#timer-board").textContent = report.board;
      for (const button of modes) {
        button.disabled = !!active;
        button.setAttribute("aria-pressed", button.dataset.mode === mode);
      }
      find("#timer-state").textContent = !mine ? "Hazır" : active.paused ? "Duraklatıldı" : active.label;
      find("#timer-caption").textContent = {
        focus:"25 dk odak", break:"5 dk dinlenme", clock:"Geçen süre"
      }[mode];
      find('[data-action="start"]').hidden = !!active;
      find('[data-action="pause"]').hidden = !mine || active.paused;
      find('[data-action="resume"]').hidden = !mine || !active.paused;
      find('[data-action="finish"]').hidden = !mine;
      find("#timer-return").hidden = mine || !active;
      if (active && !mine) message.textContent = "Devam eden görev · " + active.title;
      find("#timer-rounds").textContent = report.rounds;
      const recent = find("ol");
      recent.replaceChildren();
      find(".timer-recent").hidden = !report.recent.length;
      for (const entry of report.recent) {
        const row = document.createElement("li");
        const date = new Date(entry.date).toLocaleString("tr", {
          day:"numeric", month:"short", hour:"2-digit", minute:"2-digit"
        });
        row.textContent = date + " · " + entry.mode;
        const value = document.createElement("b");
        value.textContent = format(Math.floor(entry.duration / 1000));
        row.append(value);
        recent.append(row);
      }
    }
    tick();
  }

  async function request(card, action = "", open = false) {
    if (writing) return;
    const id = ++serial;
    const before = active;
    const url = new URL(dialog.dataset.url, location.href);
    const options = {cache:"no-store"};
    if (action) {
      writing = true;
      options.method = "POST";
      options.body = new URLSearchParams({
        action, card, mode, session:active?.id || "",
        csrfmiddlewaretoken:find("[name=csrfmiddlewaretoken]").value
      });
    } else if (card) {
      url.searchParams.set("card", card);
    }

    try {
      const response = await fetch(url, options);
      if (id !== serial) return;
      if (response.status === 409) {
        writing = false;
        await request(card);
        return;
      }
      if (!response.ok) {
        if ([403, 404].includes(response.status)) {
          active = completed = null;
          dialog.close();
          paint();
        }
        throw new Error();
      }
      const state = await response.json();
      if (id !== serial) return;
      syncedAt = Date.now();
      active = state.active;
      if (active) completed = null;
      if (state.report && (open || state.report.card === report?.card)) report = state.report;
      message.textContent = "";
      if (open) {
        mode = completed?.card === report.card && completed.mode === "focus" ? "break" : "focus";
        completed = null;
        find(".timer-recent").open = false;
        if (!dialog.open) dialog.showModal();
      }
      if (action) channel?.postMessage("sync");
      if (before && !active && (action === "expire" || action === "finish")) {
        const ended = action === "expire";
        const result = before.mode === "break" ? "Mola bitti." :
          ended ? "Pomodoro tamamlandı. Mola verebilirsin." : "Çalışma süren kaydedildi.";
        if (dialog.open && report.card === before.card) {
          message.textContent = result;
          if (ended) mode = before.mode === "focus" ? "break" : "focus";
        } else if (ended) {
          completed = before;
        }
      }
      paint();
    } catch {
      if (id !== serial) return;
      const error = "Zamanlayıcıya ulaşılamadı. Tekrar dene.";
      if (dialog.open) message.textContent = error;
      else if (open || action) notify(error, true);
    } finally {
      if (action) writing = false;
    }
  }

  const sync = () => request(dialog.open ? report?.card : null);
  if (channel) channel.onmessage = sync;
  window.addEventListener("pageshow", sync);
  document.addEventListener("board-refresh", () => {
    if (active || dialog.open) sync();
  });
  document.addEventListener("visibilitychange", () => { if (!document.hidden) sync(); });
  document.addEventListener("click", event => {
    const launch = event.target.closest("[data-timer-card]");
    if (launch) request(launch.dataset.timerCard, "", true);
  });
  dock.onclick = find("#timer-return").onclick = () => request((active || completed).card, "", true);
  find(".icon-btn").onclick = () => dialog.close();
  for (const button of modes) {
    button.onclick = () => {
      if (writing) return;
      mode = button.dataset.mode;
      message.textContent = "";
      paint();
    };
  }
  for (const button of dialog.querySelectorAll("[data-action]")) {
    button.onclick = () => request(report.card, button.dataset.action);
  }
})();
