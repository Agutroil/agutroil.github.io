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
cards.forEach((card) =>
  card.addEventListener("toggle", () => {
    expanded = cards.every((c) => c.open);
    updateLabel();
  }),
);
function updateLabel() {
  all.textContent = expanded
    ? t("Alle Bereiche schließen", "Collapse all")
    : t("Alle Bereiche öffnen", "Expand all");
  all.setAttribute("aria-expanded", String(expanded));
}
function filter() {
  const q = search.value.toLowerCase().trim();
  const active = q || category.value;
  let count = 0;
  cards.forEach((card, i) => {
    const matches =
      (!category.value || +category.value === i) &&
      card.textContent.toLowerCase().includes(q);
    card.querySelectorAll("li").forEach((item) => {
      item.classList.toggle("match", !!q && item.textContent.toLowerCase().includes(q));
    });
    card.hidden = !matches;
    card.open = (!!active || expanded) && matches;
    if (!card.hidden) count++;
  });
  $("#filters output").textContent = count
    ? count + " / " + cards.length + t(" Bereiche", " categories")
    : t("Keine Treffer", "No matches");
  all.hidden = !!active;
  updateLabel();
}
search.oninput = category.onchange = () => {
  expanded = false;
  filter();
};
search.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && search.value) {
    event.preventDefault();
    search.value = "";
    expanded = false;
    filter();
  }
});
$("#filters").hidden = false;

all.onclick = () => {
  expanded = !expanded;
  filter();
};
filter();
