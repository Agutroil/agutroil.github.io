"use strict";
const $ = (s) => document.querySelector(s);
const t = (de, en) => (document.documentElement.lang === "de" ? de : en);
const steps = [...document.querySelectorAll("#steps button")];
function step(index) {
  steps.forEach((b, i) => {
    b.setAttribute("aria-pressed", String(i === index));
    $("#step" + i).hidden = i !== index;
  });
}
steps.forEach((b, i) => (b.onclick = () => step(i)));
step(0);

const cards = [...document.querySelectorAll(".stack details")];
const search = $("#filters input"),
  category = $("#filters select"),
  all = $("#all");
cards.forEach((c, i) =>
  category.add(new Option(c.querySelector("strong").innerText, String(i))),
);
let expanded = false;
function filter() {
  const q = search.value.toLowerCase().trim();
  const active = q || category.value;
  let count = 0;
  cards.forEach((card, i) => {
    const matches =
      (!category.value || +category.value === i) &&
      card.textContent.toLowerCase().includes(q);
    card.hidden = !matches || (!active && !expanded && i >= 6);
    card.open = !!active && matches;
    if (!card.hidden) count++;
  });
  $("#filters output").textContent = count
    ? count + " / " + cards.length
    : t("Keine Treffer", "No matches");
  all.hidden = !!active;
  all.textContent = expanded
    ? t("Weniger anzeigen", "Show less")
    : t("Alle Technologien anzeigen", "Show all technologies");
  all.setAttribute("aria-expanded", String(expanded));
}
$("#filters").hidden = false;
search.oninput = category.onchange = filter;
all.onclick = () => {
  expanded = !expanded;
  filter();
  if (!expanded) all.focus();
};
filter();

const commands = {
  help: "help whoami skills linux workflow github magic clear",
  whoami: "Anton Deister · Agutroil",
  skills: "C++ · Python · Godot · Django · Redis · Phaser 3 · Unreal Engine 5",
  linux: "Debian GNU/Linux 13 (trixie)",
  workflow: "Anton → Buffy → Freebuff → Tests → Review → Git",
  github: "https://github.com/Agutroil",
  magic: "✦ Code. Linux. Magic.",
  clear: "",
};
const log = $("#log");
function run(value) {
  const cmd = value.trim().toLowerCase();
  if (!cmd) return;
  if (cmd === "clear") {
    log.replaceChildren();
    return;
  }
  log.append("\n~ $ " + cmd + "\n");
  if (cmd === "github") {
    const a = document.createElement("a");
    a.href = a.textContent = commands.github;
    log.append(a);
  } else
    log.append(
      Object.hasOwn(commands, cmd)
        ? commands[cmd]
        : t("Unbekannter Befehl. Versuche help.", "Unknown command. Try help."),
    );
  if (cmd === "magic") {
    const img = new Image();
    img.src = "/assets/magier.png";
    img.alt = "Agutroil";
    img.width = img.height = 108;
    log.append(img);
    if (!matchMedia("(prefers-reduced-motion: reduce)").matches)
      img.animate(
        [
          { opacity: 0, transform: "scale(.4)" },
          { opacity: 1, transform: "scale(1)" },
        ],
        450,
      );
  }
  log.scrollTop = log.scrollHeight;
}
$("#shell").onsubmit = (e) => {
  e.preventDefault();
  run($("#command").value);
  $("#command").value = "";
};
for (const cmd in commands) {
  const b = document.createElement("button");
  b.textContent = cmd;
  b.onclick = () => run(cmd);
  $("#commands").append(b);
}

// Public endpoints only. Static profile links remain available offline.
async function github(path) {
  const r = await fetch("https://api.github.com/users/Agutroil/" + path, {
    credentials: "omit",
    signal: AbortSignal.timeout(8000),
  });
  if (!r.ok) throw Error("GitHub " + r.status);
  return r.json();
}
$("#refresh").onclick = async () => {
  $("#refresh").disabled = true;
  $("#days").replaceChildren();
  $("#events").textContent = t("Lade Daten …", "Loading …");
  const repos = github("repos?type=owner&sort=pushed&per_page=12")
    .then((data) => {
      const links = data
        .filter((r) => !r.private && !r.fork && r.visibility === "public")
        .slice(0, 4)
        .map((r) => {
          const a = document.createElement("a");
          a.className = "outline";
          a.href = "https://github.com/Agutroil/" + encodeURIComponent(r.name);
          a.textContent = r.name + " ↗";
          const meta = document.createElement("small");
          meta.textContent =
            (r.language || "GitHub") + " · " + (r.pushed_at || r.updated_at).slice(0, 10);
          a.append(meta);
          return a;
        });
      if (links.length) $("#repos").replaceChildren(...links);
    })
    .catch(() => false);
  const activity = github("events/public?per_page=100")
    .then((data) => {
      const dates = data
        .filter((x) => x.public)
        .map((x) => x.created_at.slice(0, 10));
      $("#events").textContent = t(
        "Öffentliche Aktivität · 28 Tage, bis zu 100 letzte Ereignisse (UTC)",
        "Public activity · 28 days, up to 100 recent events (UTC)",
      );
      for (let i = 27; i >= 0; i--) {
        const day = new Date(Date.now() - i * 86400000)
          .toISOString()
          .slice(0, 10);
        const n = dates.filter((d) => d === day).length;
        const cell = document.createElement("span");
        cell.title = day + " · " + n;
        cell.setAttribute("role", "img");
        cell.setAttribute("aria-label", cell.title);
        if (n) cell.className = "lit";
        $("#days").append(cell);
      }
    })
    .catch(
      () =>
        ($("#events").textContent = t(
          "Live-Daten aktuell nicht verfügbar.",
          "Live data unavailable.",
        )),
    );

  await Promise.allSettled([repos, activity]);
  $("#refresh").disabled = false;
};
