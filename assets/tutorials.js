(() => {
  const de = document.documentElement.lang === "de";
  const one = selector => document.querySelector(selector);
  const all = selector => [...document.querySelectorAll(selector)];
  const output = one("output");
  one("#demo .row").hidden = false;
  one("#plus").onclick = () => output.value = String(Number(output.value) + 1);
  one("#reset").onclick = () => output.value = "0";

  for (const snippet of all(".snippet")) {
    const button = document.createElement("button");
    const code = snippet.querySelector("code");
    const label = de ? "Kopieren" : "Copy";
    button.textContent = label;
    button.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(code.textContent);
        button.textContent = de ? "Kopiert ✓" : "Copied ✓";
      } catch {
        const range = document.createRange();
        range.selectNodeContents(code);
        const selection = window.getSelection();
        selection.removeAllRanges();
        selection.addRange(range);
        button.textContent = de ? "Markiert · Strg+C" : "Selected · Ctrl+C";
      }
      setTimeout(() => button.textContent = label, 2200);
    });
    snippet.querySelector("div").append(button);
  }

  const lessons = all("details");
  const input = one("#query");
  const clear = one("#clear");
  one("#searchbar").hidden = false;
  function filter() {
    const words = input.value.toLowerCase().trim().split(/\s+/);
    const active = Boolean(words[0]);
    clear.hidden = !active;
    for (const lesson of lessons) {
      const content = lesson.textContent.toLowerCase();
      lesson.hidden = !words.every(word => content.includes(word));
    }
    for (const group of all(".chapters section")) {
      group.hidden = !group.querySelector("details:not([hidden])");
      one('.toc a[href="#' + group.id + '"]').hidden = group.hidden;
    }
    const count = lessons.filter(item => !item.hidden).length;
    one("#result").textContent = count
      ? count + (de ? " Kapitel" : " chapters")
      : de ? "Keine Treffer. Versuche ein einzelnes Wort." : "No results. Try one word.";
  }
  input.addEventListener("input", filter);
  clear.onclick = () => { input.value = ""; filter(); input.focus(); };
  filter();

  function reveal(hash) {
    const target = document.getElementById(hash.slice(1));
    if (!target) return;
    if (target.closest("[hidden]")) { input.value = ""; filter(); }
    if (target.matches("details")) target.open = true;
    target.scrollIntoView();
    if (target.matches("details")) target.querySelector("summary").focus({preventScroll:true});
  }
  function update() {
    const hash = location.hash;
    for (const link of all(".languages a")) link.hash = hash;
    reveal(hash);
  }
  window.addEventListener("hashchange", update);
  document.addEventListener("click", event => {
    const anchor = event.target.closest('a[href^="#"]');
    if (anchor && anchor.hash === location.hash) reveal(anchor.hash);
  });
  update();
})();
