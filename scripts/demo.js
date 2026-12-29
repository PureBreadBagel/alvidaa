(() => {
  const stage = document.querySelector("#demo-stage");
  if (!stage) return;
  const tv = stage.querySelector(".demo-tv");
  const fallback = stage.querySelector(".demo-fallback");
  if (!tv) return;

  const INPUTS = [
    { id: "hdmi1", name: "PlayStation 5", port: "HDMI 1", live: true },
    { id: "hdmi2", name: "Apple TV 4K", port: "HDMI 2", live: true },
    { id: "hdmi3", name: "Nintendo Switch", port: "HDMI 3", live: false },
    { id: "livetv", name: "Live TV", port: "Tuner", live: false },
    { id: "av", name: "AV Input", port: "Composite", live: false }
  ];
  const APPS = [
    { id: "youtube", name: "YouTube", color: "#ff3b30" },
    { id: "netflix", name: "Netflix", color: "#e50914" },
    { id: "plex", name: "Plex", color: "#e5a00d" },
    { id: "jellyfin", name: "Jellyfin", color: "#8c52ff" },
    { id: "stremio", name: "Stremio", color: "#5865f2" },
    { id: "spotify", name: "Spotify", color: "#1db954" }
  ];

  let row = 0;
  let col = 0;
  let use12h = false;
  let toastTimer = null;

  const clockEl = tv.querySelector(".demo-clock");
  const dateEl = tv.querySelector(".demo-date");
  const heroTitle = tv.querySelector(".demo-hero-title");
  const heroSub = tv.querySelector(".demo-hero-sub");
  const inputRow = tv.querySelector(".demo-row.inputs");
  const appRow = tv.querySelector(".demo-row.apps");
  const toastEl = tv.querySelector(".demo-toast");

  function updateClock() {
    const now = new Date();
    let h = now.getHours();
    const m = String(now.getMinutes()).padStart(2, "0");
    let suffix = "";
    if (use12h) {
      suffix = h >= 12 ? " PM" : " AM";
      h = h % 12 || 12;
    }
    clockEl.textContent = (use12h ? String(h) : String(h).padStart(2, "0")) + ":" + m + suffix;
    dateEl.textContent = now.toLocaleDateString(undefined, {
      weekday: "long", month: "long", day: "numeric"
    });
  }

  function showToast(msg) {
    toastEl.textContent = msg;
    toastEl.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.remove("show"), 2200);
  }

  function currentItem() {
    return row === 0 ? INPUTS[col] : APPS[col];
  }

  function render() {
    inputRow.innerHTML = INPUTS.map((item, idx) => {
      const focused = row === 0 && col === idx ? " focused" : "";
      const stateCls = item.live ? "demo-badge-live" : "demo-badge-idle";
      const stateTxt = item.live ? "● LIVE" : "○ STANDBY";
      return `<button type="button" class="demo-tile${focused}" data-row="0" data-col="${idx}">
        <span class="demo-tile-top"><span class="${stateCls}">${stateTxt}</span><span class="demo-key">${idx + 1}</span></span>
        <span class="demo-tile-name">${item.name}</span>
      </button>`;
    }).join("");

    appRow.innerHTML = APPS.map((item, idx) => {
      const focused = row === 1 && col === idx ? " focused" : "";
      return `<button type="button" class="demo-tile${focused}" data-row="1" data-col="${idx}">
        <span class="demo-tile-top"><span class="demo-tile-dot" style="background:${item.color}"></span><span class="demo-key">APP</span></span>
        <span class="demo-tile-name">${item.name}</span>
      </button>`;
    }).join("");

    const item = currentItem();
    if (row === 0) {
      heroTitle.textContent = item.port + " · " + item.name;
      heroSub.textContent = item.live ? "● Signal detected · Press OK to switch" : "○ Standby · Press OK to select input";
      heroSub.classList.toggle("standby", !item.live);
    } else {
      heroTitle.textContent = item.name;
      heroSub.textContent = "Licensed VIDAA app · Press OK to launch";
      heroSub.classList.remove("standby");
    }
  }

  function move(dir) {
    const len = row === 0 ? INPUTS.length : APPS.length;
    if (dir === "left") col = (col + len - 1) % len;
    else if (dir === "right") col = (col + 1) % len;
    else if (dir === "up" && row === 1) { row = 0; col = Math.min(col, INPUTS.length - 1); }
    else if (dir === "down" && row === 0) { row = 1; col = Math.min(col, APPS.length - 1); }
    render();
  }

  function activate() {
    const item = currentItem();
    if (row === 0) showToast(`Switching TV to ${item.port} (${item.name})`);
    else showToast(`Launching ${item.name} via TV stack`);
  }

  stage.addEventListener("click", event => {
    const tile = event.target.closest(".demo-tile");
    if (tile) {
      row = Number(tile.dataset.row);
      col = Number(tile.dataset.col);
      render();
      activate();
      return;
    }
    const modeBtn = event.target.closest("[data-demo-theme]");
    if (modeBtn) {
      const theme = modeBtn.dataset.demoTheme;
      tv.dataset.theme = theme;
      stage.querySelectorAll("[data-demo-theme]").forEach(btn => {
        btn.setAttribute("aria-pressed", String(btn === modeBtn));
      });
      showToast(`View: ${modeBtn.textContent}`);
      return;
    }
    const actBtn = event.target.closest("[data-demo-act]");
    if (actBtn) {
      const act = actBtn.dataset.demoAct;
      if (act === "ok") activate();
      else if (act === "home") { row = 0; col = 0; render(); showToast("Home button → returned to alvidaa"); }
      else if (act === "clock") { use12h = !use12h; updateClock(); showToast(use12h ? "Clock: 12-hour" : "Clock: 24-hour"); }
      else move(act);
    }
  });

  tv.addEventListener("keydown", event => {
    const map = { ArrowLeft: "left", ArrowRight: "right", ArrowUp: "up", ArrowDown: "down" };
    if (map[event.key]) {
      event.preventDefault();
      move(map[event.key]);
    } else if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      activate();
    } else if (/^[1-6]$/.test(event.key)) {
      const idx = Number(event.key) - 1;
      if (idx < (row === 0 ? INPUTS.length : APPS.length)) {
        col = idx;
        render();
        activate();
      }
    }
  });

  if (fallback) fallback.hidden = true;
  stage.querySelector(".demo-interactive").hidden = false;
  updateClock();
  setInterval(updateClock, 15000);
  render();
})();
