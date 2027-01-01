(() => {
  "use strict";
  const toggle = document.getElementById("menu-toggle");
  const nav = document.getElementById("nav-links");
  const header = toggle?.closest("header");
  const mobile = window.matchMedia("(max-width: 960px)");
  if (!toggle || !nav || !header) return;

  let scrollLock = null;
  const focusable = () =>
    [...header.querySelectorAll('a[href], button:not([disabled])')].filter(
      (el) => !el.hidden && el.getClientRects().length > 0 &&
        getComputedStyle(el).visibility !== "hidden",
    );
  const restoreScroll = () => {
    if (!scrollLock) return;
    document.documentElement.style.overflow = scrollLock.docOverflow;
    document.body.style.overflow = scrollLock.bodyOverflow;
    document.body.style.paddingRight = scrollLock.bodyPad;
    scrollLock = null;
  };
  const placeMenu = () => {
    const rect = header.getBoundingClientRect();
    const left = Math.max(8, Math.round(rect.left));
    const width = Math.min(window.innerWidth - 16, Math.round(rect.width));
    const top = Math.max(8, Math.round(rect.bottom + 8));
    nav.style.setProperty("--menu-top", `${top}px`);
    nav.style.setProperty("--menu-left", `${left}px`);
    nav.style.setProperty("--menu-width", `${width}px`);
  };
  const setMenu = (open, returnFocus = true) => {
    const isOpen = Boolean(open) && mobile.matches;
    const wasOpen = toggle.getAttribute("aria-expanded") === "true";
    nav.hidden = mobile.matches && !isOpen;
    nav.classList.toggle("is-open", isOpen);
    toggle.setAttribute("aria-expanded", String(isOpen));
    toggle.textContent = isOpen
      ? document.documentElement.lang === "de" ? "Schließen" : "Close"
      : document.documentElement.lang === "de" ? "Menü" : "Menu";
    if (isOpen) {
      placeMenu();
      if (!scrollLock) {
        const gap = window.innerWidth - document.documentElement.clientWidth;
        scrollLock = {
          docOverflow: document.documentElement.style.overflow,
          bodyOverflow: document.body.style.overflow,
          bodyPad: document.body.style.paddingRight,
        };
        document.documentElement.style.overflow = "hidden";
        document.body.style.overflow = "hidden";
        if (gap > 0) {
          const pad = parseFloat(getComputedStyle(document.body).paddingRight) || 0;
          document.body.style.paddingRight = `${pad + gap}px`;
        }
      }
      if (!wasOpen) {
        requestAnimationFrame(() => {
          if (mobile.matches && toggle.getAttribute("aria-expanded") === "true")
            focusable().find((el) => nav.contains(el))?.focus({ preventScroll: true });
        });
      }
    } else {
      restoreScroll();
      if (wasOpen && mobile.matches && returnFocus) toggle.focus({ preventScroll: true });
    }
  };
  const sync = () => {
    if (!mobile.matches) restoreScroll();
    toggle.hidden = !mobile.matches;
    setMenu(false, false);
  };
  sync();
  mobile.addEventListener("change", sync);
  window.addEventListener("resize", () => {
    if (mobile.matches && toggle.getAttribute("aria-expanded") === "true") placeMenu();
  });
  toggle.addEventListener("click", () => {
    setMenu(toggle.getAttribute("aria-expanded") !== "true");
  });
  nav.addEventListener("click", (event) => {
    const link = event.target.closest("a");
    if (!link || !mobile.matches) return;
    const section = link.hash && document.getElementById(link.hash.slice(1));
    setMenu(false, false);
    if (section) section.focus({ preventScroll: true });
  });
  document.addEventListener("keydown", (event) => {
    if (!mobile.matches || nav.hidden) return;
    if (event.key === "Escape") {
      event.preventDefault();
      setMenu(false);
      return;
    }
    if (event.key !== "Tab") return;
    const items = focusable();
    if (!items.length) return;
    const first = items[0];
    const last = items[items.length - 1];
    const active = document.activeElement;
    if (!items.includes(active)) {
      event.preventDefault();
      first.focus();
    } else if (event.shiftKey && active === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && active === last) {
      event.preventDefault();
      first.focus();
    }
  });
  document.addEventListener("click", (event) => {
    if (!event.target.closest("header")) setMenu(false, false);
  });
})();

// Keep both translations on the same section and mark the current page in menus.
(() => {
  const alternate = document.querySelector(".languages a:not([aria-current]), .site-footer-languages a:not([aria-current])");
  if (alternate) {
    const syncSection = () => {
      const target = document.getElementById(location.hash.slice(1));
      alternate.hash = target?.matches("main > section") ? location.hash : "";
    };
    syncSection();
    window.addEventListener("hashchange", syncSection);
  }
  const path = location.pathname.replace(/\/index\.html$/, "/");
  const isRoot = (value) => value === "/" || value === "/en/";
  document.querySelectorAll('header nav a[href^="/"], footer a[href^="/"]').forEach((link) => {
    if (link.hasAttribute("aria-current")) return;
    const url = new URL(link.href, location.origin);
    if (url.origin !== location.origin) return;
    const target = url.pathname;
    if (isRoot(target)) {
      if (url.hash) return;
      if (path === target) link.setAttribute("aria-current", "page");
      return;
    }
    if (path === target || path.startsWith(target)) link.setAttribute("aria-current", "page");
  });
})();
