function initBoard() {
  const controller = new AbortController();
  const {signal} = controller;
  const board = document.querySelector("[data-board]");
  const lists = [...board.querySelectorAll("[data-column]")];
  const csrfToken = document.querySelector("#board-token input").value;
  const sortables = [];
  const filters = document.querySelector("#filters");
  const summary = document.querySelector(".filter-summary");
  const people = document.querySelectorAll("[data-person]");
  const viewButtons = document.querySelectorAll("[data-layout]");
  const scenery = document.querySelector("[data-background]");
  const planning = initPlanning(board);
  let saving = false;

  function setLayout(layout) {
    board.hidden = planning.show(layout);
    board.classList.toggle("is-list", layout === "list");
    viewButtons.forEach((button) => {
      button.setAttribute("aria-pressed", button.dataset.layout === layout);
    });
  }

  function setPlain(plain) {
    document.body.classList.toggle("plain", plain);
    scenery.setAttribute("aria-pressed", plain);
  }

  setLayout(readPreference("ispanom-layout") || "board");
  setPlain(readPreference("ispanom-plain") === "true");
  viewButtons.forEach((button) => {
    button.addEventListener("click", () => {
      if (button.getAttribute("aria-pressed") === "true") return;
      const change = () => setLayout(button.dataset.layout);
      if (document.startViewTransition && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
        document.startViewTransition(change);
      } else {
        change();
      }
      savePreference("ispanom-layout", button.dataset.layout);
    });
  });
  scenery.addEventListener("click", () => {
    const plain = !document.body.classList.contains("plain");
    setPlain(plain);
    savePreference("ispanom-plain", plain);
    closeMenus();
  });

  function visibleCards(list) {
    return [...list.children].filter((card) => !card.hidden);
  }

  function updateCounts() {
    let total = 0;
    for (const list of lists) {
      const count = visibleCards(list).length;
      list.closest(".column").querySelector("[data-count]").textContent = count;
      total += count;
    }
    summary.querySelector("span").textContent = total ? total + " kart bulundu" : "Eşleşen kart yok";
  }

  function matchesDate(value, due, today) {
    if (!due) return true;
    if (due === "none") return !value;
    if (!value) return false;
    const date = new Date(value + "T00:00:00");
    if (due === "past") return date < today;
    if (due === "today") return date.getTime() === today.getTime();
    const end = new Date(today);
    end.setDate(end.getDate() + 7);
    return date >= today && date < end;
  }

  const searchable = new Map([...board.querySelectorAll(".task")].map((card) => [
    card, normalizeQuery(card.textContent + " " + card.dataset.assignee),
  ]));

  function filterCards() {
    const term = normalizeQuery(query.value);
    const {label, person, due, priority} = Object.fromEntries(new FormData(filters));
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    for (const [card, text] of searchable) {
      const info = card.dataset;
      card.hidden = !text.includes(term) || (label && (info.label || "-") !== label)
        || (priority && (info.priority || "-") !== priority)
        || (person && (info.assignee || "-") !== person) || !matchesDate(info.date, due, today);
    }
    people.forEach((button) => button.setAttribute("aria-pressed", button.dataset.person === person));
    filters.closest("details").classList.toggle("active", Boolean(label || person || due || priority));
    summary.hidden = !(label || person || due || priority || term);
    updateCounts();
    planning.refresh();
  }

  query.addEventListener("input", filterCards, {signal});
  filters.addEventListener("change", filterCards);
  filters.addEventListener("reset", () => requestAnimationFrame(filterCards));
  document.querySelector("#clear-query").addEventListener("click", () => {
    query.value = "";
    filters.reset();
    query.focus();
  });
  people.forEach((button) => {
    button.addEventListener("click", () => {
      const person = filters.elements.person;
      person.value = person.value === button.dataset.person ? "" : button.dataset.person;
      filterCards();
    });
  });
  document.querySelector(".more-people")?.addEventListener("click", () => {
    filters.closest("details").open = true;
    filters.elements.person.focus();
  });

  function placeCard(list, card, index) {
    const siblings = [...list.children].filter((child) => child !== card);
    list.insertBefore(card, siblings[index] ?? null);
  }

  async function saveMove(card, from, to, oldIndex) {
    const index = [...to.children].indexOf(card);
    if (from === to && oldIndex === index) return;
    saving = true;
    for (const sortable of sortables) sortable.option("disabled", true);
    updateCounts();
    try {
      const response = await fetch(board.dataset.moveUrl, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken },
        body: JSON.stringify({
          card: Number(card.dataset.card),
          column: Number(to.dataset.column),
          index,
        }),
      });
      if (!response.ok || response.redirected) throw new Error("Save failed");
      const { position, repeated } = await response.json();
      if (position !== index) placeCard(to, card, position);
      if (repeated) {
        rememberPosition();
        location.reload();
        return;
      }
      notify("Kart taşındı.");
    } catch {
      placeCard(from, card, oldIndex);
      notify("Taşıma kaydedilemedi. Panoyu yenileyip tekrar dene.", true);
    } finally {
      updateCounts();
      for (const sortable of sortables) sortable.option("disabled", false);
      saving = false;
    }
  }

  if (board.dataset.editable === "yes" && typeof Sortable !== "undefined") {
    for (const list of lists) {
      sortables.push(Sortable.create(list, {
        group: "board-cards",
        animation: matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 170,
        ghostClass: "task-ghost",
        delay: 170,
        delayOnTouchOnly: true,
        touchStartThreshold: 5,
        onEnd({ item, from, to, oldIndex }) {
          saveMove(item, from, to, oldIndex);
        },
      }));
    }
  }

  for (const handle of board.querySelectorAll(".drag-handle")) {
    handle.hidden = false;
    const task = handle.closest("[data-card]");
    task.style.viewTransitionName = "task-" + task.dataset.card;
    handle.addEventListener("click", () => {
      handle.focus();
      notify("Taşımak için yön tuşlarını kullan veya kartı sürükle.");
    });
    handle.addEventListener("keydown", async (event) => {
      if (!["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(event.key)) return;
      event.preventDefault();
      if (saving) return;

      const card = task;
      const from = card.parentElement;
      const listIndex = lists.indexOf(from);
      const oldIndex = [...from.children].indexOf(card);
      let to = from;
      let index = visibleCards(from).indexOf(card);
      switch (event.key) {
        case "ArrowUp": index -= 1; break;
        case "ArrowDown": index += 1; break;
        case "ArrowLeft": to = lists[listIndex - 1]; break;
        case "ArrowRight": to = lists[listIndex + 1]; break;
      }
      if (!to || index < 0 || (from === to && index >= visibleCards(to).length)) return;
      const siblings = visibleCards(to).filter((child) => child !== card);
      to.insertBefore(card, siblings[index] ?? null);
      handle.focus();
      await saveMove(card, from, to, oldIndex);
      if (document.activeElement === document.body) handle.focus();
    });
  }

  // Restore the area the user was working in after a server-rendered form submission.
  function rememberPosition(form) {
    const state = {
      board: board.dataset.board,
      left: board.scrollLeft,
      top: window.scrollY,
      column: form?.elements.column?.value,
      addColumn: form?.action.endsWith("/sutun/yeni/"),
      query: query.value,
      filters: Object.fromEntries(new FormData(filters)),
    };
    try {
      sessionStorage.setItem("ispanom-return", JSON.stringify(state));
    } catch {
      // The form still submits without session storage.
    }
  }
  document.addEventListener("submit", (event) => {
    if (event.defaultPrevented || event.target.matches(".composer")) return;
    if (editor.contains(event.target) || event.target.id === "board-token") rememberPosition(event.target);
  }, {signal});

  function restorePosition() {
    let state;
    try {
      state = JSON.parse(sessionStorage.getItem("ispanom-return"));
      sessionStorage.removeItem("ispanom-return");
    } catch {
      return;
    }
    if (state?.board !== board.dataset.board) return;
    query.value = state.query || "";
    for (const [name, value] of Object.entries(state.filters || {})) {
      const select = filters.elements.namedItem(name);
      if (select && [...select.options].some((option) => option.value === value)) select.value = value;
    }
    filterCards();
    board.scrollLeft = state.left;
    window.scrollTo(0, state.top);
    const column = state.addColumn ? lists.at(-1) : lists.find((item) => item.dataset.column === state.column);
    if (column) column.closest(".column").scrollIntoView({block: "nearest", inline: "nearest"});
  }
  restorePosition();
  window.addEventListener("pageshow", filterCards, {signal});

  document.addEventListener("board-refresh", (event) => {
    if (saving || window.Sortable?.active || document.querySelector("#main details[open]")) return;
    const fresh = event.detail;
    const focus = document.activeElement;
    const cardId = focus.closest("[data-card]")?.dataset.card;
    rememberPosition();
    controller.abort();
    sortables.forEach((sortable) => sortable.destroy());
    document.title = fresh.title;
    document.querySelector("#main").replaceChildren(...fresh.querySelector("#main").children);
    initBoard();
    if (cardId) {
      const target = focus.matches(".drag-handle") ? ".drag-handle" : ".task-body";
      document.querySelector(`[data-card="${cardId}"] ${target}`)?.focus({preventScroll: true});
    }
  }, {signal});
}

initBoard();
