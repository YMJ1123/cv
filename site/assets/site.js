// Apply a saved palette before first paint when storage is available.
const root = document.documentElement;
root.classList.add("js");
try {
  if (localStorage.getItem("theme") === "dark") root.dataset.theme = "dark";
} catch { /* Browsing without persistent storage. */ }

document.addEventListener("DOMContentLoaded", () => {
  const theme = document.getElementById("theme");
  const menu = document.getElementById("menu");
  const nav = document.getElementById("nav");

  theme.setAttribute("aria-pressed", root.dataset.theme === "dark");
  theme.addEventListener("click", () => {
    const dark = root.dataset.theme !== "dark";
    root.dataset.theme = dark ? "dark" : "light";
    theme.setAttribute("aria-pressed", dark);
    try {
      localStorage.setItem("theme", root.dataset.theme);
    } catch { /* Theme still applies to the current page. */ }
  });

  // Language links are ordinary pages and retain the selected section.
  const languages = document.querySelectorAll(".languages a");
  function updateLanguageLinks() {
    for (const link of languages) link.hash = location.hash;
  }
  updateLanguageLinks();
  window.addEventListener("hashchange", updateLanguageLinks);

  function setMenu(open) {
    nav.classList.toggle("open", open);
    menu.setAttribute("aria-expanded", open);
    if (open) nav.querySelector("a").focus();
  }
  menu.addEventListener("click", () => setMenu(!nav.classList.contains("open")));
  document.addEventListener("click", event => {
    if (!menu.contains(event.target)) setMenu(false);
  });
  document.addEventListener("focusin", event => {
    if (!nav.contains(event.target) && !menu.contains(event.target)) setMenu(false);
  });
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && nav.classList.contains("open")) {
      setMenu(false);
      menu.focus();
    }
  });

  for (const trigger of document.querySelectorAll("[data-dialog]")) {
    const panel = document.getElementById(trigger.dataset.dialog);
    if (!("commandForElement" in trigger)) {
      trigger.addEventListener("click", () => panel.showModal());
    }
    panel.addEventListener("click", event => {
      if (event.target === panel) panel.close();
    });
  }
});
