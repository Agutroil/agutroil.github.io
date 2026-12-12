(() => {
  "use strict";
  const input = document.getElementById("codex-search");
  const cards = Array.from(document.querySelectorAll(".codex-card"));
  const count = document.getElementById("codex-count");
  const empty = document.getElementById("codex-empty");

  if (!input || !count || !empty || cards.length === 0) return;

  const normalize = (value) => String(value || "")
    .toLocaleLowerCase("de")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .trim();

  const filter = () => {
    const query = normalize(input.value);
    let visible = 0;
    for (const card of cards) {
      const haystack = normalize(card.dataset.search + " " + card.textContent);
      const matches = !query || haystack.includes(query);
      card.hidden = !matches;
      if (matches) visible += 1;
    }
    count.textContent = query
      ? visible + " von " + cards.length + " Einträgen sichtbar."
      : "Alle " + cards.length + " Konzept-Einträge werden angezeigt.";
    empty.style.display = visible === 0 ? "block" : "none";
  };

  input.addEventListener("input", filter);
  filter();
})();