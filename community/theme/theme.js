/* Small presentation-only enhancement. No CVAT data, API, auth or annotation state is accessed. */
(() => {
  "use strict";
  const palettes = new Set(["lagoon", "glacier", "plum"]);
  const key = "annotriqo.community.theme";
  const defaultTheme = "lagoon";
  function getTheme() {
    try { const stored = localStorage.getItem(key); return palettes.has(stored) ? stored : defaultTheme; }
    catch (_) { return defaultTheme; }
  }
  function applyTheme(value) {
    const theme = palettes.has(value) ? value : defaultTheme;
    document.documentElement.dataset.annotriqoTheme = theme;
    try { localStorage.setItem(key, theme); } catch (_) { /* privacy modes */ }
    const select = document.getElementById("annotriqo-theme");
    if (select) select.value = theme;
  }
  applyTheme(getTheme());
  function panel() {
    const box = document.createElement("div");
    box.id = "annotriqo-theme-panel";
    const label = document.createElement("label");
    label.htmlFor = "annotriqo-theme"; label.textContent = "Theme";
    const select = document.createElement("select");
    select.id = "annotriqo-theme"; select.setAttribute("aria-label", "Annotriqo theme");
    [["lagoon","Lagoon"],["glacier","Glacier"],["plum","Plum"]].forEach(([value,text]) => select.add(new Option(text,value)));
    select.value = document.documentElement.dataset.annotriqoTheme || getTheme();
    select.addEventListener("change", () => applyTheme(select.value));
    const credits = document.createElement("a");
    credits.href = "/annotriqo/CVAT-LICENSE.txt";
    credits.target = "_blank"; credits.rel = "noopener noreferrer";
    credits.textContent = "CVAT MIT"; credits.title = "Powered by CVAT Community • Intel and CVAT.ai copyright and MIT license";
    box.append(label,select,credits);
    return box;
  }
  function decorate() {
    // Reapply only to known public logo elements; leave original CVAT about/docs intact.
    for (const logo of document.querySelectorAll(".cvat-logo-icon img")) {
      if (logo.getAttribute("src") !== "/annotriqo/annotriqo.svg") {
        logo.setAttribute("src","/annotriqo/annotriqo.svg");
        logo.setAttribute("alt","Annotriqo Studio");
      }
    }
    const host = document.querySelector(".cvat-right-header, .cvat-signing-header");
    const current = document.getElementById("annotriqo-theme-panel");
    if (host && (!current || !host.contains(current))) {
      if (current) current.remove();
      host.prepend(panel());
    } else if (!host && current) current.remove();
  }
  let queued = false;
  const observer = new MutationObserver(() => {
    if (!queued) {
      queued = true;
      requestAnimationFrame(() => { queued = false; decorate(); });
    }
  });
  observer.observe(document.body,{subtree:true,childList:true,attributes:true,attributeFilter:["src"]});
  decorate();
})();
