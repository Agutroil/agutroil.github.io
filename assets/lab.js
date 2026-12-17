"use strict";
const $ = (s) => document.querySelector(s);
const t = (de, en) => (document.documentElement.lang === "de" ? de : en);
const result = (key, msg) => ($("#" + key + " .row output").textContent = msg);
const gravity = $("#physics input");
gravity.oninput = () =>
  ($("#physics>output").textContent = gravity.value + " m/s²");
gravity.oninput();
let frame;
$("#physics .run").onclick = () => {
  cancelAnimationFrame(frame);
  let y = 0,
    v = 0,
    previous = performance.now();
  function fall(now) {
    const dt = Math.min(0.025, (now - previous) / 1000);
    previous = now;
    v += Number(gravity.value) * 100 * dt;
    y += v * dt;
    if (y >= 140) {
      y = 140;
      v = -v * 0.64;
    }
    $("#physics i").style.top = y + "px";
    if (y < 140 || Math.abs(v) > 26) frame = requestAnimationFrame(fall);
    else result("physics", t("Gelandet", "Landed"));
  }
  result("physics", "↓");
  frame = requestAnimationFrame(fall);
};
const slider = $("#sync input");
slider.oninput = () => {
  const pos = slider.value + "%";
  $("#sync i").style.left = pos;
  result("sync", pos + " → …");
  setTimeout(() => {
    $("#sync i+i").style.left = pos;
    result("sync", pos + " → " + pos);
  }, 350);
};
$("#sync .run").onclick = () => {
  slider.value = +slider.value > 50 ? 15 : 85;
  slider.oninput();
};
const nodes = [...document.querySelectorAll("#network .row button")];
nodes.forEach(
  (b, i) =>
    (b.onclick = () => {
      nodes.forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
      $("#node").textContent = t(
        [
          "Der Client sendet eine Eingabe.",
          "Der Server prüft die Eingabe und verteilt den neuen Zustand.",
          "Redis hält häufig gelesene Daten für den Server bereit.",
        ],
        [
          "The client sends input.",
          "The server validates input and shares the new state.",
          "Redis caches frequently read data for the server.",
        ],
      )[i];
    }),
);
nodes[0].click();
$("#network .run").onclick = () => {
  result("network", "Client → ping → Server");
  setTimeout(() => result("network", "Server → pong → Client"), 350);
};
$("#live").onclick = () => {
  const button = $("#live");
  let socket, timeout;
  function finish(msg) {
    button.disabled = false;
    clearTimeout(timeout);
    if (socket) {
      socket.onclose = socket.onerror = null;
      socket.close();
    }
    result("network", msg);
  }
  const fail = () =>
    finish(
      t(
        "Echo nicht erreichbar. Probiere den lokalen Test.",
        "Echo unavailable. Try the local test.",
      ),
    );
  button.disabled = true;
  result("network", "…");
  try {
    socket = new WebSocket("wss://echo.websocket.org/");
    timeout = setTimeout(fail, 7000);
    let start;
    socket.onopen = () => {
      start = performance.now();
      socket.send("ping");
    };
    socket.onmessage = (e) => {
      if (e.data === "ping")
        finish(
          "ping ↔ ping · " + Math.round(performance.now() - start) + " ms",
        );
    };
    socket.onerror = socket.onclose = fail;
  } catch {
    fail();
  }
};
$("#tests .run").onclick = () => {
  const add = $("#tests select").value === "+";
  const checks = [
    [2, 3, 5],
    [1, 0, 1],
    [9, -4, 5],
  ].map(([a, b, expected]) => (add ? a + b : a - b) === expected);
  result(
    "tests",
    checks.map((x) => (x ? "✓" : "×")).join(" ") +
      " · " +
      checks.filter(Boolean).length +
      "/3 " +
      t("bestanden", "passed"),
  );
};
const arena = $(".arena");
let score = 0,
  star = 0;
function drawStar() {
  const previous = star;
  star = (previous + 1 + Math.floor(Math.random() * 14)) % 15;
  [...arena.children].forEach((b, i) => {
    b.textContent = i === star ? "★" : "·";
    b.setAttribute(
      "aria-label",
      (i === star ? t("Stern", "Star") : t("Feld", "Cell")) + " " + (i + 1),
    );
  });
}
$("#game .run").onclick = () => {
  score = 0;
  arena.replaceChildren();
  result("game", "0 / 5");
  for (let i = 0; i < 15; i++) {
    const b = document.createElement("button");
    b.onclick = () => {
      if (i !== star) return;
      result("game", ++score + " / 5");
      if (score === 5) {
        arena.replaceChildren();
        result("game", t("5 / 5 · Geschafft!", "5 / 5 · You win!"));
        $("#game .run").focus();
      } else drawStar();
    };
    b.onkeydown = (e) => {
      const offset = {
        ArrowLeft: -1,
        ArrowRight: 1,
        ArrowUp: -5,
        ArrowDown: 5,
      }[e.key];
      if (offset) {
        e.preventDefault();
        arena.children[(i + 15 + offset) % 15].focus();
      }
    };
    arena.append(b);
  }
  drawStar();
  arena.firstChild.focus();
};
