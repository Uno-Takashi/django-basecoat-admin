// Runs before the page is drawn: colour scheme and state of the sidebar. The key "theme" is Django's own, so a
// choice made before the theme was installed stays.
(() => {
  const root = document.documentElement;
  const prefersDark = matchMedia('(prefers-color-scheme: dark)');
  const read = (key) => {
    try {
      return localStorage.getItem(key);
    } catch {
      return null;
    }
  };

  const apply = () => {
    const choice = root.dataset.forcedTheme || read('theme') || 'auto';
    const dark = choice === 'dark' || (choice !== 'light' && prefersDark.matches);
    root.dataset.theme = choice;
    root.classList.toggle('dark', dark);
    document.dispatchEvent(
      new CustomEvent('basecoat:themechange', { detail: { mode: dark ? 'dark' : 'light', choice } }),
    );
  };

  apply();
  prefersDark.addEventListener('change', apply);
  addEventListener('storage', (event) => {
    if (event.key === 'theme') apply();
  });
  addEventListener('basecoat-admin:theme', (event) => {
    try {
      localStorage.setItem('theme', event.detail);
    } catch {
      // Private windows may refuse; the choice then lasts until the next page.
    }
    apply();
  });

  if (read('basecoat-admin.sidebar') === 'closed') root.dataset.sidebar = 'closed';
})();
