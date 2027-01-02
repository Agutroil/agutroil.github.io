(() => {
  const form = document.getElementById('changelog-filters');
  const list = document.getElementById('changelog-list');
  if (!form || !list) return;
  const entries = Array.from(list.querySelectorAll('.changelog-entry'));
  const sections = Array.from(list.querySelectorAll('.changelog-major'));
  const search = document.getElementById('changelog-search');
  const type = document.getElementById('changelog-type');
  const year = document.getElementById('changelog-year');
  const reset = document.getElementById('changelog-reset');
  const count = document.getElementById('changelog-count');
  const empty = document.getElementById('changelog-empty');
  const german = document.documentElement.lang === 'de';
  const fields = { q: search, type, year };
  const openHashEntry = () => {
    if (!window.location.hash) return;
    let target;
    try {
      target = document.querySelector(window.location.hash);
    } catch (error) {
      return;
    }
    if (!target) return;
    const details = target.matches('details') ? target : target.closest('details');
    if (details) details.open = true;
  };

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
    const selectedType = type.value;
    const selectedYear = year.value;
    let visible = 0;
    entries.forEach(entry => {
      const matches = (!term || entry.dataset.search.includes(term)) &&
        (!selectedType || entry.dataset.type === selectedType) &&
        (!selectedYear || entry.dataset.year === selectedYear);
      entry.hidden = !matches;
      if (matches) visible += 1;
    });
    sections.forEach(section => {
      section.hidden = !section.querySelector('.changelog-entry:not([hidden])');
    });
    count.textContent = german
      ? `${visible} von ${entries.length} Versionen`
      : `${visible} of ${entries.length} versions`;
    empty.hidden = visible !== 0;
    return visible;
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
  window.addEventListener('hashchange', openHashEntry);
  readUrl();
  apply();
  openHashEntry();
})();
