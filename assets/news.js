(() => {
  const form = document.getElementById('news-filters');
  const list = document.getElementById('news-list');
  if (!form || !list) return;
  const cards = Array.from(list.querySelectorAll('.news-card'));
  const search = document.getElementById('news-search');
  const category = document.getElementById('news-category');
  const project = document.getElementById('news-project');
  const year = document.getElementById('news-year');
  const reset = document.getElementById('news-reset');
  const count = document.getElementById('news-count');
  const empty = document.getElementById('news-empty');
  const german = document.documentElement.lang === 'de';
  const fields = { q: search, category, project, year };
  let lastFocused = null;

  const readUrl = () => {
    const params = new URLSearchParams(window.location.search);
    Object.entries(fields).forEach(([key, field]) => {
      field.value = params.get(key) || '';
    });
  };

  const writeUrl = () => {
    const params = new URLSearchParams();
    Object.entries(fields).forEach(([key, field]) => {
      const value = field.value.trim();
      if (value) params.set(key, value);
    });
    const query = params.toString();
    const next = window.location.pathname + (query ? `?${query}` : '') + window.location.hash;
    if (next !== window.location.pathname + window.location.search + window.location.hash) {
      window.history.replaceState(null, '', next);
    }
  };

  const apply = () => {
    const term = search.value.trim().toLowerCase();
    const selectedCategory = category.value;
    const selectedProject = project.value;
    const selectedYear = year.value;
    let visible = 0;
    cards.forEach(card => {
      const matches = (!term || card.dataset.search.includes(term)) &&
        (!selectedCategory || card.dataset.category === selectedCategory) &&
        (!selectedProject || card.dataset.project === selectedProject) &&
        (!selectedYear || card.dataset.year === selectedYear);
      card.hidden = !matches;
      if (matches) visible += 1;
    });
    count.textContent = german
      ? `${visible} von ${cards.length} Meldungen`
      : `${visible} of ${cards.length} news items`;
    empty.hidden = visible !== 0;
  };

  const resetFilters = () => {
    Object.values(fields).forEach(field => { field.value = ''; });
    writeUrl();
    apply();
    search.focus();
  };

  form.hidden = false;
  form.addEventListener('submit', event => event.preventDefault());
  search.addEventListener('keydown', event => {
    if (event.key === 'Escape' && search.value) {
      event.preventDefault();
      search.value = '';
      writeUrl();
      apply();
    }
  });
  Object.values(fields).forEach(field => {
    field.addEventListener('input', () => { writeUrl(); apply(); });
    field.addEventListener('change', () => { writeUrl(); apply(); });
  });
  reset.addEventListener('click', resetFilters);
  window.addEventListener('popstate', () => { readUrl(); apply(); });
  readUrl();
  apply();
})();
