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

  // Actions that ask first. The form is fetched into a dialog and checked by the server; only a valid one is sent,
  // as an ordinary form, so the browser shows whatever the action answers. Without the header the answer is not a
  // dialog (login page, no permission, a form that needs scripts) and the browser opens the address itself.
  const HEADER = 'X-Basecoat-Dialog';
  const parse = (html) => new DOMParser().parseFromString(html, 'text/html').querySelector('dialog');
  const focusFirst = (dialog) =>
    ($('[aria-invalid="true"]', dialog) ?? $('form :is(input:not([type="hidden"]), select, textarea)', dialog))?.focus();

  document.addEventListener('click', async (event) => {
    const link = event.target.closest('a[data-action-dialog]');
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.button) return;
    event.preventDefault();
    if (link.ariaBusy === 'true') return;
    link.ariaBusy = 'true';
    try {
      const response = await fetch(link.href, { headers: { [HEADER]: 'form' } });
      if (!response.headers.has(HEADER)) return location.assign(link.href);
      $('.action-dialog')?.remove();
      const dialog = document.importNode(parse(await response.text()), true);
      document.body.append(dialog);
      dialog.showModal();
      focusFirst(dialog);
    } catch {
      location.assign(link.href);
    } finally {
      link.ariaBusy = null;
    }
  });

  document.addEventListener('submit', async (event) => {
    const form = event.target;
    if (form.id !== 'action-dialog-form') return;
    event.preventDefault();
    const dialog = form.closest('dialog');
    if (dialog.ariaBusy === 'true') return;
    dialog.ariaBusy = 'true';
    let answer;
    try {
      // `getAttribute`, because a field may be called "action".
      answer = await fetch(form.getAttribute('action'), {
        method: 'POST',
        body: new FormData(form),
        headers: { [HEADER]: 'validate' },
      });
    } catch {
      // The ordinary form shows what is wrong.
    }
    dialog.ariaBusy = null;
    if (answer?.headers.get(HEADER) === 'invalid') {
      form.replaceChildren(...$('form', parse(await answer.text())).childNodes);
      return focusFirst(dialog);
    }
    HTMLFormElement.prototype.submit.call(form);
    dialog.close();
  });

  // Menus in a table that scrolls would be cut off, so they are placed in the window instead.
  const TABLE_MENU = '.table-container .dropdown-menu';
  let placed;
  document.addEventListener('basecoat:popover', (event) => {
    const menu = event.detail?.source;
    if (!menu?.matches?.(TABLE_MENU)) return;
    const panel = $(':scope > [data-popover]', menu);
    const button = menu.getBoundingClientRect();
    const { offsetWidth: width, offsetHeight: height } = panel;
    const above = button.bottom + height + 8 > innerHeight && button.top > height + 8;
    placed = { menu, top: button.top, left: button.left };
    const start = getComputedStyle(menu).direction === 'rtl' ? button.left : button.right - width;
    panel.style.setProperty('--menu-top', `${above ? button.top - height - 4 : button.bottom + 4}px`);
    panel.style.setProperty('--menu-left', `${Math.max(8, Math.min(start, innerWidth - width - 8))}px`);
  });
  document.addEventListener(
    'scroll',
    () => {
      // Scrolling that ended just before the menu opened is reported late, so only a button that moved counts.
      if (!placed || !$(':scope > [aria-expanded="true"]', placed.menu)) return;
      const { top, left } = placed.menu.getBoundingClientRect();
      if (Math.abs(top - placed.top) > 1 || Math.abs(left - placed.left) > 1) placed.menu.close(false);
    },
    true,
  );

  document.addEventListener('DOMContentLoaded', () => {
    // Transitions start with the first change by the user, not while the page is set up.
    requestAnimationFrame(() => requestAnimationFrame(() => root.toggleAttribute('data-ready', true)));
  });
})();
