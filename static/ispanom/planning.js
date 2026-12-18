// Keep the Kanban DOM as the single source for filters, card links and live updates.
function initPlanning(board) {
  const panel = document.querySelector(".planning");
  const key = "planning-month-" + board.dataset.board;
  const month = new Date();
  month.setDate(1);
  try {
    const saved = sessionStorage.getItem(key);
    if (saved && Number.isFinite(new Date(Number(saved)).getTime())) month.setTime(Number(saved));
  } catch {
    // Storage disabled. Keep month navigation in memory.
  }
  let layout;

  function element(parent, tag, text = "", style = "") {
    const node = document.createElement(tag);
    node.textContent = text;
    node.className = style;
    parent.append(node);
    return node;
  }

  function iso(date) {
    return [date.getFullYear(), date.getMonth()+1, date.getDate()]
      .map(n => String(n).padStart(2,"0")).join("-");
  }

  function task(parent, item) {
    const link = element(parent, "a", "", "plan-task " + item.priority);
    link.href = item.href;
    link.dataset.dialog = "";
    link.title = item.title;
    element(link, "span", item.title);
    return link;
  }

  function summary(groups, items, today) {
    const open = items.filter(item => !item.done);
    const done = items.length - open.length;
    const percent = items.length ? Math.round(done / items.length * 100) : 0;
    const late = open.filter(item => item.date && item.date < today);
    const stats = element(panel, "div", "", "stats");
    for (const [label, count] of [["Toplam görev",items.length],["Açık",open.length],
        ["Tamamlandı",done],["Geciken",late.length]]) {
      const block = element(stats, "div");
      element(block, "span", label);
      element(block, "strong", count);
    }
    const grid = element(panel, "div", "", "summary-grid");
    const chart = element(grid, "section");
    element(chart, "h2", "Sütun dağılımı");
    const ring = element(chart, "div", "%" + percent, "ring");
    ring.style.setProperty("--progress", percent + "%");
    ring.title = "Tamamlanma oranı";
    for (const group of groups) {
      const row = element(chart, "div", "", "distribution");
      element(row, "span", group.name);
      const bar = element(row, "progress");
      bar.max = items.length || 1;
      bar.value = group.cards.length;
      bar.setAttribute("aria-label", group.name);
      element(row, "b", group.cards.length);
    }
    const agenda = element(grid, "section");
    element(agenda, "h2", "Sıradaki teslimler");
    const dated = open.filter(item => item.date);
    if (!dated.length) element(agenda, "p", "Son tarihi olan açık görev yok.");
    for (const item of dated) {
      const link = task(agenda, item);
      const date = new Date(item.date + "T00:00:00");
      element(link, "time", date.toLocaleDateString("tr", {day:"numeric",month:"short"}),
        item.date < today ? "late" : "");
    }
  }

  function schedule(items, today) {
    const head = element(panel, "div", "", "plan-head");
    element(head, "h2", month.toLocaleDateString("tr", {month:"long", year:"numeric"}));
    for (const [label, name, step] of [["‹","Önceki ay",-1],["Bugün","Bugün",0],["›","Sonraki ay",1]]) {
      const button = element(head, "button", label);
      button.setAttribute("aria-label", name);
      button.onclick = () => {
        if (step) month.setMonth(month.getMonth()+step);
        else { month.setTime(Date.now()); month.setDate(1); }
        try {
          sessionStorage.setItem(key, month.getTime());
        } catch {
          // The selected month remains available until the next reload.
        }
        refresh();
        panel.querySelector('[aria-label="' + name + '"]').focus({preventScroll:true});
      };
    }
    const days = new Date(month.getFullYear(), month.getMonth()+1, 0).getDate();
    const dates = Array.from({length:days}, (_,i) =>
      iso(new Date(month.getFullYear(), month.getMonth(), i+1)));
    const viewport = element(panel, "div", "", "schedule");
    if (layout === "calendar") {
      if (!items.some(item => dates.includes(item.date))) {
        element(panel, "p", "Bu ay teslim edilecek görev yok.");
      }
      const grid = element(viewport, "div", "", "calendar-grid");
      for (const day of ["Pzt","Sal","Çar","Per","Cum","Cmt","Paz"]) element(grid,"b",day);
      dates.forEach((date,i) => {
        const cell = element(grid,"div","",date === today ? "today" : "");
        if (!i) cell.style.gridColumnStart = (month.getDay()+6)%7 + 1;
        element(cell, "b", i+1);
        for (const item of items) if (item.date === date) task(cell,item);
      });
    } else {
      const grid = element(viewport, "div", "", "timeline");
      grid.style.setProperty("--timeline-width", "calc(clamp(122px, 22vw, 205px) + " + days * 30 + "px)");
      grid.style.gridTemplateColumns = "clamp(122px, 22vw, 205px) repeat(" + days + ", minmax(29px,1fr))";
      element(grid,"b","Görev");
      dates.forEach((date,i) => element(grid,"b",i+1,date === today ? "today" : ""));
      let row = 1;
      let earliest = days;
      for (const item of items) {
        const start = item.start || item.date;
        const end = item.date || start;
        if (!start || end < dates[0] || start > dates.at(-1)) continue;
        row++;
        const link = task(grid,item);
        link.style.gridArea = row + " / 1";
        const first = dates.findIndex(d => d >= start);
        earliest = Math.min(earliest, first);
        const last = dates.filter(d => d <= end).length;
        const bar = element(grid,"div","",item.done ? "period done" : "period");
        bar.style.gridArea = row + " / " + (first+2) + " / auto / " + (last+2);
        bar.title = item.title + " · " + start + " – " + end;
      }
      if (row === 1) {
        element(panel,"p","Bu ay için planlanmış görev yok.");
      } else {
        viewport.scrollLeft = Math.max(0, earliest - 1) * (grid.children[1].offsetWidth + 1);
      }
    }
    const pending = items.filter(i => !i.date && (layout === "calendar" || !i.start));
    if (pending.length) {
      const details = element(panel,"details");
      element(details,"summary",(layout === "calendar" ? "Son tarih yok" : "Tarih yok") + " · " + pending.length);
      pending.forEach(item => task(details,item));
    }
  }

  function refresh() {
    if (panel.hidden) return;
    panel.replaceChildren();
    const groups = [...board.querySelectorAll(".column")].map(column => {
      const name = column.querySelector("h2").textContent;
      const done = name.trim().toLocaleLowerCase("tr") === "tamamlandı";
      const cards = [...column.querySelectorAll(".task:not([hidden])")].map(card => ({
        ...card.dataset, done, title: card.querySelector("strong").textContent,
        href: card.querySelector(".task-body").href
      }));
      return {name, cards};
    });
    const items = groups.flatMap(g => g.cards).sort((a,b) => a.date.localeCompare(b.date));
    const today = iso(new Date());
    if (layout === "summary") summary(groups, items, today);
    else schedule(items,today);
  }

  return {refresh, show(value) {
    layout = value;
    panel.hidden = !["summary","calendar","gantt"].includes(value);
    refresh();
    return !panel.hidden;
  }};
}
