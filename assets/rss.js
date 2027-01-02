// Keep the original link available to feed readers and the context menu.
for (const link of document.querySelectorAll('.news-nav a[href$=".xml"]')) {
  const panel = document.createElement('dialog');
  if (!panel.showModal) continue;
  const de = document.documentElement.lang.startsWith('de');
  panel.className = 'rss-panel';
  panel.setAttribute('aria-labelledby', 'rss-title');
  panel.innerHTML = `
    <h2 id="rss-title"></h2>
    <p>${de ? 'Kopiere die Adresse in deinen RSS-Reader, um neue Einträge zu erhalten.' : 'Paste this address into your RSS reader to receive new entries.'}</p>
    <label>${de ? 'Feed-Adresse' : 'Feed address'}<textarea readonly rows="3"></textarea></label>
    <form method="dialog">
      <button type="button">${de ? 'Adresse kopieren' : 'Copy address'}</button>
      <button>${de ? 'Schließen' : 'Close'}</button>
    </form>
    <div role="status"></div>`;
  panel.querySelector('h2').textContent = document.querySelector('link[type="application/rss+xml"]')?.title || link.textContent;
  const field = panel.querySelector('textarea');
  field.value = link.href;
  field.onclick = () => field.select();
  const status = panel.querySelector('[role=status]');
  panel.querySelector('button').onclick = async () => {
    field.select();
    try {
      await navigator.clipboard.writeText(field.value);
      status.textContent = de ? 'Adresse kopiert.' : 'Address copied.';
    } catch {
      status.textContent = de ? 'Bitte die markierte Adresse manuell kopieren.' : 'Please copy the selected address manually.';
    }
  };
  document.body.append(panel);
  link.setAttribute('aria-haspopup', 'dialog');
  link.onclick = event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    status.textContent = '';
    panel.showModal();
  };
}
