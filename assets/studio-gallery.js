(() => {
  const dialog = document.querySelector(".studio-viewer");
  if (!dialog?.showModal) return;
  const links = [...document.querySelectorAll(".studio-gallery a, .project-shot a")];
  const shell = dialog.querySelector(".viewer-shell");
  const stage = dialog.querySelector(".viewer-stage");
  const image = stage.querySelector("img");
  const caption = dialog.querySelector("strong");
  const button = name => dialog.querySelector('[data-action="' + name + '"]');
  const en = document.documentElement.lang.startsWith("en");
  const pointers = new Map();
  let index, scale = 1, x = 0, y = 0, start, timer, opener;
  const clamp = (v, max) => Math.min(max, Math.max(-max, v));
  const expanded = () => document.fullscreenElement === shell || dialog.classList.contains("wide");

  function draw() {
    const w = stage.clientWidth, h = stage.clientHeight;
    const fit = Math.min(w / 1920, h / 1080) * scale;
    x = clamp(x, Math.max(0, (1920 * fit - w) / 2));
    y = clamp(y, Math.max(0, (1080 * fit - h) / 2));
    image.style.transform = "translate(" + x + "px," + y + "px) scale(" + scale + ")";
    stage.style.cursor = scale > 1 ? "grab" : "zoom-out";
    button("reset").textContent = Math.round(scale * 100) + "%";
  }

  function zoom(value, dx = 0, dy = 0) {
    const next = Math.max(1, Math.min(6, value));
    x = dx + (x - dx) * next / scale;
    y = dy + (y - dy) * next / scale;
    scale = next;
    draw();
  }

  function show(n) {
    index = (n + links.length) % links.length;
    const link = links[index];
    const thumbnail = link.querySelector("img");
    const candidates = thumbnail?.getAttribute("srcset");
    image.src = link.href;
    if (candidates) {
      image.srcset = candidates;
      image.sizes = "95vw";
    } else {
      image.removeAttribute("srcset");
      image.removeAttribute("sizes");
    }
    image.loading = "eager";
    image.alt = thumbnail?.alt || "";
    const label = link.dataset.caption || link.getAttribute("aria-label") || link.textContent.trim() || link.querySelector("img")?.alt || "";
    caption.textContent = (index + 1) + " / " + links.length + " · " + label;
    zoom(1);
  }

  function wake() {
    clearTimeout(timer);
    shell.classList.remove("idle");
    if (expanded()) timer = setTimeout(() => shell.classList.add("idle"), 3000);
  }
  function sync() {
    button("full").textContent = expanded()
      ? (en ? "Exit full screen" : "Vollbild verlassen") : (en ? "Full screen" : "Vollbild");
    wake();
    draw();
  }
  async function fullscreen() {
    if (document.fullscreenElement === shell) {
      await document.exitFullscreen();
    } else if (expanded()) {
      dialog.classList.remove("wide");
    } else {
      try { await shell.requestFullscreen(); }
      catch { dialog.classList.add("wide"); }
    }
    sync();
  }
  document.addEventListener("fullscreenchange", sync);
  new ResizeObserver(draw).observe(stage);

  async function close() {
    if (!dialog.open || dialog.classList.contains("closing")) return;
    dialog.classList.add("closing");
    if (expanded()) await fullscreen();
    if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {
      await dialog.animate([{opacity: 1}, {opacity: 0, transform: "translateY(12px) scale(.98)"}],
        {duration: 155, easing: "ease-in"}).finished;
    }
    pointers.clear();
    dialog.close();
    dialog.classList.remove("closing");
  }
  links.forEach((link, i) => {
    link.setAttribute("aria-haspopup", "dialog");
    link.addEventListener("click", event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      opener = link;
      dialog.showModal();
      show(i);
    });
  });
  const actions = {full: fullscreen, close, prev: () => show(index - 1), next: () => show(index + 1),
    in: () => zoom(scale * 1.4), out: () => zoom(scale / 1.4), reset: () => zoom(1)};
  for (const [name, action] of Object.entries(actions)) button(name).onclick = action;
  // A pinch can suppress the next synthetic click on some touch devices.
  const dismiss = button("close");
  dismiss.addEventListener("pointerup", event => {
    if (event.pointerType !== "touch") return;
    const rect = dismiss.getBoundingClientRect();
    if (event.clientX >= rect.left && event.clientX <= rect.right &&
        event.clientY >= rect.top && event.clientY <= rect.bottom) close();
  });
  dialog.onclick = e => { if (e.target === dialog) close(); };
  dialog.addEventListener("close", () => {
    if (opener) opener.focus({ preventScroll: true });
    opener = null;
  });
  dialog.oncancel = e => { e.preventDefault(); close(); };
  dialog.onkeydown = e => {
    wake();
    if (e.key === "Escape") { e.preventDefault(); close(); return; }
    const key = {ArrowLeft:"prev", ArrowRight:"next", "+":"in", "=":"in", "-":"out", "0":"reset", f:"full"}[e.key];
    if (key && !e.ctrlKey && !e.metaKey) { e.preventDefault(); actions[key](); }
  };
  shell.onpointermove = shell.onpointerdown = wake;
  stage.addEventListener("wheel", e => {
    e.preventDefault();
    const r = stage.getBoundingClientRect();
    zoom(scale * (e.deltaY < 0 ? 1.2 : 1/1.2), e.clientX-r.left-r.width/2, e.clientY-r.top-r.height/2);
    wake();
  }, {passive:false});

  // Rebase the gesture each time a second finger joins or leaves.
  const distance = () => {
    const [a,b] = pointers.values();
    return Math.max(1, Math.hypot(a.clientX-b.clientX, a.clientY-b.clientY));
  };
  stage.onpointerdown = e => {
    if (e.button !== 0 || pointers.size >= 2) return;
    stage.setPointerCapture(e.pointerId);
    pointers.set(e.pointerId,e);
    start = {x, y, scale, at:e, pinch:pointers.size === 2, distance:pointers.size === 2 ? distance() : 1};
  };
  stage.onpointermove = e => {
    if (!pointers.has(e.pointerId)) return;
    pointers.set(e.pointerId,e);
    if (pointers.size === 2) zoom(start.scale * distance() / start.distance);
    else if (scale > 1) {
      x = start.x + e.clientX - start.at.clientX;
      y = start.y + e.clientY - start.at.clientY;
      draw();
    }
  };
  stage.onpointerup = stage.onpointercancel = e => {
    if (!pointers.delete(e.pointerId)) return;
    if (pointers.size) {
      start = {x, y, at:pointers.values().next().value, pinch:true};
      return;
    }
    if (e.type === "pointercancel" || start.pinch) return;
    const dx = e.clientX-start.at.clientX, dy = e.clientY-start.at.clientY;
    if (scale === 1 && Math.abs(dx) > Math.max(45, Math.abs(dy))) show(index + (dx < 0 ? 1 : -1));
    else if (Math.hypot(dx,dy) < 6 && e.pointerType === "mouse" && scale === 1) close();
  };
})();
