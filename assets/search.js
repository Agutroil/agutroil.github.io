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
  const filtersPanel = document.getElementById("search-filters");
  const resetButton = document.getElementById("filters-reset");
  const filtersActive = document.getElementById("filters-active");
  if (!form || !input || !results || !status || !empty || !progress || !progressLabel || !fallback || !filtersPanel) return;
  const german = document.documentElement.lang === "de";
  const labels = german ? {
    loading: "Suchindex wird geladen …",
    ready: (n) => `${n} Einträge im Index`,
    all: (n) => `${n} Einträge`,
    count: (n) => `${n} Treffer`,
    none: (q) => `Keine Treffer für „${q}“. Prüfe die Schreibweise oder versuche einen kürzeren Begriff.`,
    noneFilters: "Keine Treffer für die gewählten Filter.",
    placeholder: "Suchbegriff eingeben …",
    loadingDone: (n) => `Index geladen · ${n} Einträge`,
    failed: "Der Suchindex konnte nicht geladen werden. Der vollständige Index unten bleibt mit der Browser-Suche nutzbar.",
    language: (lang) => lang === "de" ? "Deutsch" : "English",
    heading: "Treffer",
    active: (n) => n === 1 ? "1 aktiv" : `${n} aktiv`,
    fallback: "Stichwortverzeichnis",
  } : {
    loading: "Loading search index …",
    ready: (n) => `${n} entries in the index`,
    all: (n) => `${n} entries`,
    count: (n) => `${n} ${n === 1 ? "result" : "results"}`,
    none: (q) => `No results for “${q}”. Check the spelling or try a shorter term.`,
    noneFilters: "No results for the selected filters.",
    placeholder: "Enter a search term …",
    loadingDone: (n) => `Index loaded · ${n} entries`,
    failed: "The search index could not be loaded. The full index below remains searchable with the browser find function.",
    language: (lang) => lang === "de" ? "Deutsch" : "English",
    heading: "Results",
    active: (n) => n === 1 ? "1 active" : `${n} active`,
    fallback: "Index",
  };
  const FACETS = ["lang", "area", "type"];
  const ALLOWED = {
    lang: ["de", "en"],
    area: ["projects", "changelog", "news", "pages"],
    type: ["page", "version", "gallery"],
  };
  const filterInputs = [...filtersPanel.querySelectorAll('input[type="checkbox"][data-filter]')];
  let entries = [];
  let dismissed = false;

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
  const termRegExp = (term) => new RegExp("(^|[^a-z0-9])" + escapeRegExp(term));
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
    if (entry.excerpt && terms.every((term) => termRegExp(term).test(fold(entry.excerpt)))) {
      return entry.excerpt;
    }
    const { folded } = foldWithMap(source);
    let start = -1;
    for (const term of terms) {
      const match = folded.match(termRegExp(term));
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
  const areaOf = (entry) => {
    const category = String(entry.category || "");
    if (["Projekte", "Projects", "Projekt", "Project"].includes(category)) return "projects";
    if (category === "Changelog") return "changelog";
    if (["Neuigkeiten", "News", "Beitrag", "Article", "Verlauf", "Timeline"].includes(category)) return "news";
    return "pages";
  };
  const typeOf = (entry) => {
    if (areaOf(entry) === "changelog" && String(entry.anchor || "").startsWith("v")) return "version";
    if (String(entry.anchor || "") === "screenshots-title") return "gallery";
    return "page";
  };
  const facetValue = (entry, facet) => facet === "lang" ? entry.language : facet === "area" ? entry._area : entry._type;

  const selectedFilters = () => {
    const selected = { lang: [], area: [], type: [] };
    filterInputs.forEach((checkbox) => {
      if (!checkbox.checked) return;
      const facet = checkbox.dataset.filter;
      const value = checkbox.dataset.value;
      if (ALLOWED[facet] && ALLOWED[facet].includes(value) && !selected[facet].includes(value)) {
        selected[facet].push(value);
      }
    });
    FACETS.forEach((facet) => {
      selected[facet].sort((a, b) => ALLOWED[facet].indexOf(a) - ALLOWED[facet].indexOf(b));
    });
    return selected;
  };

  const allowedValues = (params, facet) => {
    const values = params.getAll(facet);
    return ALLOWED[facet].filter((value) => values.includes(value));
  };

  const stateFromUrl = () => {
    const params = new URLSearchParams(window.location.search);
    return {
      q: params.get("q") || "",
      lang: allowedValues(params, "lang"),
      area: allowedValues(params, "area"),
      type: allowedValues(params, "type"),
    };
  };

  const setCheckboxes = (state) => {
    filterInputs.forEach((checkbox) => {
      const values = state[checkbox.dataset.filter] || [];
      checkbox.checked = values.includes(checkbox.dataset.value);
    });
  };

  const updateFilterUi = (filters) => {
    const active = filters.lang.length + filters.area.length + filters.type.length;
    if (filtersActive) filtersActive.textContent = labels.active(active);
    if (resetButton) resetButton.disabled = active === 0;
  };

  const buildUrl = (query, filters) => {
    const params = new URLSearchParams();
    const trimmed = query.trim();
    if (trimmed) params.set("q", trimmed);
    FACETS.forEach((facet) => {
      ALLOWED[facet].forEach((value) => {
        if (filters[facet].includes(value)) params.append(facet, value);
      });
    });
    const search = params.toString();
    return window.location.pathname + (search ? `?${search}` : "") + window.location.hash;
  };

  const writeUrl = (push, query, filters) => {
    const next = buildUrl(query, filters);
    const current = window.location.pathname + window.location.search + window.location.hash;
    if (next === current) return;
    if (push) window.history.pushState(null, "", next);
    else window.history.replaceState(null, "", next);
  };

  const matchesQuery = (entry, terms) => terms.every((term) => termRegExp(term).test(entry._haystack));

  const matchesFilters = (entry, filters, skipFacet = "") => {
    for (const facet of FACETS) {
      if (facet === skipFacet) continue;
      if (filters[facet].length && !filters[facet].includes(facetValue(entry, facet))) return false;
    }
    return true;
  };

  const updateCounts = (terms, filters) => {
    FACETS.forEach((facet) => {
      ALLOWED[facet].forEach((value) => {
        const count = entries.filter((entry) => matchesQuery(entry, terms)
          && matchesFilters(entry, filters, facet)
          && facetValue(entry, facet) === value).length;
        const target = filtersPanel.querySelector(`[data-count-for="${facet}:${value}"]`);
        if (target) {
          target.textContent = String(count);
          const label = target.closest("label");
          const unit = target.parentElement && target.parentElement.querySelector(".filter-count-unit");
          const unitText = german ? "Treffer" : (count === 1 ? "result" : "results");
          if (unit) unit.textContent = ` ${unitText}`;
          const checkbox = label && label.querySelector('input[type="checkbox"]');
          const name = label && label.querySelector(".filter-label");
          if (checkbox && name) checkbox.setAttribute("aria-label", `${name.textContent.trim()}, ${count} ${unitText}`);
        }
      });
    });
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

  const render = (query, filters) => {
    const trimmed = query.trim();
    const terms = termsOf(trimmed);
    updateCounts(terms, filters);
    results.replaceChildren();
    if (!entries.length) {
      status.textContent = labels.loading;
      return;
    }
    const filtered = entries.filter((entry) => matchesQuery(entry, terms) && matchesFilters(entry, filters));
    if (dismissed) {
      results.hidden = true;
      empty.hidden = true;
      const active = filters.lang.length + filters.area.length + filters.type.length;
      status.textContent = active ? labels.count(filtered.length) : labels.all(entries.length);
      return;
    }
    if (!terms.length && !filters.lang.length && !filters.area.length && !filters.type.length) {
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
    let scored = filtered;
    if (terms.length) {
      scored = filtered.map((entry) => {
        let score = 0;
        const titleFold = fold(entry.title);
        const headingFold = fold(entry.heading);
        terms.forEach((term) => {
          const re = termRegExp(term);
          if (re.test(titleFold)) score += 6;
          if (re.test(headingFold)) score += 4;
          if (re.test(fold(entry.description))) score += 2;
        });
        if (entry.language === (german ? "de" : "en")) score += 0.5;
        return { entry, score };
      }).sort((a, b) => b.score - a.score || a.entry.title.localeCompare(b.entry.title, german ? "de" : "en"));
    }
    status.textContent = labels.count(scored.length);
    if (!scored.length) {
      empty.textContent = terms.length ? labels.none(trimmed) : labels.noneFilters;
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
    scored.forEach((value) => {
      const entry = value.entry || value;
      const item = document.createElement("li");
      item.className = "search-result";
      item.appendChild(resultContent(entry, terms, snippetFor(entry, terms)));
      list.appendChild(item);
    });
    results.appendChild(list);
    results.hidden = false;
  };

  const update = ({ push = false, write = true } = {}) => {
    const query = input.value;
    const filters = selectedFilters();
    render(query, filters);
    updateFilterUi(filters);
    if (write) writeUrl(push, query, filters);
  };

  const readUrl = () => {
    const state = stateFromUrl();
    input.value = state.q;
    setCheckboxes(state);
    dismissed = false;
    update({ push: false });
  };

  const focusSearch = () => {
    input.focus();
    if (input.value) input.select();
  };

  const isTextEntry = (target) => {
    if (!target || !target.tagName) return false;
    if (target.isContentEditable) return true;
    const tag = target.tagName;
    if (tag === "TEXTAREA" || tag === "SELECT") return true;
    if (tag !== "INPUT") return false;
    const type = (target.getAttribute("type") || "text").toLowerCase();
    return !["checkbox", "radio", "button", "submit", "reset", "range", "color", "file"].includes(type);
  };

  const resultLinks = () => [...results.querySelectorAll(".search-result h3 a")];

  const closeSuggestions = () => {
    dismissed = true;
    input.value = "";
    update({ push: false });
  };

  document.addEventListener("keydown", (event) => {
    if (isTextEntry(event.target)) return;
    const modifier = event.ctrlKey || event.metaKey;
    if (modifier && !event.altKey && (event.key === "k" || event.key === "K")) {
      event.preventDefault();
      focusSearch();
      return;
    }
    if (!modifier && !event.altKey && event.key === "/") {
      event.preventDefault();
      focusSearch();
    }
  });

  input.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      event.preventDefault();
      closeSuggestions();
      return;
    }
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      const links = resultLinks();
      if (!links.length || results.hidden) return;
      event.preventDefault();
      (event.key === "ArrowDown" ? links[0] : links[links.length - 1]).focus();
    }
  });

  results.addEventListener("keydown", (event) => {
    const link = event.target.closest && event.target.closest("a");
    if (!link) return;
    if (event.key === "Escape") {
      event.preventDefault();
      input.focus();
      closeSuggestions();
      return;
    }
    if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
    const links = resultLinks();
    const index = links.indexOf(link);
    if (index < 0) return;
    event.preventDefault();
    if (event.key === "ArrowDown") {
      if (links[index + 1]) links[index + 1].focus();
    } else if (index > 0) {
      links[index - 1].focus();
    } else {
      input.focus();
    }
  });

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    dismissed = false;
    update({ push: false });
  });
  input.addEventListener("input", () => {
    dismissed = false;
    update({ push: false });
  });
  filterInputs.forEach((checkbox) => {
    checkbox.addEventListener("change", () => {
      dismissed = false;
      update({ push: true });
    });
  });
  if (resetButton) {
    resetButton.addEventListener("click", () => {
      filterInputs.forEach((checkbox) => { checkbox.checked = false; });
      dismissed = false;
      update({ push: true });
    });
  }
  window.addEventListener("popstate", readUrl);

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
      entries.forEach((entry) => {
        entry._haystack = entryHaystack(entry);
        entry._area = areaOf(entry);
        entry._type = typeOf(entry);
      });
      progress.value = 100;
      progressLabel.textContent = labels.loadingDone(entries.length);
      fallback.hidden = true;
      if (fallbackTitle) fallbackTitle.hidden = true;
      input.placeholder = labels.placeholder;
      readUrl();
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
