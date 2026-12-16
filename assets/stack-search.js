(() => {
  const search = document.querySelector(".search");
  const input = search.querySelector("input");
  const status = search.querySelector("output");
  const cards = [...document.querySelectorAll(".stack-card")];

  function filterStack() {
    const term = input.value.trim().toLowerCase();
    let count = 0;
    for (const card of cards) {
      card.hidden = !card.textContent.toLowerCase().includes(term);
      if (!card.hidden) count++;
    }
    status.textContent = count ? count + " / " + cards.length : "Keine Treffer";
  }

  search.hidden = false;
  input.addEventListener("input", filterStack);
  window.addEventListener("pageshow", filterStack);
  filterStack();
})();
