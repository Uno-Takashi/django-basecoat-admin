// Behaviour of the theme. Loaded with `defer` and before Basecoat's script, which starts its components on
// DOMContentLoaded. There are no inline handlers, so a strict Content Security Policy works.
(() => {
  const root = document.documentElement;
  const $ = (selector, scope = document) => scope.querySelector(selector);
  const $$ = (selector, scope = document) => [...scope.querySelectorAll(selector)];
  const store = (key, value) => {
    try {
      localStorage.setItem(key, value);
    } catch {
      // Storage may be unavailable; nothing depends on it.
    }
  };

  // Colour scheme
  const markThemeChoice = () => {
    for (const item of $$('[data-theme-choice]')) {
      item.setAttribute('aria-checked', String(item.dataset.themeChoice === root.dataset.theme));
    }
  };
  document.addEventListener('click', (event) => {
    const item = event.target.closest('[data-theme-choice]');
    if (item) dispatchEvent(new CustomEvent('basecoat-admin:theme', { detail: item.dataset.themeChoice }));
  });
  document.addEventListener('basecoat:themechange', markThemeChoice);
  markThemeChoice();

  // Sidebar: the state on wide screens is remembered, the drawer on small ones is not.
  const sidebar = $('#sidebar');
  if (sidebar) {
    const wide = matchMedia('(width >= 48rem)');
    if (root.dataset.sidebar === 'closed') sidebar.dataset.initialOpen = 'false';
    $('#toggle-nav-sidebar')?.addEventListener('click', () => {
      sidebar.toggle();
      if (wide.matches) store('basecoat-admin.sidebar', sidebar.getAttribute('aria-hidden') === 'true' ? 'closed' : 'open');
    });
    $('[aria-current="page"]', sidebar)?.scrollIntoView({ block: 'nearest' });

    const filter = $('#nav-filter');
    filter?.addEventListener('input', () => {
      const term = filter.value.trim().toLowerCase();
      for (const group of $$('section > [role="group"]', sidebar)) {
        let found = false;
        for (const item of $$('li', group)) {
          const matches = !term || item.textContent.toLowerCase().includes(term);
          item.hidden = !matches;
          found ||= matches;
        }
        group.hidden = !found;
        const details = $('details.nav-group', group);
        if (details && term && found) details.open = true;
      }
    });
  }

  // Dialogs: a button names the dialog that it opens. A click beside the dialog closes it.
  document.addEventListener('click', (event) => {
    const opener = event.target.closest('[data-open-dialog]');
    if (opener) document.getElementById(opener.dataset.openDialog)?.showModal();
    else if (event.target.closest('[data-close-dialog]') || event.target.matches('dialog[open]')) {
      event.target.closest('dialog')?.close();
    }
  });

  document.addEventListener('DOMContentLoaded', () => {
    // Transitions start with the first change by the user, not while the page is set up.
    requestAnimationFrame(() => requestAnimationFrame(() => root.toggleAttribute('data-ready', true)));
  });
})();
