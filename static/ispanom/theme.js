// Set the theme before stylesheets load so navigation keeps the same colors.
(() => {
  const key = "ispanom-theme";
  const page = document.documentElement;
  const themeColor = document.querySelector('meta[name="theme-color"]');
  let toggle;

  function apply(dark) {
    page.dataset.theme = dark ? "dark" : "light";
    themeColor.content = dark ? "#101827" : "#eef6ff";
    if (toggle) {
      toggle.setAttribute("aria-pressed", dark);
      toggle.title = dark ? "Açık moda geç" : "Karanlık moda geç";
    }
  }

  try {
    apply(localStorage.getItem(key) === "dark");
  } catch {
    apply(false);
  }

  document.addEventListener("DOMContentLoaded", () => {
    toggle = document.getElementById("theme-toggle");
    apply(page.dataset.theme === "dark");
    toggle.hidden = false;
    toggle.addEventListener("click", () => {
      apply(page.dataset.theme !== "dark");
      savePreference(key, page.dataset.theme);
    });
  });

  window.addEventListener("pageshow", (event) => {
    if (event.persisted) {
      const saved = readPreference(key);
      if (saved) apply(saved === "dark");
    }
  });

  window.addEventListener("storage", (event) => {
    if (event.key === key || event.key === null) apply(event.newValue === "dark");
  });
})();
