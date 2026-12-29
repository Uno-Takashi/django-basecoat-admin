// Builds everything under src/basecoat_admin/static/basecoat_admin that is not written by hand, the icon data, the
// colour scales and the licence notices. `--check` fails when the committed files differ from a fresh build.
import { existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { basename, dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { compile } from '@tailwindcss/node';
import { Scanner } from '@tailwindcss/oxide';

const here = dirname(fileURLToPath(import.meta.url));
const modules = join(here, 'node_modules');
const root = join(here, '..');
const PACKAGE = 'src/basecoat_admin';
const STATIC = `${PACKAGE}/static/basecoat_admin`;
const check = process.argv.includes('--check');
const out = check ? mkdtempSync(join(tmpdir(), 'basecoat-admin-')) : root;
const STYLES = ['vega', 'nova', 'maia', 'lyra', 'mira', 'luma', 'sera', 'rhea'];
const written = [];

const target = (path) => {
  const file = join(out, path);
  mkdirSync(dirname(file), { recursive: true });
  written.push(path);
  return file;
};

// One stylesheet per Basecoat style pack. Not minified, because Tailwind's minifier does not always write the same file.
async function buildStylesheets() {
  for (const style of STYLES) {
    // Every style has its own buttons. Other stylesheets of the admin change them, so ours needs to know the values.
    const source = readFileSync(join(modules, `basecoat-css/dist/basecoat-${style}.bundle.css`), 'utf8');
    const [, height] = source.match(/\.btn\[data-size='default'\] \{\s*@apply h-(\d+) /);
    const letters = /\n  \.btn \{\s*@apply [^;]*\buppercase\b/.test(source) ? 'uppercase' : 'none';
    const compiler = await compile(
      `@import "tailwindcss" source(none);\n@import "basecoat-css/${style}";\n@import "./src/admin.css";\n` +
        `:root { --button-height: calc(var(--spacing) * ${height}); --button-case: ${letters}; }\n`,
      { base: here, onDependency() {} },
    );
    const candidates = new Scanner({ sources: compiler.sources }).scan().sort();
    writeFileSync(target(`${STATIC}/css/${style}.css`), compiler.build(candidates));
  }
}

// Scripts from their packages. The source maps are not shipped, and `ManifestStaticFilesStorage` fails on a reference
// to a missing file.
function copyScripts() {
  for (const [from, to] of [
    ['basecoat-css/dist/js/all.min.js', 'basecoat.min.js'],
    ['basecoat-css/dist/js/chart.min.js', 'basecoat-chart.min.js'],
    ['chart.js/dist/chart.umd.min.js', 'chart.umd.min.js'],
  ]) {
    const script = readFileSync(join(modules, from), 'utf8').replace(/\n\/\/# sourceMappingURL=.*\s*$/, '');
    writeFileSync(target(`${STATIC}/js/${to}`), `${script.trimEnd()}\n`);
  }
}

// Icons: name -> the markup inside <svg>. Read once per process by adapters/icons.py.
function buildIcons() {
  const icons = {};
  for (const file of readdirSync(join(modules, 'lucide-static/icons')).sort()) {
    if (!file.endsWith('.svg')) continue;
    const svg = readFileSync(join(modules, 'lucide-static/icons', file), 'utf8');
    const body = svg.slice(svg.indexOf('>', svg.indexOf('<svg')) + 1, svg.lastIndexOf('</svg>'));
    icons[basename(file, '.svg')] = body.replace(/\s*\n\s*/g, '').trim();
  }
  writeFileSync(target(`${PACKAGE}/data/lucide.json`), `${JSON.stringify(icons)}\n`);
  return icons;
}

// Pictures for markup that only CSS can reach. Their colours fit light and dark pages.
function buildPictures(icons) {
  for (const [name, icon, colour] of [
    ['yes', 'circle-check', '#16a34a'],
    ['no', 'circle-x', '#dc2626'],
    ['unknown', 'circle-question-mark', '#737373'],
    ['calendar', 'calendar', '#737373'],
    ['clock', 'clock', '#737373'],
    ['search', 'search', '#737373'],
    ['left', 'chevron-left', '#737373'],
    ['right', 'chevron-right', '#737373'],
    ['add', 'plus', '#737373'],
    ['change', 'pencil', '#737373'],
    ['delete', 'trash-2', '#737373'],
    ['view', 'eye', '#737373'],
  ]) {
    writeFileSync(
      target(`${STATIC}/img/${name}.svg`),
      `<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="${colour}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${icons[icon]}</svg>\n`,
    );
  }
}

// Tailwind's colour scales for THEME_ACCENT and THEME_BASE.
function buildPalettes() {
  const theme = readFileSync(join(modules, 'tailwindcss/theme.css'), 'utf8');
  const scales = {};
  for (const [, name, weight, value] of theme.matchAll(/--color-([a-z]+)-(\d+):\s*([^;]+);/g)) {
    (scales[name] ??= {})[weight] = value.trim();
  }
  const python = Object.entries(scales)
    .map(([name, scale]) => {
      const rows = Object.entries(scale).map(([weight, value]) => `        "${weight}": "${value}",`);
      return `    "${name}": {\n${rows.join('\n')}\n    },`;
    })
    .join('\n');
  writeFileSync(
    target(`${PACKAGE}/domain/_palettes.py`),
    `"""Tailwind CSS colour scales. Generated by frontend/build.mjs; do not edit."""\n\nPALETTES: dict[str, dict[str, str]] = {\n${python}\n}\n`,
  );
}

// The licences of everything that is copied or compiled into the package.
function buildNotices() {
  const notice = (name, used, text) => `## ${name}\n\nPart of ${used}.\n\n\`\`\`text\n${text}\n\`\`\`\n`;
  const notices = [
    ['Basecoat', 'basecoat-css', 'the stylesheets, `basecoat.min.js` and `basecoat-chart.min.js`'],
    ['Tailwind CSS', 'tailwindcss', 'the stylesheets and the colour scales'],
    ['Chart.js', 'chart.js', '`chart.umd.min.js`'],
    ['@kurkle/color', '@kurkle/color', '`chart.umd.min.js`'],
    ['Lucide', 'lucide-static', 'the icons'],
  ].map(([name, dir, used]) => {
    const { version } = JSON.parse(readFileSync(join(modules, dir, 'package.json'), 'utf8'));
    const license = readdirSync(join(modules, dir)).find((file) => /^licen[cs]e/i.test(file));
    const text = readFileSync(join(modules, dir, license), 'utf8').trim();
    return notice(`${name} ${version}`, used, text);
  });
  notices.push(notice('Django', 'the templates', readFileSync(join(here, 'licenses/django.txt'), 'utf8').trim()));
  writeFileSync(
    target('THIRD_PARTY_NOTICES.md'),
    `# Third-party notices\n\nThe package contains code and data from these projects. Generated by frontend/build.mjs.\n\n${notices.join('\n')}`,
  );
}

function failIfStale() {
  const stale = written.filter(
    (path) => !existsSync(join(root, path)) || !readFileSync(join(root, path)).equals(readFileSync(join(out, path))),
  );
  rmSync(out, { recursive: true, force: true });
  if (stale.length) {
    console.error(`Out of date, run "npm --prefix frontend run build":\n${stale.join('\n')}`);
    process.exit(1);
  }
}

await buildStylesheets();
copyScripts();
const icons = buildIcons();
buildPictures(icons);
buildPalettes();
buildNotices();
if (check) failIfStale();
console.log(`${check ? 'Checked' : 'Built'} ${written.length} files, ${Object.keys(icons).length} icons.`);
