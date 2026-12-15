(() => {
  const workspace = document.querySelector("[data-stage-workspace]");
  if (!workspace) return;
  const nav = workspace.querySelector(".step-nav");
  const tabs = Array.from(nav.querySelectorAll("a[href^='#']"));
  const panels = tabs.map(tab => document.getElementById(tab.hash.slice(1)));
  if (!tabs.length || panels.some(panel => !panel)) return;
  const initial = tabs.findIndex(tab => tab.hash === "#score");
  const defaultIndex = Math.max(initial, 0);
  nav.setAttribute("role", "tablist");
  nav.setAttribute("aria-label", "八个取证环节");
  const compact = window.matchMedia("(max-width: 700px)");
  const orientation = () => nav.setAttribute("aria-orientation", compact.matches ? "horizontal" : "vertical");
  orientation();
  compact.addEventListener("change", orientation);
  tabs.forEach((tab, i) => {
    tab.id = "stage-tab-" + panels[i].id;
    tab.setAttribute("role", "tab");
    tab.setAttribute("aria-controls", panels[i].id);
    panels[i].setAttribute("role", "tabpanel");
    panels[i].setAttribute("aria-labelledby", tab.id);
    panels[i].tabIndex = 0;
  });

  function activate(i, { writeHash = false, focus = false } = {}) {
    tabs.forEach((tab, idx) => {
      const selected = idx === i;
      tab.setAttribute("aria-selected", String(selected));
      tab.tabIndex = selected ? 0 : -1;
      panels[idx].hidden = !selected;
    });
    if (writeHash && window.location.hash !== tabs[i].hash) {
      history.pushState(null, "", tabs[i].hash);
    }
    if (focus) tabs[i].focus();
  }

  tabs.forEach((tab, i) => {
    tab.addEventListener("click", event => {
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0) return;
      event.preventDefault();
      activate(i, { writeHash:true });
    });
    tab.addEventListener("keydown", event => {
      let next = i;
      const arrowNext = compact.matches ? "ArrowRight" : "ArrowDown";
      const arrowPrev = compact.matches ? "ArrowLeft" : "ArrowUp";
      if (event.key === arrowNext) next = (i + 1) % tabs.length;
      else if (event.key === arrowPrev) next = (i - 1 + tabs.length) % tabs.length;
      else if (event.key === "Home") next = 0;
      else if (event.key === "End") next = tabs.length - 1;
      else if (event.key === " ") next = i;
      else return;
      event.preventDefault();
      activate(next, { writeHash:true, focus:true });
    });
  });
  const fromLocation = () => {
    const match = tabs.findIndex(tab => tab.hash === window.location.hash);
    activate(match < 0 ? defaultIndex : match);
  };
  window.addEventListener("hashchange", fromLocation);
  window.addEventListener("popstate", fromLocation);
  fromLocation();
})();
