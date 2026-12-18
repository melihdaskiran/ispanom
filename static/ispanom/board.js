const board = document.querySelector("[data-board]");
const lists = [...board.querySelectorAll("[data-column]")];
const status = document.querySelector("#board-status");
const csrfToken = document.querySelector("#board-token input").value;
const sortables = [];
let saving = false;

function updateCounts() {
  for (const list of lists) {
    list.closest(".kanban-column").querySelector("[data-count]").textContent = list.children.length;
  }
}

function placeCard(list, card, index) {
  const siblings = [...list.children].filter((child) => child !== card);
  list.insertBefore(card, siblings[index] ?? null);
}

function showStatus(message, error = false) {
  status.textContent = message;
  status.classList.toggle("status-error", error);
}

async function saveMove(card, from, to, oldIndex, index) {
  if (from === to && oldIndex === index) {
    return;
  }

  saving = true;
  for (const sortable of sortables) sortable.option("disabled", true);
  updateCounts();
  showStatus("Kart taşınıyor…");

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
    const { position } = await response.json();
    if (position !== index) placeCard(to, card, position);
    showStatus("Kart taşındı.");
  } catch {
    placeCard(from, card, oldIndex);
    showStatus("Taşıma kaydedilemedi. Panoyu yenileyip tekrar dene.", true);
  } finally {
    updateCounts();
    for (const sortable of sortables) sortable.option("disabled", false);
    saving = false;
  }
}

if (typeof Sortable !== "undefined") {
  for (const list of lists) {
    sortables.push(Sortable.create(list, {
      group: "board-cards",
      handle: ".drag-handle",
      animation: 150,
      ghostClass: "task-ghost",
      onEnd({ item, from, to, oldDraggableIndex, newDraggableIndex }) {
        saveMove(item, from, to, oldDraggableIndex, newDraggableIndex);
      },
    }));
  }
}

for (const handle of board.querySelectorAll(".drag-handle")) {
  handle.hidden = false;
  handle.addEventListener("keydown", async (event) => {
    if (!["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(event.key)) return;
    event.preventDefault();
    if (saving) return;

    const card = handle.closest("[data-card]");
    const from = card.parentElement;
    const listIndex = lists.indexOf(from);
    const oldIndex = [...from.children].indexOf(card);
    let to = from;
    let index = oldIndex;

    switch (event.key) {
      case "ArrowUp": index -= 1; break;
      case "ArrowDown": index += 1; break;
      case "ArrowLeft": to = lists[listIndex - 1]; break;
      case "ArrowRight": to = lists[listIndex + 1]; break;
    }

    if (!to || index < 0 || (from === to && index >= to.children.length)) return;
    if (from !== to) index = Math.min(index, to.children.length);
    placeCard(to, card, index);
    handle.focus();
    await saveMove(card, from, to, oldIndex, index);
    if (document.activeElement === document.body) handle.focus();
  });
}
