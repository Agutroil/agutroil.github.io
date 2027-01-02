(() => {
  const form = document.getElementById('projects-filters');
  const list = document.getElementById('projects-list');
  if (!form || !list) return;
  const search = document.getElementById('projects-search');
  const status = document.getElementById('projects-status');
  const sort = document.getElementById('projects-sort');
  const reset = document.getElementById('projects-reset');
  const count = document.getElementById('projects-count');
  const empty = document.getElementById('projects-empty');
  const german = document.documentElement.lang === 'de';
  const cards = Array.from(list.querySelectorAll('.project-card'));
  const originalOrder = new Map(cards.map((card, index) => [card, index]));
  const fields = { q: search, status, sort };

  const readUrl = () => {
    const params = new URLSearchParams(window.location.search);
    Object.entries(fields).forEach(([key, field]) => {
      field.value = params.get(key) || '';
    });
    if (!sort.value) sort.value = 'modified-desc';
  };

  const writeUrl = () => {
    const params = new URLSearchParams();
    Object.entries(fields).forEach(([key, field]) => {
      const value = field.value.trim();
      if (value && !(key === 'sort' && value === 'modified-desc')) params.set(key, value);
    });
    const query = params.toString();
    const next = window.location.pathname + (query ? `?${query}` : '') + window.location.hash;
    if (next !== window.location.pathname + window.location.search + window.location.hash) {
      window.history.replaceState(null, '', next);
    }
  };

  const apply = () => {
    const term = search.value.trim().toLowerCase();
    const selectedStatus = status.value;
    const sortValue = sort.value || 'modified-desc';
    const sorted = [...cards].sort((a, b) => {
      if (sortValue === 'name-asc') return a.dataset.name.localeCompare(b.dataset.name, german ? 'de' : 'en');
      const dates = a.dataset.modified.localeCompare(b.dataset.modified);
      if (dates !== 0) return sortValue === 'modified-asc' ? dates : -dates;
      return originalOrder.get(a) - originalOrder.get(b);
    });
    sorted.forEach(card => list.appendChild(card));
    let visible = 0;
    cards.forEach(card => {
      const matches = (!term || card.dataset.search.includes(term)) &&
        (!selectedStatus || card.dataset.status === selectedStatus);
      card.hidden = !matches;
      if (matches) visible += 1;
    });
    count.textContent = german
      ? `${visible} von ${cards.length} Projekten`
      : `${visible} of ${cards.length} projects`;
    empty.hidden = visible !== 0;
  };

  const resetFilters = () => {
    search.value = '';
    status.value = '';
    sort.value = 'modified-desc';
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
