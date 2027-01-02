(() => {
  "use strict";
  const form = document.getElementById("search-form");
  const input = document.getElementById("search-input");
  const results = document.getElementById("search-results");
  const status = document.getElementById("search-status");
  const empty = document.getElementById("search-empty");
  const progress = document.getElementById("search-progress");
  const progressLabel = document.getElementById("search-progress-label");
  const fallback = document.getElementById("search-fallback");
  const fallbackTitle = document.getElementById("search-fallback-title");
  if (!form || !input || !results || !status || !empty || !progress || !progressLabel || !fallback) return;
  const german = document.documentElement.lang === "de";
  const labels = german ? {
    loading: "Suchindex wird geladen …",
    ready: (n) => `${n} Einträge im Index`,
    all: (n) => `${n} Einträge`,
    count: (n) => `${n} ${n === 1 ? "Treffer" : "Treffer"}`,
    none: (q) => `Keine Treffer für „${q}“. Prüfe die Schreibweise oder versuche einen kürzeren Begriff.`,
    placeholder: "Suchbegriff eingeben …",
    loadingDone: (n) => `Index geladen · ${n} Einträge`,
    failed: "Der Suchindex konnte nicht geladen werden. Der vollständige Index unten bleibt mit der Browser-Suche nutzbar.",
    language: (lang) => lang === "de" ? "Deutsch" : "English",
    heading: "Treffer",
    fallback: "Stichwortverzeichnis",
  } : {
    loading: "Loading search index …",
    ready: (n) => `${n} entries in the index`,
    all: (n) => `${n} entries`,
    count: (n) => `${n} ${n === 1 ? "result" : "results"}`,
    none: (q) => `No results for “${q}”. Check the spelling or try a shorter term.`,
    placeholder: "Enter a search term …",
    loadingDone: (n) => `Index loaded · ${n} entries`,
    failed: "The search index could not be loaded. The full index below remains searchable with the browser find function.",
    language: (lang) => lang === "de" ? "Deutsch" : "English",
    heading: "Results",
    fallback: "Index",
  };

  const fold = (value) => String(value || "")
    .toLowerCase()
    .replaceAll("ß", "ss")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/\s+/g, " ")
    .trim();

  const foldWithMap = (value) => {
    const text = String(value || "");
    let folded = "";
    const map = [];
    for (let i = 0; i < text.length; i += 1) {
      const piece = text[i].toLowerCase().replaceAll("ß", "ss")
        .normalize("NFD").replace(/[\u0300-\u036f]/g, "");
      for (const char of piece) {
        folded += char;
        map.push(i);
      }
    }
    return { folded, map };
  };

  const escapeRegExp = (value) => value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const termsOf = (query) => fold(query).split(/\s+/).filter(Boolean);
  const matchRanges = (text, terms) => {
    if (!terms.length) return [];
    const { folded, map } = foldWithMap(text);
    const ranges = [];
    terms.forEach((term) => {
      const re = new RegExp("(^|[^a-z0-9])" + escapeRegExp(term), "g");
      let match;
      while ((match = re.exec(folded))) {
        const start = match.index + match[0].length - term.length;
        const end = start + term.length;
        if (end <= start || start >= map.length) continue;
        ranges.push([map[start], map[end - 1] + 1]);
      }
    });
    ranges.sort((a, b) => a[0] - b[0] || b[1] - a[1]);
    const merged = [];
    ranges.forEach((range) => {
      const last = merged[merged.length - 1];
      if (last && range[0] <= last[1]) last[1] = Math.max(last[1], range[1]);
      else merged.push([...range]);
    });
    return merged;
  };

  const appendHighlighted = (parent, text, terms) => {
    const value = String(text || "");
    const ranges = matchRanges(value, terms);
    let cursor = 0;
    ranges.forEach(([start, end]) => {
      if (start > cursor) parent.appendChild(document.createTextNode(value.slice(cursor, start)));
      const mark = document.createElement("mark");
      mark.textContent = value.slice(start, end);
      parent.appendChild(mark);
      cursor = end;
    });
    if (cursor < value.length) parent.appendChild(document.createTextNode(value.slice(cursor)));
  };

  const snippetFor = (entry, terms) => {
    const source = entry.text || entry.excerpt || "";
    if (!terms.length) return entry.excerpt || source;
    if (entry.excerpt && terms.every((term) => fold(entry.excerpt).match(new RegExp("(^|[^a-z0-9])" + escapeRegExp(term))))) {
      return entry.excerpt;
    }
    const { folded } = foldWithMap(source);
    let start = -1;
    for (const term of terms) {
      const match = folded.match(new RegExp("(^|[^a-z0-9])" + escapeRegExp(term)));
      if (match) {
        const candidate = match.index + match[0].length - term.length;
        if (start < 0 || candidate < start) start = candidate;
      }
    }
    if (start < 0) return entry.excerpt || source.slice(0, 220);
    const plain = source.replace(/\s+/g, " ").trim();
    const around = 90;
    const from = Math.max(0, start - around);
    const to = Math.min(plain.length, start + 110);
    return `${from > 0 ? "…" : ""}${plain.slice(from, to).trim()}${to < plain.length ? "…" : ""}`;
  };

  const entryHaystack = (entry) => fold([
    entry.title, entry.heading, entry.description, entry.excerpt, entry.text, entry.category,
  ].join(" "));

  let entries = [];
  let currentQuery = "";

  const updateUrl = (query) => {
    const params = new URLSearchParams(window.location.search);
    if (query) params.set("q", query);
    else params.delete("q");
    const search = params.toString();
    const next = window.location.pathname + (search ? `?${search}` : "") + window.location.hash;
    if (next !== window.location.pathname + window.location.search + window.location.hash) {
      window.history.replaceState(null, "", next);
    }
  };

  const render = (query) => {
    const trimmed = query.trim();
    currentQuery = query;
    const terms = termsOf(trimmed);
    updateUrl(trimmed);
    results.replaceChildren();
    if (!entries.length) {
      status.textContent = labels.loading;
      return;
    }
    if (!terms.length) {
      empty.hidden = true;
      status.textContent = labels.all(entries.length);
      const heading = document.createElement("h2");
      heading.textContent = labels.heading;
      results.appendChild(heading);
      const list = document.createElement("ol");
      list.className = "search-result-list";
      entries.forEach((entry) => {
        const item = document.createElement("li");
        item.className = "search-result";
        item.appendChild(resultContent(entry, [], entry.excerpt));
        list.appendChild(item);
      });
      results.appendChild(list);
      results.hidden = false;
      return;
    }
    const scored = [];
    entries.forEach((entry) => {
      const hay = entry._haystack || (entry._haystack = entryHaystack(entry));
      const matchesAll = terms.every((term) =>
        new RegExp("(^|[^a-z0-9])" + escapeRegExp(term)).test(hay));
      if (!matchesAll) return;
      let score = 0;
      const titleFold = fold(entry.title);
      const headingFold = fold(entry.heading);
      terms.forEach((term) => {
        const re = new RegExp("(^|[^a-z0-9])" + escapeRegExp(term));
        if (re.test(titleFold)) score += 6;
        if (re.test(headingFold)) score += 4;
        if (re.test(fold(entry.description))) score += 2;
      });
      if (entry.language === (german ? "de" : "en")) score += 0.5;
      scored.push({ entry, score });
    });
    scored.sort((a, b) => b.score - a.score || a.entry.title.localeCompare(b.entry.title, german ? "de" : "en"));
    status.textContent = labels.count(scored.length);
    if (!scored.length) {
      empty.textContent = labels.none(trimmed);
      empty.hidden = false;
      results.hidden = true;
      return;
    }
    empty.hidden = true;
    const heading = document.createElement("h2");
    heading.textContent = labels.heading;
    results.appendChild(heading);
    const list = document.createElement("ol");
    list.className = "search-result-list";
    scored.forEach(({ entry }) => {
      const item = document.createElement("li");
      item.className = "search-result";
      item.appendChild(resultContent(entry, terms, snippetFor(entry, terms)));
      list.appendChild(item);
    });
    results.appendChild(list);
    results.hidden = false;
  };

  const resultContent = (entry, terms, snippet) => {
    const fragment = document.createDocumentFragment();
    const heading = document.createElement("h3");
    const link = document.createElement("a");
    link.href = entry.url;
    appendHighlighted(link, entry.title, terms);
    heading.appendChild(link);
    fragment.appendChild(heading);
    const meta = document.createElement("p");
    meta.className = "search-result-meta";
    const category = document.createElement("span");
    category.className = "news-category";
    category.textContent = entry.category;
    meta.appendChild(category);
    meta.appendChild(document.createTextNode(" · "));
    const language = document.createElement("span");
    language.lang = entry.language;
    language.textContent = labels.language(entry.language);
    meta.appendChild(language);
    meta.appendChild(document.createTextNode(" · "));
    const section = document.createElement("span");
    appendHighlighted(section, entry.heading, terms);
    meta.appendChild(section);
    fragment.appendChild(meta);
    const text = document.createElement("p");
    text.className = "search-result-snippet";
    appendHighlighted(text, snippet, terms);
    fragment.appendChild(text);
    return fragment;
  };

  const readQuery = () => {
    const value = new URLSearchParams(window.location.search).get("q") || "";
    input.value = value;
    render(value);
  };

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    render(input.value);
  });
  input.addEventListener("input", () => render(input.value));
  input.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && input.value) {
      event.preventDefault();
      input.value = "";
      render("");
    }
  });
  window.addEventListener("popstate", readQuery);

  const started = performance.now();
  progress.value = 15;
  progressLabel.textContent = labels.loading;
  status.textContent = labels.loading;
  const url = form.dataset.indexUrl;
  fetch(url, { cache: "no-store" })
    .then((response) => {
      progress.value = 70;
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      return response.json();
    })
    .then((payload) => {
      entries = Array.isArray(payload.entries) ? payload.entries : [];
      entries.forEach((entry) => { entry._haystack = entryHaystack(entry); });
      progress.value = 100;
      progressLabel.textContent = labels.loadingDone(entries.length);
      fallback.hidden = true;
      if (fallbackTitle) fallbackTitle.hidden = true;
      input.placeholder = labels.placeholder;
      readQuery();
      if (typeof window.__searchReady === "function") window.__searchReady(performance.now() - started);
    })
    .catch(() => {
      progress.value = 0;
      progressLabel.textContent = labels.failed;
      status.textContent = labels.failed;
      fallback.hidden = false;
      results.hidden = true;
    });
})();
