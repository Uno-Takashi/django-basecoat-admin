// Makes static pages of the admin usable: chooses a style, and answers what the scripts of the theme ask the server.
// Loaded in the head, before the scripts of the page start.
(() => {
  const { dialogs, search, languages } = window.PREVIEW;
  const MISSING = '#static-preview';
  const STYLES = ['vega', 'nova', 'maia', 'lyra', 'mira', 'luma', 'sera', 'rhea'];
  const language = document.documentElement.lang;
  const isJapanese = language === 'ja';
  const TEXT = isJapanese
    ? { title: '静的プレビュー', style: 'スタイル', missing: 'この操作にはサーバーが必要です。プレビューには含まれていません。' }
    : { title: 'Static preview', style: 'Style', missing: 'This needs a server. It is not part of the preview.' };
  // The folder of this language; the addresses in the answers start there.
  const folder = new URL('.', $src('answers.js'));

  function $src(name) {
    return [...document.scripts].find((script) => script.src.endsWith(name)).src;
  }

  // Style
  const stylesheet = document.querySelector('link[href*="basecoat_admin/css/"]');
  const read = () => {
    try {
      return localStorage.getItem('basecoat-admin.preview-style');
    } catch {
      return null;
    }
  };
  const use = (style) => {
    stylesheet.href = stylesheet.href.replace(/[a-z]+\.css$/, `${style}.css`);
  };
  const current = STYLES.includes(read()) ? read() : /([a-z]+)\.css$/.exec(stylesheet.href)[1];
  if (current !== /([a-z]+)\.css$/.exec(stylesheet.href)[1]) use(current);

  let bar;
  let status;
  let timer;
  // The bar is a popover, so that it can be shown above an open dialog.
  const show = () => {
    if (bar.matches(':popover-open')) bar.hidePopover();
    bar.showPopover();
  };
  const explain = () => {
    status.textContent = TEXT.missing;
    show();
    clearTimeout(timer);
    timer = setTimeout(() => (status.textContent = ''), 4000);
  };
  document.addEventListener('DOMContentLoaded', () => {
    bar = document.createElement('aside');
    bar.popover = 'manual';
    bar.className = 'preview-bar';
    bar.ariaLabel = TEXT.title;
    const label = document.createElement('label');
    const select = document.createElement('select');
    select.className = 'select';
    for (const style of STYLES) select.add(new Option(style[0].toUpperCase() + style.slice(1), style, false, style === current));
    select.addEventListener('change', () => {
      use(select.value);
      try {
        localStorage.setItem('basecoat-admin.preview-style', select.value);
      } catch {
        // The choice then lasts until the next page.
      }
    });
    label.append(TEXT.style, select);
    status = document.createElement('span');
    status.role = 'status';
    bar.append(TEXT.title, label, status);
    document.body.append(bar);
    show();
  });

  // What is not there. On the window, so that it comes before the scripts of the page.
  addEventListener(
    'click',
    (event) => {
      const link = event.target.closest?.('a[href]');
      // A dialog is stored without a page of its own.
      const isDialog = link?.matches('[data-action-dialog]') && (event.ctrlKey || event.metaKey || event.shiftKey);
      if (link?.getAttribute('href') !== MISSING && !isDialog) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      explain();
    },
    true,
  );
  addEventListener(
    'submit',
    (event) => {
      const form = event.target;
      if (form.getAttribute('method') === 'dialog') return;
      event.preventDefault();
      event.stopImmediatePropagation();
      const next = event.submitter?.getAttribute('formaction') ?? form.getAttribute('action');
      const chosen = event.submitter?.name === 'language' && event.submitter.value;
      if (chosen && languages.includes(chosen)) {
        const page = location.href.slice(folder.href.length);
        location.assign(new URL(`../${chosen}/${page}`, folder));
      } else if (next && next !== MISSING) location.assign(next);
      else explain();
    },
    true,
  );

  // Answers for the command search and for the dialogs of actions
  const absolute = (html) => {
    const { body } = new DOMParser().parseFromString(html, 'text/html');
    for (const link of body.querySelectorAll('a[href]:not([href^="#"])')) link.href = new URL(link.getAttribute('href'), folder);
    return body;
  };
  const fetchFromServer = window.fetch;
  window.fetch = async (address, options) => {
    const [target, query] = String(address).split('?');
    if (target === '#search') {
      const term = new URLSearchParams(query).get('s').toLowerCase();
      const found = [...absolute(search).children].filter((option) => option.textContent.toLowerCase().includes(term));
      return new Response(found.map((option) => option.outerHTML).join(''));
    }
    const dialog = target.startsWith(folder.href) && dialogs[decodeURI(target.slice(folder.href.length))];
    if (dialog) return new Response(absolute(dialog).innerHTML, { headers: { 'X-Basecoat-Dialog': 'form' } });
    return fetchFromServer(address, options);
  };
})();
