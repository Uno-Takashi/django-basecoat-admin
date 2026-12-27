// Runs before the page is drawn: colour scheme and state of the sidebar. The key "theme" is Django's own, so a
// choice made before the theme was installed stays.
(() => {
  const root = document.documentElement;
  // Asked anew each time: right after printing, Firefox still has the old answer in an earlier query.
  const prefersDark = () => matchMedia('(prefers-color-scheme: dark)');
  // The choice, if the browser refuses to store it. It then lasts until the next page.
  let unsaved = null;
  let printing = false;

  const read = (key) => {
    try {
      return localStorage.getItem(key);
    } catch {
      return null;
    }
  };

  const apply = () => {
    const choice = root.dataset.forcedTheme || unsaved || read('theme') || 'auto';
    const dark = !printing && (choice === 'dark' || (choice !== 'light' && prefersDark().matches));
    root.dataset.theme = printing ? 'light' : choice;
    root.classList.toggle('dark', dark);
    document.dispatchEvent(
      new CustomEvent('basecoat:themechange', { detail: { mode: dark ? 'dark' : 'light', choice } }),
    );
  };

  apply();
  prefersDark().addEventListener('change', apply);
  addEventListener('storage', (event) => {
    if (event.key === 'theme') apply();
  });
  addEventListener('basecoat-admin:theme', (event) => {
    try {
      localStorage.setItem('theme', event.detail);
      unsaved = null;
    } catch {
      unsaved = event.detail;
    }
    apply();
  });
  // Paper is white.
  for (const type of ['beforeprint', 'afterprint']) {
    addEventListener(type, () => {
      printing = type === 'beforeprint';
      apply();
    });
  }

  if (read('basecoat-admin.sidebar') === 'closed') root.dataset.sidebar = 'closed';
})();
